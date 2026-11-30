"""Per-store backoff state shared by BlockDetectionMiddleware and runner.py."""
import json
import time
from pathlib import Path

BACKOFF_STEPS = [30 * 60, 2 * 3600, 6 * 3600, 24 * 3600]  # seconds


def _load(path):
    p = Path(path)
    return json.loads(p.read_text()) if p.exists() else {}


def _save(path, state):
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(state, indent=2))


def record_block(path, store, reason):
    """Adds a strike and returns the pause length in seconds."""
    state = _load(path)
    entry = state.get(store, {"strikes": 0})
    step = BACKOFF_STEPS[min(entry["strikes"], len(BACKOFF_STEPS) - 1)]
    entry.update(strikes=entry["strikes"] + 1, until=time.time() + step, reason=reason)
    state[store] = entry
    _save(path, state)
    return step


def clear_block(path, store):
    state = _load(path)
    if store in state:
        del state[store]
        _save(path, state)


def blocked_until(path, store):
    """Unix time the store is paused until, or 0 if it isn't paused."""
    entry = _load(path).get(store)
    return entry["until"] if entry and entry["until"] > time.time() else 0
