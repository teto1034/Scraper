import scrapy
from common.categories import load_store
from urllib.parse import urlencode

class ProductSpider(scrapy.Spider):
    name = "olx_products"
    store = "olx"
    base_url = "https://www.olx.com.br"

    def __init__(self, query=None, max_pages=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        cfg = load_store(self.store)
        self.queries = [query] if query else cfg.get("queries", ["notebook"])
        self.max_pages = int(max_pages or cfg.get("max_pages") or 5)

    def search_url(self, query, page):
        return f"{self.base_url}/estado-sp?{urlencode({"q": query})}&{urlencode({"o": page})}"

    async def start(self):
        for q in self.queries:
            yield scrapy.Request(self.search_url(q, 1), callback=self.parse,
                                 cb_kwargs={"query": q, "page": 1})

    def parse(self, response, query=None, page=1):
        # Each search result card carries this attribute in the raw HTML
        for product in response.css('section.olx-adcard.olx-adcard__horizontal'):
            yield {
                "asin": None,
                "title": (product.css('h2.typo-body-large.olx-adcard__title.font-semibold::text').get() or "").strip(),
                "price": (product.css('h3.typo-body-large.olx-adcard__price.font-semibold::text').get() or "").strip(),
                "url": response.urljoin(product.css('a[data-testid="adcard-link"]::attr(href)').get() or ""),
                "source": "olx",
            }

        # Follow pagination
        next_page = response.xpath('//a[normalize-space(text()) = "Próxima página"]/@href').get()
        if next_page and page < self.max_pages:
            yield response.follow(next_page, callback=self.parse,
                                  cb_kwargs={"query": query, "page": page + 1})
