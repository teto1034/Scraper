"""Saves every scraped item to SQLite, with price history."""
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from itemadapter import ItemAdapter

SCHEMA = """
CREATE TABLE IF NOT EXISTS products (
    store       TEXT NOT NULL,
    product_key TEXT NOT NULL,     -- asin / sku / url
    title       TEXT,
    url         TEXT,
    category    TEXT,
    first_seen  TEXT,
    last_seen   TEXT,
    last_price  REAL,
    PRIMARY KEY (store, product_key)
);
CREATE TABLE IF NOT EXISTS prices (
    store       TEXT NOT NULL,
    product_key TEXT NOT NULL,
    price       REAL NOT NULL,
    seen_at     TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_prices_key ON prices(store, product_key, seen_at);
"""


def parse_brl(text):
    """'R$ 1.234,56' -> 1234.56"""
    if text is None:
        return None
    if isinstance(text, (int, float)):
        return float(text)
    m = re.search(r"\d[\d.]*(,\d+)?", str(text))
    if not m:
        return None
    return float(m.group(0).replace(".", "").replace(",", "."))


class SQLitePipeline:
    def __init__(self, db_path):
        self.db_path = db_path

    @classmethod
    def from_crawler(cls, crawler):
        return cls(crawler.settings["DB_PATH"])

    def open_spider(self, spider=None):
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(self.db_path, timeout=30)
        self.conn.executescript(SCHEMA)

    def close_spider(self, spider=None):
        self.conn.commit()
        self.conn.close()

    def process_item(self, item, spider=None):
        a = ItemAdapter(item)
        price = parse_brl(a.get("price"))
        store = a.get("source")
        key = a.get("asin") or a.get("sku") or a.get("url")
        if price is None or not store or not key:
            return item
        now = datetime.now(timezone.utc).isoformat(timespec="seconds")
        c = self.conn
        row = c.execute("SELECT last_price FROM products WHERE store=? AND product_key=?",
                        (store, key)).fetchone()
        if row is None:
            c.execute("INSERT INTO products VALUES (?,?,?,?,?,?,?,?)",
                      (store, key, a.get("title"), a.get("url"), a.get("category"), now, now, price))
        else:
            c.execute("UPDATE products SET title=?, url=?, category=?, last_seen=?, last_price=? "
                      "WHERE store=? AND product_key=?",
                      (a.get("title"), a.get("url"), a.get("category"), now, price, store, key))
        # Only add a history row when the price is new or changed
        if row is None or row[0] != price:
            c.execute("INSERT INTO prices VALUES (?,?,?,?)", (store, key, price, now))
        c.commit()
        return item
