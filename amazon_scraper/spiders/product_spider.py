from urllib.parse import urlencode

import scrapy

from common.categories import load_store


class ProductSpider(scrapy.Spider):
    """Amazon Brasil search results, one or more queries from categories.yaml.

    Override from the command line: scrapy crawl amazon_products -a query="monitor" -a max_pages=2
    """

    name = "amazon_products"
    store = "amazon"
    base_url = "https://www.amazon.com.br"

    def __init__(self, query=None, max_pages=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        cfg = load_store(self.store)
        self.queries = [query] if query else cfg.get("queries", ["notebook"])
        self.max_pages = int(max_pages or cfg.get("max_pages") or 5)

    def search_url(self, query, page):
        return f"{self.base_url}/s?{urlencode({'k': query, 'page': page})}"

    async def start(self):
        for q in self.queries:
            yield scrapy.Request(self.search_url(q, 1), callback=self.parse,
                                 cb_kwargs={"query": q, "page": 1})

    def parse(self, response, query, page):
        for product in response.css('div[data-component-type="s-search-result"]'):
            yield {
                "asin": product.attrib.get("data-asin"),
                "title": " ".join(product.css("h2 ::text").getall()).strip(),
                "price": product.css("span.a-price span.a-offscreen::text").get(),
                "url": response.urljoin(product.css("a.a-link-normal::attr(href)").get() or ""),
                "category": query,
                "source": "amazon",
            }

        has_next = response.css("a.s-pagination-next")
        if has_next and page < self.max_pages:
            yield scrapy.Request(self.search_url(query, page + 1), callback=self.parse,
                                 cb_kwargs={"query": query, "page": page + 1},
                                 headers={"Referer": response.url})
