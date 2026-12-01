import scrapy
from common.categories import load_store
from urllib.parse import urlencode


class ProductSpider(scrapy.Spider):
    name = "boticario_products"
    store = "boticario"
    base_url = "https://www.boticario.com.br"
    start_urls = [
        "https://www.boticario.com.br/corpo-e-banho/protetor-solar-e-bronzeamento/",
    ]

    def __init__(self, query=None, max_pages=None, *args, **kwargs):
        super().__init__(*args, **kwargs)
        cfg = load_store(self.store)
        self.queries = [query] if query else cfg.get("queries", ["protetor solar"])
        self.max_pages = int(max_pages or cfg.get("max_pages") or 10)

    def search_url(self, query, page):
        return f"{self.base_url}/busca/?{urlencode({"q": query})}"

    async def start(self, query, page):
        for q in self.queries:
            yield scrapy.Request(self.search_url(q, 1), callback=self.parse,
                                 cb_kwargs={"query": q, "page": 1})

    def parse(self, response):
        # Each search result card carries this attribute in the raw HTML
        for product in response.css('article.showcase-item.carousel-slide'):
            yield {
                "sku": product.attrib.get('data-sku'),
                "brand": (product.css('span.showcase-item-brand::text').get() or "").strip() or None,
                # The visible span is sometimes abbreviated; the link's title attr has the full name
                "title": (
                    product.css('a.showcase-item-name::attr(title)').get()
                    or product.css('span.showcase-item-title::text').get()
                    or ""
                ).strip() or None,
                "price": (product.css('span.price-value::text').get() or "").strip() or None,
                # Still need to filter by data-ads-type
                "url": response.urljoin(product.css('a.showcase-card-link-overlay::attr(href)').get() or ""),
                "source": "boticario",
            }

        # Follow pagination
        # next_page = response.css('a[data-testid="pagination-circle-next"]::attr(href)').get()
        # if next_page:
        #     yield response.follow(next_page, callback=self.parse)
        