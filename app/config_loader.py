import configparser
import os
from functools import lru_cache


@lru_cache()
def get_config(path: str | None = None) -> configparser.ConfigParser:
    cp = configparser.ConfigParser()
    config_path = path or os.getenv("CONFIG_PATH", "config/configuration.conf")
    if not os.path.exists(config_path):
        raise FileNotFoundError(f"Configuration file not found: {config_path}")
    cp.read(config_path, encoding="utf-8")
    return cp
