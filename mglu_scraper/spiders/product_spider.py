import scrapy
from common.categories import load_store
from urllib.parse import urlencode

class ProductSpider(scrapy.Spider):
    name = "mglu_products"
    store = "mglu"
    base_url = "https://www.magazineluiza.com.br"

    def __init__(self, query=None, max_pages=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        cfg = load_store(self.store)
        self.queries = [query] if query else cfg.get("queries", ["notebook"])
        self.max_pages = int(max_pages or cfg.get("max_pages") or 5)

    def search_url(self, query, page):
        return f"{self.base_url}/busca/{query}/?{urlencode({"page": page})}"

    async def start(self):
        for q in self.queries:
            yield scrapy.Request(self.search_url(q, 1), callback=self.parse,
                                 cb_kwargs={"query": q, "page": 1})

    def parse(self, response):
        # Each search result card carries this attribute in the raw HTML
        for product in response.css('div[data-testid="product-card-container"]'):
            yield {
                "asin": None,
                "title": " ".join(product.css('h3[data-testid="product-card-title"]::text').getall()).strip(),
                "price": "".join(
                    t.strip() for t in product.css(
                        'p[data-testid="product-card-price-final"] span[aria-hidden="true"] ::text'
                    ).getall()
                ) or None,
                "url": response.urljoin(product.css('a[data-testid="product-card-link"]::attr(href)').get() or ""),
                "source": "mglu",
            }

        # Follow pagination
        next_page = response.css('a[data-testid="pagination-circle-next"]::attr(href)').get()
        if next_page:
            yield response.follow(next_page, callback=self.parse)
