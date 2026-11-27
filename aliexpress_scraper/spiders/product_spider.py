import scrapy
from scrapy.http import JsonRequest
import os
import dotenv

ALIEXPRESS_COOKIE = os.getenv("ALIEXPRESS_COOKIE")

class ProductSpider(scrapy.Spider):
    name = "aliexpress_products"
    api_url = "https://pt.aliexpress.com/fn/search-pc/index"
    search_text = "laptop"
    max_pages = 10  # safety cap
    # Send our raw Cookie header as-is (Scrapy's cookie jar would otherwise rewrite it)
    custom_settings = {"COOKIES_ENABLED": False}

    async def start(self):  # Scrapy >= 2.13 (start_requests was removed in 2.20)
        self.max_pages = int(self.max_pages)
        yield self.make_page_request(page=1)

    def make_page_request(self, page):
        payload = {
            "pageVersion": "7ece9c0cc9cf2052db74f0d1b26b7033",
            "target": "root",
            "data": {
                "page": page,
                "g": "y",
                "SearchText": self.search_text,
                "origin": "y",
            },
            "eventName": "onChange",
            "dependency": [],
        }

        headers = {
            "Accept": "application/json, text/plain, */*",
            "Origin": "https://pt.aliexpress.com",
            "Referer": f"https://pt.aliexpress.com/w/wholesale-{self.search_text}.html",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
            "Cookie": ALIEXPRESS_COOKIE,
        }

        return JsonRequest(
            url=self.api_url,
            data=payload,
            headers=headers,
            callback=self.parse,
            meta={"page": page},
            dont_filter=True,  # same URL for every page (POST body differs)
        )

    def parse(self, response):
        try:
            data = response.json()
        except ValueError:
            self.logger.error("Not JSON (captcha/block?): %s", response.text[:300])
            return

        page = response.meta["page"]

        # Anti-bot block: HTTP 200 but {"ret": ["FAIL_SYS_USER_VALIDATE", ...], "data": {"url": ".../punish..."}}
        if any("FAIL_SYS_USER_VALIDATE" in r for r in data.get("ret", [])):
            self.logger.error("Page %s BLOCKED by AliExpress anti-bot (captcha). "
                              "Add browser cookies or enable the proxy.", page)
            return
        result = data.get("data", {}).get("result", {})
        items = result.get("mods", {}).get("itemList", {}).get("content", [])  # a LIST

        self.logger.info("Page %s: %d items", page, len(items))

        for item in items:
            product_id = item.get("productId")
            prices = item.get("prices", {})
            yield {
                "product_id": product_id,
                "title": item.get("title", {}).get("displayTitle"),
                "price": prices.get("salePrice", {}).get("formattedPrice"),
                "original_price": prices.get("originalPrice", {}).get("formattedPrice"),
                "rating": item.get("evaluation", {}).get("starRating"),
                "sold": item.get("trade", {}).get("tradeDesc"),
                "image": item.get("image", {}).get("imgUrl"),
                "url": f"https://pt.aliexpress.com/item/{product_id}.html" if product_id else None,
                "page": page,
                "source": "aliexpress",
            }

        # Pagination: stop when a page returns nothing or we hit the cap
        page_info = result.get("pageInfo", {})
        total = page_info.get("totalResults")
        page_size = page_info.get("pageSize") or len(items) or 60
        has_more = items and page < self.max_pages and (total is None or page * page_size < total)

        if has_more:
            yield self.make_page_request(page + 1)
