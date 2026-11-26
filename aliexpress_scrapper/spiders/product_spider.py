import scrapy


class ProductSpider(scrapy.Spider):
    name = "aliexpress_products"
    start_urls = [
        "https://pt.aliexpress.com/w/wholesale-notebook.html?spm=a2g0o.home.search.0",
    ]

    def parse(self, response):
        # Each search result card carries this attribute in the raw HTML
        for product in response.xpath('//div[starts-with(@class, "us--modalContext--")]'):
            price_texts = [t.strip() for t in product.xpath('.//div[starts-with(@class, "us--price-sale--")]//text()').getall() if t.strip()]
            yield {
                "asin": None,
                "title": "".join(product.xpath('.//h3[starts-with(@class, "us--titleText")]//text()').getall()).strip() or None,
                "price": price_texts[0] if price_texts else None,
                "url": response.urljoin(product.xpath('.//a[contains(@class, "search-card-item")]/@href').get() or ""),
            }

        # Follow pagination
        # next_page = response.css('.//div[starts-with(@class, "pagination--pagination--)]/li/button').get()
        # if next_page:
        #     yield response.follow(next_page, callback=self.parse)
        