import time
from datetime import datetime
from dateutil import parser as dateparser
from typing import Iterable
import requests
import logging
from .config_loader import get_config

# Basic list of supported vs currencies (subset) to validate; CoinGecko has more.
SUPPORTED_VS = {
    "usd","eur","rub","btc","eth","bnb","gbp","jpy","cny","aud","cad","chf","hkd","sgd","zar"
}

STABLECOIN_MAP = {"usdt": "usd", "usdc": "usd", "busd": "usd", "dai": "usd", "tusd": "usd", "usdp": "usd", "usdd": "usd"}

logger = logging.getLogger("fetchers")

if not logger.handlers:
    # Basic one-time configuration; log level may be overridden by app logging setup.
    logging.basicConfig(format='%(asctime)s %(levelname)s %(name)s: %(message)s')


def normalize_quote(quote: str) -> str:
    q = quote.lower()
    q = STABLECOIN_MAP.get(q, q)
    if q not in SUPPORTED_VS:
        # fallback to usd to avoid CoinGecko invalid vs_currency errors
        return "usd"
    return q


def _http_get(url: str, params: dict | None = None, **kwargs):
    """Wrapper around requests.get that prints full URL to console and logs it."""
    req = requests.Request("GET", url, params=params)
    prep = req.prepare()
    full_url = prep.url
    print(f"HTTP GET => {full_url}")  # explicit console output as requested
    logger.info("HTTP GET %s", full_url)
    session = requests.Session()
    resp = session.send(prep, **kwargs)
    return resp


def _parse_date(s: str) -> int:
    # return unix seconds
    dt = dateparser.parse(s)
    return int(dt.timestamp())


def fetch_from_coingecko(pair: str, start: str, end: str) -> Iterable[dict]:
    cfg = get_config()
    mapping_raw = cfg.get("app", "coingecko_ids", fallback="")
    mapping = {k: v for k, v in (item.split(":") for item in mapping_raw.split(",") if ":" in item)}
    base, quote = pair.split("_")
    coin_id = mapping.get(base.upper())
    if not coin_id:
        raise ValueError(f"No CoinGecko id mapping for base {base}")
    vs_currency = normalize_quote(quote)
    start_unix = _parse_date(start)
    end_unix = _parse_date(end)
    url = f"https://api.coingecko.com/api/v3/coins/{coin_id}/market_chart/range"
    params = {"vs_currency": vs_currency, "from": start_unix, "to": end_unix}
    r = _http_get(url, params=params, timeout=30)
    r.raise_for_status()
    data = r.json()
    # data['prices'] = [[timestamp ms, price], ...]
    prices = data.get("prices", [])
    for ts_ms, price in prices:
        yield {
            "timestamp": datetime.utcfromtimestamp(ts_ms / 1000),
            "open": price,
            "high": price,
            "low": price,
            "close": price,
            "volume": 0.0,
        }


def fetch_from_poloniex(pair: str, start: str, end: str, interval: str = "5m") -> Iterable[dict]:
    start_unix = _parse_date(start)
    end_unix = _parse_date(end)
    url = f"https://api.poloniex.com/markets/{pair}/candles"
    # Normalize interval to Poloniex supported K-line types.
    # Poloniex (v2) K-line types (documentation examples):
    # MINUTE_1, MINUTE_5, MINUTE_15, MINUTE_30, HOUR_1, HOUR_4, DAY_1, WEEK_1, MONTH_1
    interval_map = {
        "1m": "MINUTE_1",
        "5m": "MINUTE_5",
        "15m": "MINUTE_15",
        "30m": "MINUTE_30",
        "1h": "HOUR_1",
        "4h": "HOUR_4",
        "1d": "DAY_1",
        "1w": "WEEK_1",
        "1mo": "MONTH_1",
    }
    normalized = interval_map.get(interval.lower(), interval)
    allowed = set(interval_map.values())
    params = {"interval": normalized, "startTime": start_unix * 1000, "endTime": end_unix * 1000}
    r = _http_get(url, params=params, timeout=30)
    if r.status_code != 200:
        txt = r.text
        logger.error("Poloniex error %s: %s", r.status_code, txt)
        if 'Invalid K-line type' in txt and normalized not in allowed:
            raise ValueError(f"Poloniex interval '{interval}' (->{normalized}) не поддерживается. Допустимые: {sorted(allowed)}")
        r.raise_for_status()
    candles = r.json() or []
    for c in candles:
        # Poloniex формат может быть объектом или списком
        if isinstance(c, list):
            # Expected layout (length >= 10):
            # [ open, high, low, close, amount(quoteVolume), quantity(baseVolume),
            #   buyTakerAmount, buyTakerQuantity, tradeCount, ts, weightedAvg, interval, startTime, closeTime ]
            if len(c) < 10:
                logger.warning("Skip short candle list entry %s", c)
                continue
            try:
                o = float(c[0]); h = float(c[1]); l = float(c[2]); cl = float(c[3])
                # choose base volume (quantity) as volume; could also store both
                volume_base = float(c[5]) if c[5] not in (None, "") else 0.0
                ts_ms = int(c[9])  # timestamp position
                v = volume_base
            except (ValueError, TypeError) as e:
                logger.warning("Skip invalid candle list entry %s error=%s", c, e)
                continue
        else:
            try:
                ts_raw = c.get("t") or c.get("time")
                ts_ms = int(ts_raw)
                o = float(c.get("o") or c.get("open"))
                h = float(c.get("h") or c.get("high"))
                l = float(c.get("l") or c.get("low"))
                cl = float(c.get("c") or c.get("close"))
                v = float(c.get("v") or c.get("volume") or 0.0)
            except (ValueError, TypeError) as e:
                logger.warning("Skip invalid candle object %s error=%s", c, e)
                continue
        yield {
            "timestamp": datetime.utcfromtimestamp(ts_ms / 1000),
            "open": o,
            "high": h,
            "low": l,
            "close": cl,
            "volume": v,
        }


def fetch_candles(source: str, pair: str, start: str, end: str, interval: str = "5m") -> Iterable[dict]:
    if source == "coingecko":
        return fetch_from_coingecko(pair, start, end)
    elif source == "poloniex":
        return fetch_from_poloniex(pair, start, end, interval)
    else:
        raise ValueError("Unsupported source")
