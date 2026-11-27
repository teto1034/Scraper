import json
from urllib.parse import urlencode

import scrapy


class ProductSpider(scrapy.Spider):
    """Scrapes Drogaria São Paulo search results.

    The search page renders products with JavaScript and its "Carregar mais"
    button just requests the next page from VTEX Intelligent Search. We call
    that JSON API directly, so no JS rendering or HTML parsing is needed.
    """

    name = "drogasil_products"
    base_url = "https://www.drogariasaopaulo.com.br"
    search_api = base_url + "/api/intelligent-search/v1/product-search/trade-policy/1"
    page_size = 48  # same as the site uses

    # The JSON API works without a proxy or JS rendering, so skip ScrapeOps
    # (saves credits and is faster).
    custom_settings = {"SCRAPEOPS_PROXY_ENABLED": False}

    def __init__(self, query="protetor solar", max_pages=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.query = query
        self.max_pages = int(max_pages) if max_pages else None

    def api_url(self, page):
        params = {
            "locale": "pt-BR",
            "sc": 1,
            "query": self.query,
            "count": self.page_size,
            "page": page,
        }
        return f"{self.search_api}?{urlencode(params)}"

    async def start(self):
        yield scrapy.Request(self.api_url(1), callback=self.parse, cb_kwargs={"page": 1})

    # Scrapy < 2.13 compatibility
    def start_requests(self):
        yield scrapy.Request(self.api_url(1), callback=self.parse, cb_kwargs={"page": 1})

    def parse(self, response, page):
        data = json.loads(response.text)

        for product in data.get("products", []):
            yield {
                "asin": None,
                "title": product.get("productName", "").strip(),
                "price": self.extract_price(product),
                "url": response.urljoin(product.get("link", "")),
                "source": "drogasil",
            }

        # Equivalent of clicking "Carregar mais"
        next_page = (data.get("pagination") or {}).get("next") or {}
        next_index = next_page.get("index")
        if next_index and (self.max_pages is None or next_index <= self.max_pages):
            yield scrapy.Request(
                self.api_url(next_index),
                callback=self.parse,
                cb_kwargs={"page": next_index},
            )

    @staticmethod
    def extract_price(product):
        """Lowest available selling price, formatted like 'R$79,90'; None if unavailable."""
        prices = []
        for item in product.get("items", []):
            for seller in item.get("sellers", []):
                offer = seller.get("commertialOffer") or {}
                if offer.get("AvailableQuantity", 0) > 0 and offer.get("Price"):
                    prices.append(offer["Price"])
        if not prices:
            return None
        return "R$" + f"{min(prices):.2f}".replace(".", ",")
