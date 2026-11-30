from urllib.parse import urlencode

import scrapy

from common.categories import load_store


class ProductSpider(scrapy.Spider):
    """Scrapes Drogaria São Paulo search results.

    The search page renders products with JavaScript and its "Carregar mais"
    button just requests the next page from VTEX Intelligent Search. We call
    that JSON API directly, so no JS rendering or HTML parsing is needed.

    Queries come from categories.yaml; override with
    scrapy crawl drogasil_products -a query="vitamina c" -a max_pages=5
    """

    name = "drogasil_products"
    store = "drogasil"
    base_url = "https://www.drogariasaopaulo.com.br"
    search_api = base_url + "/api/intelligent-search/v1/product-search/trade-policy/1"
    page_size = 48  # same as the site uses

    def __init__(self, query=None, max_pages=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        cfg = load_store(self.store)
        self.queries = [query] if query else cfg.get("queries", ["protetor solar"])
        mp = max_pages or cfg.get("max_pages")
        self.max_pages = int(mp) if mp else None

    def api_url(self, query, page):
        params = {
            "locale": "pt-BR",
            "sc": 1,
            "query": query,
            "count": self.page_size,
            "page": page,
        }
        return f"{self.search_api}?{urlencode(params)}"

    async def start(self):
        for q in self.queries:
            yield scrapy.Request(self.api_url(q, 1), callback=self.parse,
                                 cb_kwargs={"query": q, "page": 1})

    def parse(self, response, query, page):
        data = response.json()

        for product in data.get("products", []):
            yield {
                "asin": None,
                "sku": product.get("productId"),
                "title": product.get("productName", "").strip(),
                "price": self.extract_price(product),
                "url": response.urljoin(product.get("link", "")),
                "category": query,
                "source": "drogasil",
            }

        # Equivalent of clicking "Carregar mais"
        next_index = ((data.get("pagination") or {}).get("next") or {}).get("index")
        if next_index and (self.max_pages is None or next_index <= self.max_pages):
            yield scrapy.Request(self.api_url(query, next_index), callback=self.parse,
                                 cb_kwargs={"query": query, "page": next_index})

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
