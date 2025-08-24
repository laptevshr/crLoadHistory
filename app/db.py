from pymongo import MongoClient, ASCENDING
from pymongo.collection import Collection
from .config_loader import get_config

_client: MongoClient | None = None


def get_collection() -> Collection:
    global _client
    cfg = get_config()
    if _client is None:
        _client = MongoClient(cfg.get("mongo", "uri"), serverSelectionTimeoutMS=6000)
    db = _client[cfg.get("mongo", "db_name")]
    col = db[cfg.get("mongo", "collection")]
    # ensure indexes
    col.create_index([("source", ASCENDING), ("pair", ASCENDING), ("timestamp", ASCENDING)])
    return col
