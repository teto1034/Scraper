import sys
from pathlib import Path

# Make the shared `common` package (project root) importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.settings_base import *  # noqa: E402,F401,F403

BOT_NAME = "aliexpress_scraper"
SPIDER_MODULES = ["spiders"]
NEWSPIDER_MODULE = "spiders"

# AliExpress throws captchas (FAIL_SYS_USER_VALIDATE) quickly: keep it slow
DOWNLOAD_DELAY = 12
AUTOTHROTTLE_START_DELAY = 12

# The spider sends the browser Cookie header from .env as-is;
# Scrapy's cookie jar would otherwise rewrite it
COOKIES_ENABLED = False
