import asyncio
import logging

from scrapy import signals
from scrapy.exceptions import IgnoreRequest

from common.blocks import clear_block, record_block

log = logging.getLogger(__name__)

BLOCK_STATUSES = {403, 429, 503}
# Body markers that mean "you look like a bot" even with a 200 status
BLOCK_MARKERS = [
    b"/errors/validateCaptcha",          # Amazon
    b"api-services-support@amazon.com",  # Amazon robot check
    b"FAIL_SYS_USER_VALIDATE",           # AliExpress
    b"captcha-delivery.com",             # DataDome
    b"cf-chl-",                          # Cloudflare challenge
    b"_Incapsula_Resource",              # Imperva
]


class ImpersonateMiddleware:
    """Sets meta['impersonate'] so scrapy-impersonate sends a Chrome fingerprint."""

    def __init__(self, browser):
        self.browser = browser

    @classmethod
    def from_crawler(cls, crawler):
        return cls(crawler.settings.get("IMPERSONATE_BROWSER", "chrome"))

    def process_request(self, request, spider=None):
        request.meta.setdefault("impersonate", self.browser)


class BlockDetectionMiddleware:
    """Stops the spider at the first sign of bot blocking and pauses the store.

    The pause grows with each consecutive block (30 min, 2 h, 6 h, 24 h) and is
    saved in data/blocks.json, which runner.py checks before each run. A run
    that finishes without a block clears the strikes.
    """

    def __init__(self, crawler):
        self.crawler = crawler
        self.path = crawler.settings["BLOCK_STATE_PATH"]
        self.blocked = False
        crawler.signals.connect(self.spider_closed, signal=signals.spider_closed)

    @classmethod
    def from_crawler(cls, crawler):
        return cls(crawler)

    @staticmethod
    def store(spider):
        return getattr(spider, "store", spider.name)

    def process_response(self, request, response, spider=None):
        spider = spider or self.crawler.spider
        reason = None
        if response.status in BLOCK_STATUSES:
            reason = f"HTTP {response.status}"
        else:
            body = response.body[:200_000]
            for marker in BLOCK_MARKERS:
                if marker in body:
                    reason = f"marker {marker.decode()}"
                    break
        if reason is None:
            return response

        if not self.blocked:
            self.blocked = True
            pause = record_block(self.path, self.store(spider), reason)
            log.warning("%s blocked (%s) at %s; pausing %d min",
                        self.store(spider), reason, response.url, pause // 60)
            asyncio.ensure_future(self.crawler.engine.close_spider_async(reason="blocked"))
        raise IgnoreRequest(f"blocked: {reason}")

    def spider_closed(self, spider, reason):
        if not self.blocked and reason == "finished":
            clear_block(self.path, self.store(spider))
