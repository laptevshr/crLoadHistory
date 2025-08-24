from fastapi import FastAPI, Request, Form, Query
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from datetime import datetime
from .config_loader import get_config
from .db import get_collection
from .fetchers import fetch_candles
from pymongo import ASCENDING

app = FastAPI(title="Crypto History Loader")

app.mount("/static", StaticFiles(directory="app/static"), name="static")
templates = Jinja2Templates(directory="app/templates")


def _cfg_int(section: str, key: str, default: int) -> int:
    cfg = get_config()
    try:
        return cfg.getint(section, key)
    except Exception:
        return default


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    cfg = get_config()
    pairs = [p.strip() for p in cfg.get("app", "allowed_pairs", fallback="").split(",") if p.strip()]
    return templates.TemplateResponse("index.html", {"request": request, "pairs": pairs})


def _normalize_date_input(d: str, is_end: bool = False) -> str:
    # If input is only a date (YYYY-MM-DD) add time component.
    if len(d) == 10 and d.count("-") == 2:
        return d + ("T23:59:59" if is_end else "T00:00:00")
    return d


@app.post("/load")
def load_data(
    request: Request,
    source: str = Form(...),
    pair: str = Form(...),
    start: str = Form(...),
    end: str = Form(...),
    interval: str = Form("5m"),
):
    start = _normalize_date_input(start, is_end=False)
    end = _normalize_date_input(end, is_end=True)
    col = get_collection()
    inserted = 0
    for c in fetch_candles(source, pair, start, end, interval):
        c.update({"source": source, "pair": pair})
        col.update_one(
            {"source": source, "pair": pair, "timestamp": c["timestamp"]},
            {"$set": c},
            upsert=True,
        )
        inserted += 1
    return RedirectResponse(url=f"/data?source={source}&pair={pair}", status_code=303)


@app.get("/data", response_class=HTMLResponse)
def list_data(
    request: Request,
    source: str | None = Query(None),
    pair: str | None = Query(None),
    start: str | None = Query(None),
    end: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(None, ge=1),
):
    cfg = get_config()
    default_ps = _cfg_int("app", "default_page_size", 25)
    max_ps = _cfg_int("app", "max_page_size", 200)
    ps = page_size or default_ps
    ps = min(ps, max_ps)
    q = {}
    if source:
        q["source"] = source
    if pair:
        q["pair"] = pair
    # sanitize literal 'None' strings coming from query
    if start in ("None", "", None):
        start = None
    if end in ("None", "", None):
        end = None
    if start or end:
        time_filter = {}
        def norm(d: str, is_end: bool) -> str:
            if not d:
                return d
            if len(d) == 10 and d.count('-') == 2:
                return d + ("T23:59:59" if is_end else "T00:00:00")
            return d
        if start:
            start_n = norm(start, False)
            time_filter["$gte"] = datetime.fromisoformat(start_n)
        if end:
            end_n = norm(end, True)
            time_filter["$lte"] = datetime.fromisoformat(end_n)
        q["timestamp"] = time_filter
    col = get_collection()
    total = col.count_documents(q)
    cursor = (
        col.find(q).sort("timestamp", ASCENDING).skip((page - 1) * ps).limit(ps)
    )
    rows = list(cursor)
    # Distinct values for dropdowns
    try:
        sources = sorted(col.distinct("source"))
    except Exception:
        sources = []
    try:
        pair_filter = {"source": source} if source else {}
        pairs = sorted(col.distinct("pair", pair_filter))
    except Exception:
        pairs = []
    total_pages = (total + ps - 1) // ps if ps else 1
    return templates.TemplateResponse(
        "data.html",
        {
            "request": request,
            "rows": rows,
            "page": page,
            "page_size": ps,
            "total": total,
            "total_pages": total_pages,
            "source": source,
            "pair": pair,
            "start": start,
            "end": end,
            "sources": sources,
            "pairs": pairs,
        },
    )


@app.post("/clear")
def clear_collection(request: Request):
    col = get_collection()
    col.delete_many({})
    return RedirectResponse(url="/data", status_code=303)


@app.get("/health")
def health():
    return {"status": "ok"}
