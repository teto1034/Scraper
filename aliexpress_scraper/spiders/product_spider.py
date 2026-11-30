import os
from urllib.parse import quote

import scrapy
from scrapy.http import JsonRequest

from common.categories import load_store


class ProductSpider(scrapy.Spider):
    """AliExpress Brasil search results via the site's internal search JSON API.

    Queries come from categories.yaml; override with
    scrapy crawl aliexpress_products -a query="notebook" -a max_pages=2

    Needs ALIEXPRESS_COOKIE in .env (copied from a logged-in browser session);
    without it AliExpress answers with a captcha, which BlockDetectionMiddleware
    turns into a pause.
    """

    name = "aliexpress_products"
    store = "aliexpress"
    base_url = "https://pt.aliexpress.com"
    api_url = base_url + "/fn/search-pc/index"
    page_version = "7ece9c0cc9cf2052db74f0d1b26b7033"

    def __init__(self, query=None, max_pages=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        cfg = load_store(self.store)
        self.queries = [query] if query else cfg.get("queries", ["notebook"])
        self.max_pages = int(max_pages or cfg.get("max_pages") or 5)
        self.cookie = os.getenv("ALIEXPRESS_COOKIE")  # .env is loaded by settings_base
        if not self.cookie:
            self.logger.warning("ALIEXPRESS_COOKIE not set; expect a captcha block")

    async def start(self):
        for q in self.queries:
            yield self.page_request(q, 1)

    def page_request(self, query, page):
        payload = {
            "pageVersion": self.page_version,
            "target": "root",
            "data": {"page": page, "g": "y", "SearchText": query, "origin": "y"},
            "eventName": "onChange",
            "dependency": [],
        }
        headers = {
            "Accept": "application/json, text/plain, */*",
            "Origin": self.base_url,
            "Referer": f"{self.base_url}/w/wholesale-{quote(query.replace(' ', '-'))}.html",
        }
        if self.cookie:
            headers["Cookie"] = self.cookie
        return JsonRequest(
            url=self.api_url,
            data=payload,
            headers=headers,
            callback=self.parse,
            cb_kwargs={"query": query, "page": page},
            dont_filter=True,  # same URL for every page; only the POST body differs
        )

    def parse(self, response, query, page):
        try:
            data = response.json()
        except ValueError:
            self.logger.error("Page %s of %r is not JSON: %s", page, query, response.text[:300])
            return

        result = (data.get("data") or {}).get("result") or {}
        items = ((result.get("mods") or {}).get("itemList") or {}).get("content") or []
        self.logger.info("%r page %s: %d items", query, page, len(items))

        for item in items:
            product_id = item.get("productId")
            prices = item.get("prices") or {}
            yield {
                "asin": None,
                "sku": product_id,
                "title": ((item.get("title") or {}).get("displayTitle") or "").strip(),
                "price": (prices.get("salePrice") or {}).get("formattedPrice"),
                "original_price": (prices.get("originalPrice") or {}).get("formattedPrice"),
                "rating": (item.get("evaluation") or {}).get("starRating"),
                "sold": (item.get("trade") or {}).get("tradeDesc"),
                "image": (item.get("image") or {}).get("imgUrl"),
                "url": f"{self.base_url}/item/{product_id}.html" if product_id else None,
                "category": query,
                "source": "aliexpress",
            }

        # Stop when a page is empty, the cap is hit, or all results were seen
        page_info = result.get("pageInfo") or {}
        total = page_info.get("totalResults")
        page_size = page_info.get("pageSize") or len(items) or 60
        if items and page < self.max_pages and (total is None or page * page_size < total):
            yield self.page_request(query, page + 1)
