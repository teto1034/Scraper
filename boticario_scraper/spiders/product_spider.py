import scrapy


class ProductSpider(scrapy.Spider):
    name = "boticario_products"
    start_urls = [
        "https://www.boticario.com.br/corpo-e-banho/protetor-solar-e-bronzeamento/",
    ]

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
        