from pathlib import Path

import yaml

CONFIG = Path(__file__).resolve().parent.parent / "categories.yaml"


def load_all():
    return (yaml.safe_load(CONFIG.read_text(encoding="utf8")) or {}).get("stores", {})


def load_store(store):
    """Config dict for one store from categories.yaml."""
    return load_all().get(store, {})
