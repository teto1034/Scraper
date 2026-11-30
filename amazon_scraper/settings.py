import sys
from pathlib import Path

# Make the shared `common` package (project root) importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.settings_base import *  # noqa: E402,F401,F403

BOT_NAME = "amzn_scraper"
SPIDER_MODULES = ["spiders"]
NEWSPIDER_MODULE = "spiders"

# Amazon is strict: go slow (randomised to ~7-22 s per page)
DOWNLOAD_DELAY = 15
AUTOTHROTTLE_START_DELAY = 15
