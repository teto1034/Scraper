"""Runs every enabled store from categories.yaml on its own schedule, forever.

    python runner.py            # loop 24/7
    python runner.py --once     # run every enabled store once, then exit

Each crawl runs as a separate `scrapy crawl` process, so one crashing spider
can't take the loop down. Stores paused by BlockDetectionMiddleware
(data/blocks.json) are skipped until their pause ends. Logs go to logs/.
"""
import argparse
import json
import logging
import random
import subprocess
import sys
import time
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path

from common.blocks import blocked_until
from common.categories import load_all

ROOT = Path(__file__).resolve().parent
STATE = ROOT / "data" / "runner_state.json"
BLOCKS = ROOT / "data" / "blocks.json"
LOGS = ROOT / "logs"
CRAWL_TIMEOUT = 3 * 3600   # kill a crawl that hangs for more than 3 h
JITTER = 0.15

log = logging.getLogger("runner")


def setup_logging():
    LOGS.mkdir(exist_ok=True)
    fmt = logging.Formatter("%(asctime)s %(levelname)s %(message)s")
    fh = RotatingFileHandler(LOGS / "runner.log", maxBytes=5_000_000, backupCount=3, encoding="utf8")
    fh.setFormatter(fmt)
    sh = logging.StreamHandler()
    sh.setFormatter(fmt)
    log.addHandler(fh)
    log.addHandler(sh)
    log.setLevel(logging.INFO)


def load_state():
    return json.loads(STATE.read_text()) if STATE.exists() else {}


def save_state(state):
    STATE.parent.mkdir(exist_ok=True)
    STATE.write_text(json.dumps(state, indent=2))


def run_crawl(store, cfg):
    project = ROOT / cfg["project"]
    logfile = LOGS / f"{store}.log"
    cmd = [sys.executable, "-m", "scrapy", "crawl", cfg["spider"], "--logfile", str(logfile)]
    log.info("starting %s", store)
    started = time.time()
    try:
        result = subprocess.run(cmd, cwd=project, timeout=CRAWL_TIMEOUT)
        code = result.returncode
    except subprocess.TimeoutExpired:
        code = "timeout"
    log.info("%s finished (exit %s) in %.0f min", store, code, (time.time() - started) / 60)
    return code


def next_due(cfg, last_run):
    interval = cfg.get("interval_hours", 4) * 3600
    return last_run + interval * random.uniform(1 - JITTER, 1 + JITTER)


def run_discount_detection():
    """Refreshes process/discounts.xlsx after new data arrived."""
    try:
        subprocess.run([sys.executable, "find_discounts.py"], cwd=ROOT / "process", timeout=1800)
    except Exception as exc:  # noqa: BLE001
        log.warning("find_discounts failed: %s", exc)

def send_message():
    '''Sends message with discounts'''
    try:
        subprocess.run([sys.executable, "send_message.py"], cwd=ROOT / "process", timeout=45)
    except Exception as exc:
        log.warning("send_message failed: ", exc)

def loop(once=False):
    state = load_state()
    while True:
        stores = {k: v for k, v in load_all().items() if v.get("enabled")}  # re-read: edits apply live
        ran_any = False
        for store, cfg in stores.items():
            now = time.time()
            paused = blocked_until(BLOCKS, store)
            if paused:
                continue
            if not once and now < state.get(store, {}).get("due", 0):
                continue
            code = run_crawl(store, cfg)
            ran_any = True
            state[store] = {"last_run": now, "last_exit": code, "due": next_due(cfg, time.time())}
            save_state(state)
            # Gap between stores so the machine/network isn't busy non-stop
            time.sleep(random.uniform(30, 90))

        if ran_any:
            run_discount_detection()
            send_message()
        if once:
            return

        # Sleep until the next store is due (or a pause ends), checking at least every 10 min
        wakeups = [s.get("due", 0) for k, s in state.items() if k in stores]
        wakeups += [blocked_until(BLOCKS, k) for k in stores if blocked_until(BLOCKS, k)]
        delay = max(30, min([w - time.time() for w in wakeups] + [600]))
        log.info("sleeping %.0f min (next check %s)", delay / 60,
                 datetime.fromtimestamp(time.time() + delay).strftime("%H:%M"))
        time.sleep(delay)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--once", action="store_true", help="run every enabled store once and exit")
    args = parser.parse_args()
    setup_logging()
    try:
        loop(once=args.once)
    except KeyboardInterrupt:
        log.info("stopped")
