# Define your item pipelines here
#
# Don't forget to add your pipeline to the ITEM_PIPELINES setting
# See: https://docs.scrapy.org/en/latest/topics/item-pipeline.html


# useful for handling different item types with a single interface
from itemadapter import ItemAdapter
import re
from scrapy.exceptions import DropItem


class FixPricePipeline:
    def process_item(self, item):
        adapter = ItemAdapter(item)
        raw_price = adapter.get("price")
        match = self.extract_price(raw_price)
    
        if match:
            adapter["price"] = match.group(0)
            return item
        raise DropItem(f"Invalid or missing price for {adapter.get("title")}")

    @staticmethod
    def extract_price(price):
        if price:
            match = re.search(r"\d[\d.,]+", price)
            return match
        return