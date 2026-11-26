# Marketplace Deal Hunter

Scrapers that collect product listings from popular Brazilian marketplaces,
compare each price against its retail value, flag products with unusually large
discounts, buy them automatically, and report everything over Telegram.

> **Status:** early development. The scrapers work; discount detection,
> automatic purchasing and Telegram notifications are planned (see
> [Roadmap](#roadmap)).

## How it works

```
 ┌─────────────┐   ┌──────────────┐   ┌───────────────┐   ┌──────────┐   ┌──────────┐
 │  Scrapers   │──▶│  Pipelines   │──▶│ Deal detector │──▶│  Buyer   │──▶│ Telegram │
 │ (per store) │   │ clean/filter │   │ price vs.     │   │ checkout │   │  alerts  │
 │             │   │ normalize    │   │ retail value  │   │          │   │          │
 └─────────────┘   └──────────────┘   └───────────────┘   └──────────┘   └──────────┘
     working           working            planned           planned        planned
```

1. **Scrape:** one Scrapy project per marketplace collects title, price and URL
   for every product in a search or category.
2. **Clean:** item pipelines strip currency symbols and stray characters (e.g.
   `\u000b`) from prices and drop items without a valid price.
3. **Detect deals:** compare the current price with the retail value (list
   price / price history) and flag items above a discount threshold.
4. **Buy:** place orders for flagged deals, within configured spending limits.
5. **Notify:** send the deal, the price, the discount and the purchase result
   to a Telegram chat.

## Supported marketplaces

| Store | Folder | Spider name | Method | Output | Notes |
|---|---|---|---|---|---|
| Amazon Brasil | `amazon_scraper/` | `amzn_products` | HTML via ScrapeOps proxy | `products.json` | Search for `notebook`, follows pagination |
| Magazine Luiza | `mglu_scraper/` | `mglu_products` | HTML via ScrapeOps proxy | `products_2.json` | Search for `notebook`, follows pagination; sponsored items not yet filtered |
| O Boticário | `boticario_scrapper/` | `boticario_products` | HTML via ScrapeOps proxy | `products_3.json` | Sunscreen category; pagination disabled; sponsored items not yet filtered |
| Drogaria São Paulo | `drogasil_scrapper/` | `drogasil_products` | VTEX Intelligent Search JSON API (no proxy) | `products_4.json` | Any search term (`-a query=...`), up to 50 pages × 48 items |

Every spider yields items shaped like:

```json
{
  "title": "Protetor Solar Facial Episol FPS 60 Sec Oc 60g",
  "price": "97,72",
  "url": "https://www.drogariasaopaulo.com.br/..."
}
```

(`asin`, `sku` and `brand` are included where the store provides them.)

## Setup

Requires Python 3.12+.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
# source .venv/bin/activate     # macOS / Linux
pip install -r requirements.txt
```

Create a `.env` file in the project root:

```env
SCRAPEOPS_API_KEY=your_scrapeops_key

# Planned
TELEGRAM_BOT_TOKEN=
TELEGRAM_CHAT_ID=
```

The HTML scrapers route requests through the [ScrapeOps](https://scrapeops.io)
proxy (JS rendering and anti-bot bypass). The free plan allows 1 concurrent
request, which is why `CONCURRENT_REQUESTS = 1`.

## Running a scraper

Each marketplace is its own Scrapy project, so run it from inside its folder:

```bash
cd drogasil_scrapper
scrapy crawl drogasil_products

# Drogaria São Paulo also takes a search term and a page limit
scrapy crawl drogasil_products -a query="vitamina c" -a max_pages=5
```

Output is set in each project's `FEEDS` setting and the file is **overwritten**
on every run. Don't add `-o file.json`: `-o` appends, which glues JSON arrays
together (`][`) and leaves an invalid file. If you need a different output
file, use `-O` (capital O, which overwrites).

## Project structure

```
.
├── amazon_scraper/          # Amazon Brasil
├── mglu_scraper/            # Magazine Luiza
├── boticario_scrapper/      # O Boticário
├── drogasil_scrapper/       # Drogaria São Paulo
│   ├── spiders/
│   │   └── product_spider.py
│   ├── pipelines.py         # FixPricePipeline: cleans prices, drops invalid items
│   ├── items.py
│   ├── settings.py          # proxy, pipelines, FEEDS output
│   └── scrapy.cfg
├── requirements.txt
└── .env                     # secrets (git-ignored)
```

## Known limitations

- **Out-of-stock items:** Drogaria São Paulo lists in-stock products first and
  out-of-stock ones last. The spider only reads in-stock prices, so the tail of
  the results comes out with `price: null` and the pipeline drops it.
- **Result cap:** the VTEX search API stops paginating after 50 pages, so a
  single query returns at most 2,400 products even when more match. Narrower
  queries or categories are needed for full coverage.
- **Sponsored listings:** Magazine Luiza and Boticário results still include
  ads.
- **Fixed queries:** the HTML scrapers use hard-coded search/category URLs.

## Roadmap

- [x] Scrapers for Amazon, Magazine Luiza, Boticário, Drogaria São Paulo
- [x] Price cleaning / invalid-item pipelines
- [ ] Get all product types (categories), not only one search per store
- [ ] Capture retail/list price alongside selling price
- [ ] Shared item schema and a single runner for all scrapers
- [ ] Price history storage (e.g. SQLite) to detect fake "discounts"
- [ ] Deal detector with a configurable discount threshold
- [ ] Telegram bot notifications
- [ ] Automatic purchasing with safety limits
- [ ] Scheduling (run scrapers periodically)

## Automatic purchasing: safety notes

Buying without a human in the loop can spend real money fast. When this is
built, it should include:

- a **per-item and daily spending cap**,
- an **allow-list** of stores and categories,
- a **dry-run mode** (notify only) as the default,
- optionally, a **Telegram confirm button** before checkout,
- checks against pricing errors that stores may cancel, and against
  marketplace sellers with poor ratings.

Also review each marketplace's terms of service on scraping and automated
purchases.
