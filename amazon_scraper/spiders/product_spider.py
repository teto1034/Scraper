import scrapy


class ProductSpider(scrapy.Spider):
    name = "amazon_products"
    start_urls = [
        "https://www.amazon.com.br/s?k=notebook",
    ]

    def parse(self, response):
        # Each search result card carries this attribute in the raw HTML
        for product in response.css('div[data-component-type="s-search-result"]'):
            yield {
                "asin": product.attrib.get("data-asin"),
                "title": " ".join(product.css("h2 ::text").getall()).strip(),
                "price": product.css("span.a-price span.a-offscreen::text").get(),
                "url": response.urljoin(product.css("a.a-link-normal::attr(href)").get() or ""),
                "source": "amazon",
            }

        # Follow pagination
        next_page = response.css("a.s-pagination-next::attr(href)").get()
        if next_page:
            yield response.follow(next_page, callback=self.parse)
