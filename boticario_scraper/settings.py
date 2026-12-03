import sys
from pathlib import Path

# Make the shared `common` package (project root) importable
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from common.settings_base import *  # noqa: E402,F401,F403

BOT_NAME = "boticario_scraper"
SPIDER_MODULES = ["spiders"]
NEWSPIDER_MODULE = "spiders"
