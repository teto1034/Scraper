import scrapy


class ProductSpider(scrapy.Spider):
    name = "mglu_products"
    start_urls = [
        "https://www.magazineluiza.com.br/busca/notebook/",
    ]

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
                # Still need to filter by data-ads-type
                "url": response.urljoin(product.css('a[data-testid="product-card-link"]::attr(href)').get() or ""),
                "source": "mglu",
            }

        # Follow pagination
        next_page = response.css('a[data-testid="pagination-circle-next"]::attr(href)').get()
        if next_page:
            yield response.follow(next_page, callback=self.parse)
