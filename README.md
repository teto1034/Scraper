# Marketplace Deal Hunter

Scrapers that collect product listings from popular Brazilian marketplaces,
match the same product across stores, flag products priced well below what
the other stores charge, and (later) buy them automatically and report
everything over Telegram.

> **Status:** early development. The scrapers and cross-store discount
> detection work; price validation, automatic purchasing and Telegram
> notifications are planned (see [Roadmap](#roadmap)).

## How it works

```
 ┌─────────────┐   ┌──────────────┐   ┌───────────────┐   ┌───────────────┐   ┌──────────┐   ┌──────────┐
 │  Scrapers   │──▶│  Pipelines   │──▶│ Product       │──▶│ Deal detector │──▶│  Buyer   │──▶│ Telegram │
 │ (per store) │   │ clean/filter │   │ matching      │   │ price vs.     │   │ checkout │   │  alerts  │
 │             │   │              │   │ across stores │   │ group median  │   │          │   │          │
 └─────────────┘   └──────────────┘   └───────────────┘   └───────────────┘   └──────────┘   └──────────┘
     working           working            working             working           planned        planned
```

1. **Scrape:** one Scrapy project per marketplace collects title, price and URL
   for every product in a search or category.
2. **Clean:** item pipelines strip currency symbols and stray characters (e.g.
   `\u000b`) from prices and drop items without a valid price.
3. **Match products** (`process/agg_items.py`): titles from every store are
   embedded with a multilingual sentence-transformer and clustered so that the
   same product sold by different stores gets the same `product_group_id`.
4. **Detect deals** (`process/find_discounts.py`): each item's price is
   compared with its group's median price; items far below the median are
   written to `process/discounts.xlsx`.
5. **Buy** *(planned)*: place orders for flagged deals, within configured
   spending limits.
6. **Notify** *(planned)*: send the deal, the price, the discount and the
   purchase result to a Telegram chat.

## Supported marketplaces

| Store | Folder | Spider name | Method | Notes |
|---|---|---|---|---|
| Amazon Brasil | `amazon_scraper/` | `amazon_products` | HTML via ScrapeOps proxy | Search for `notebook`, follows pagination |
| Magazine Luiza | `mglu_scraper/` | `mglu_products` | HTML via ScrapeOps proxy | Search for `notebook`, follows pagination; sponsored items not yet filtered |
| O Boticário | `boticario_scraper/` | `boticario_products` | HTML via ScrapeOps proxy | Sunscreen category; pagination disabled; sponsored items not yet filtered |
| Drogaria São Paulo | `drogasil_scraper/` | `drogasil_products` | VTEX Intelligent Search JSON API (no proxy) | Any search term (`-a query=...`), up to 50 pages × 48 items |
| AliExpress | `aliexpress_scraper/` | `aliexpress_products` | Internal search JSON API with a browser cookie | Search for `laptop`, up to 10 pages; needs `ALIEXPRESS_COOKIE` |

Every spider writes to `products.json` in its own folder, with items shaped
like:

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
ALIEXPRESS_COOKIE=cookie_header_copied_from_your_browser

# Planned
TELEGRAM_BOT_TOKEN=
TELEGRAM_CHAT_ID=
```

The HTML scrapers route requests through the [ScrapeOps](https://scrapeops.io)
proxy (JS rendering and anti-bot bypass). The free plan allows 1 concurrent
request, which is why `CONCURRENT_REQUESTS = 1`.

The AliExpress scraper calls the site's internal search API and needs the
`Cookie` header from a logged-in browser session. When the cookie expires,
AliExpress answers with an anti-bot block (`FAIL_SYS_USER_VALIDATE`); copy a
fresh cookie into `.env`.

## Running a scraper

Each marketplace is its own Scrapy project, so run it from inside its folder:

```bash
cd drogasil_scraper
scrapy crawl drogasil_products

# Drogaria São Paulo also takes a search term and a page limit
scrapy crawl drogasil_products -a query="vitamina c" -a max_pages=5
```

Output is set in each project's `FEEDS` setting and the file is **overwritten**
on every run. Don't add `-o file.json`: `-o` appends, which glues JSON arrays
together (`][`) and leaves an invalid file. If you need a different output
file, use `-O` (capital O, which overwrites).

## Finding discounts

After the scrapers have produced their `products.json` files:

```bash
cd process
python find_discounts.py   # writes discounts.xlsx
python agg_items.py        # optional: print the matched product groups only
```

The first run downloads the sentence-transformer model
(`paraphrase-multilingual-MiniLM-L12-v2`, about 470 MB).

### Product matching (`agg_items.py`)

1. **Clean titles:** lowercase, join numbers to their units (`500 ml` →
   `500ml`), remove punctuation (accented letters are kept).
2. **Embed:** every title is encoded with a multilingual model, since most
   titles are in Portuguese.
3. **Rule out impossible matches:** two items can't match when
   - they come from the **same store**, or
   - both titles contain **spec/model tokens** (`8gb`, `256gb`, `100ml`,
     `i5`, `a15`, ...) and those tokens differ. This stops an i5/8 GB laptop
     from matching an i7/16 GB one, which embeddings alone tend to miss.
4. **Cluster:** complete-linkage agglomerative clustering with a cosine
   similarity threshold of `0.85`. Every pair inside a group must be similar
   enough, so groups can't grow by chaining (A≈B and B≈C putting A and C
   together).
5. **Keep cross-store groups:** only groups found in at least 2 stores are
   returned.

### Deal detection (`find_discounts.py`)

1. Prices are converted from Brazilian format (`1.234,56`) to numbers.
2. Each item gets its group's median price.
3. `discount = (median - price) / median`; items above the threshold
   (currently `0.2`, i.e. 20% below the median) are saved to
   `discounts.xlsx`.

### Tuning

- **Threshold too low:** different products get grouped together (for example
  every notebook of the same brand). Raise `threshold` in `agg_items.py`.
- **Threshold too high:** the same product sold by two stores ends up in
  separate groups and has no median to compare against. Lower it.
- **Spec check too strict:** if one store leaves a spec out of the title (no
  `256gb`, for example), the two listings won't match. Loosen the rule to block
  only when the spec sets have nothing in common.

## Project structure

```
.
├── aliexpress_scraper/      # AliExpress
├── amazon_scraper/          # Amazon Brasil
├── boticario_scraper/       # O Boticário
├── drogasil_scraper/        # Drogaria São Paulo
│   ├── spiders/
│   │   └── product_spider.py
│   ├── pipelines.py         # FixPricePipeline: cleans prices, drops invalid items
│   ├── items.py
│   ├── settings.py          # proxy, pipelines, FEEDS output
│   ├── scrapy.cfg
│   └── products.json        # scraper output (git-ignored)
├── mglu_scraper/            # Magazine Luiza
├── process/
│   ├── agg_items.py         # matches the same product across stores
│   ├── find_discounts.py    # group medians and discount detection
│   └── discounts.xlsx       # output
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
- **Fixed queries:** most scrapers use hard-coded search terms or category
  URLs.
- **Small groups:** a product found in only 2–3 stores has a shaky median, and
  a matching mistake can show up as a fake "deal". See the planned external
  price check in the [Roadmap](#roadmap).
- **Scaling:** the similarity matrix and the clustering grow with the square
  of the number of products. A few thousand items is fine; tens of thousands
  will be slow and use a lot of memory.
- **AliExpress cookie:** the cookie expires and has to be refreshed by hand.

## Roadmap

- [x] Scrapers for Amazon, Magazine Luiza, Boticário, Drogaria São Paulo,
      AliExpress
- [x] Price cleaning / invalid-item pipelines
- [x] Cross-store product matching
- [x] Deal detection against the group median
- [ ] Check flagged deals against Mercado Livre prices before reporting them
- [ ] Get all product types (categories), not only one search per store
- [ ] Capture retail/list price alongside selling price
- [ ] Single runner for all scrapers
- [ ] Price history storage (e.g. SQLite) to detect fake "discounts"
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
