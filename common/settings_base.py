"""Shared Scrapy settings for slow, polite, 24/7 scraping without paid proxies.

In each store's settings.py:
    from common.settings_base import *  # noqa
then override only what differs.
"""
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

ROBOTSTXT_OBEY = False
LOG_LEVEL = "INFO"

# --- Pace: slow and irregular -------------------------------------------
CONCURRENT_REQUESTS = 1
CONCURRENT_REQUESTS_PER_DOMAIN = 1
DOWNLOAD_DELAY = 8                    # seconds
DOWNLOAD_DELAY_JITTER = 0.5           # +/-50% random variation
AUTOTHROTTLE_ENABLED = True           # slows down further if the site gets slow
AUTOTHROTTLE_START_DELAY = 8
AUTOTHROTTLE_MAX_DELAY = 60
AUTOTHROTTLE_TARGET_CONCURRENCY = 0.5
DOWNLOAD_TIMEOUT = 45
RETRY_TIMES = 2
# 403/429/503 are treated as blocks by BlockDetectionMiddleware, not retried
RETRY_HTTP_CODES = [500, 502, 504, 522, 524, 408]

# --- Look like Chrome (TLS + HTTP/2 fingerprint) --------------------------
DOWNLOAD_HANDLERS = {
    "http": "scrapy_impersonate.ImpersonateDownloadHandler",
    "https": "scrapy_impersonate.ImpersonateDownloadHandler",
}
TWISTED_REACTOR = "twisted.internet.asyncioreactor.AsyncioSelectorReactor"
IMPERSONATE_BROWSER = "chrome"        # read by common.middlewares.ImpersonateMiddleware
COOKIES_ENABLED = True
DEFAULT_REQUEST_HEADERS = {
    "Accept-Language": "pt-BR,pt;q=0.9,en-US;q=0.8,en;q=0.7",
}

DOWNLOADER_MIDDLEWARES = {
    # Scrapy's own User-Agent ("Scrapy/2.x") would override the Chrome one
    "scrapy.downloadermiddlewares.useragent.UserAgentMiddleware": None,
    "common.middlewares.ImpersonateMiddleware": 100,
    "common.middlewares.BlockDetectionMiddleware": 950,
}

ITEM_PIPELINES = {
    "pipelines.FixPricePipeline": 100,
    "common.pipelines.SQLitePipeline": 900,
}

# Still written because process/agg_items.py reads products.json
FEEDS = {
    "products.json": {"format": "json", "encoding": "utf8", "mode": "overwrite", "indent": 2},
}

DB_PATH = str(ROOT / "data" / "prices.db")
BLOCK_STATE_PATH = str(ROOT / "data" / "blocks.json")
