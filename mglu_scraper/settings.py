import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import os
from dotenv import load_dotenv

# Loads variables from .env into the system environment
load_dotenv()

SCRAPEOPS_API_KEY = os.getenv("SCRAPEOPS_API_KEY")

BOT_NAME = 'mglu_scraper'


SPIDER_MODULES = ['spiders']
NEWSPIDER_MODULE = 'spiders'

ROBOTSTXT_OBEY = False

DOWNLOAD_DELAY = 1

SCRAPEOPS_PROXY_ENABLED = False
# Magalu blocks plain proxy requests (500 from ScrapeOps); these settings return a 200
SCRAPEOPS_PROXY_SETTINGS = {'country': 'br', 'render_js': True, 'bypass': 'generic_level_3'}

# Add In The ScrapeOps Monitoring Extension
EXTENSIONS = {
'scrapeops_scrapy.extension.ScrapeOpsMonitor': 500, 
}

LOG_LEVEL = 'INFO'

DOWNLOADER_MIDDLEWARES = {

    ## ScrapeOps Monitor
    'scrapeops_scrapy.middleware.retry.RetryMiddleware': 550,
    'scrapy.downloadermiddlewares.retry.RetryMiddleware': None,
    
    ## Proxy Middleware
    'scrapeops_scrapy_proxy_sdk.scrapeops_scrapy_proxy_sdk.ScrapeOpsScrapyProxySdk': 725,
}

# Max Concurrency On ScrapeOps Proxy Free Plan is 1 thread
CONCURRENT_REQUESTS = 1 

ITEM_PIPELINES = {
    "pipelines.FixPricePipeline": 100,
}

FEEDS = {
    "products.json": {
        "format": "json",
        "encoding": "utf8",
        "overwrite": True,
        "indent": 2,
    },
}