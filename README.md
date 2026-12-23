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
   for every product in the searches listed in `categories.yaml`. `runner.py`
   starts each store on its own schedule, 24/7, and every item is saved to
   `data/prices.db` with its price history.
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
| Store | Folder | Spider name | Method | Status |
|---|---|---|---|---|
| Drogaria São Paulo | `drogasil_scraper/` | `drogasil_products` | VTEX Intelligent Search JSON API | ✅ On the shared setup, runs in `runner.py` |
| Amazon Brasil | `amazon_scraper/` | `amazon_products` | HTML, Chrome TLS impersonation, no proxy | ✅ On the shared setup, runs in `runner.py` |
| Magazine Luiza | `mglu_scraper/` | `mglu_products` | HTML via ScrapeOps proxy (JS render) | ⏳ Not converted yet, disabled |
| O Boticário | `boticario_scraper/` | `boticario_products` | HTML via ScrapeOps proxy | ⏳ Not converted yet, disabled; pagination off |
| AliExpress | `aliexpress_scraper/` | `aliexpress_products` | Internal search JSON API with a browser cookie | ⏳ Not converted yet, disabled; needs `ALIEXPRESS_COOKIE` |
| Shopee | `shopee_scrapper/` | `shopee_products` | Playwright | ❌ Broken (parse code copied from Magalu), disabled |

"Shared setup" means the spider uses `common/` (see
[Scraping without paid proxies](#scraping-without-paid-proxies)) and reads its
queries from `categories.yaml`.

Every spider writes to `products.json` in its own folder (still read by
`process/`), and converted spiders also write to `data/prices.db`. Items look
like:

```json
{
  "title": "Protetor Solar Facial Episol FPS 60 Sec Oc 60g",
  "price": "97,72",
  "url": "https://www.drogariasaopaulo.com.br/..."
}
```

(`asin`, `sku`, `brand` and `category` are included where available;
`category` is the query from `categories.yaml` that found the item.)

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

`SCRAPEOPS_API_KEY` is only needed by the scrapers that haven't been converted
yet (Magazine Luiza, Boticário). Converted scrapers don't use a paid proxy.

The AliExpress scraper calls the site's internal search API and needs the
`Cookie` header from a logged-in browser session. When the cookie expires,
AliExpress answers with an anti-bot block (`FAIL_SYS_USER_VALIDATE`); copy a
fresh cookie into `.env`.

## Running 24/7

```bash
python runner.py --once   # run every enabled store once, then exit (good first test)
python runner.py          # loop forever
```

`runner.py` reads `categories.yaml`, starts each enabled store when it's due
(`interval_hours`, ±15% random jitter), waits 30–90 s between stores, and
re-runs `process/find_discounts.py` after each round. Each crawl is a separate
`scrapy crawl` process with a 3-hour timeout, so one failing spider doesn't
stop the loop. Stores paused after a block are skipped until the pause ends.

Edits to `categories.yaml` apply on the next check, with no restart:

```yaml
stores:
  amazon:
    enabled: true
    project: amazon_scraper
    spider: amazon_products
    interval_hours: 4      # time between runs
    max_pages: 5           # page cap per query
    queries:
      - notebook
      - monitor
```

Logs: `logs/runner.log` for the loop, `logs/<store>.log` for each crawl.
State: `data/runner_state.json` (when each store is next due) and
`data/blocks.json` (paused stores).

To start the runner at logon on Windows:

```powershell
schtasks /create /tn "DealHunter" /sc onlogon /rl limited /tr "pythonw \"C:\path\to\project\runner.py\""
```

## Running a single scraper

Each marketplace is its own Scrapy project, so run it from inside its folder:

```bash
cd amazon_scraper
scrapy crawl amazon_products                                  # queries from categories.yaml
scrapy crawl amazon_products -a query="monitor" -a max_pages=2
```

Converted spiders take `-a query=...` and `-a max_pages=...` to override
`categories.yaml`. Running a spider by hand ignores pauses in
`data/blocks.json`, so be careful with Amazon after a block.

## Scraping without paid proxies

Converted spiders import `common/settings_base.py` and run from your own IP.
They stay under the radar by being slow and looking like a real browser:

- **Pace:** 1 request at a time, `DOWNLOAD_DELAY` of 8 s by default (15 s for
  Amazon, 5 s for Drogasil) with ±50% jitter, plus AutoThrottle.
- **Fingerprint:** [scrapy-impersonate](https://github.com/jxlil/scrapy-impersonate)
  (curl_cffi) sends Chrome's TLS/HTTP2 fingerprint and headers. Scrapy's own
  `UserAgentMiddleware` is disabled, because its `Scrapy/2.x` User-Agent got
  Amazon to answer 503.
- **Block detection** (`common/middlewares.py`): a 403/429/503 response or a
  CAPTCHA/challenge page (Amazon, AliExpress, Cloudflare, DataDome, Imperva)
  stops the spider at once and pauses that store for 30 min, then 2 h, 6 h,
  24 h on repeated blocks. A run that finishes cleanly resets the pauses.

All requests come from one IP, so a hard block also affects normal browsing of
that site from the same network.

## Price database

`common/pipelines.py` writes every item to `data/prices.db` (SQLite):

| Table | Contents |
|---|---|
| `products` | One row per `(store, product_key)` (ASIN, SKU or URL): title, URL, category, first/last seen, last price |
| `prices` | Price history; a row is added only when a product is new or its price changed |

```sql
-- price history of one product
SELECT price, seen_at FROM prices WHERE store = 'amazon' AND product_key = 'B0XXXXXXX' ORDER BY seen_at;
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
├── runner.py                # 24/7 scheduler for all stores
├── categories.yaml          # queries, page caps and intervals per store
├── common/                  # shared by converted spiders
│   ├── settings_base.py     # pace, Chrome impersonation, pipelines
│   ├── middlewares.py       # ImpersonateMiddleware, BlockDetectionMiddleware
│   ├── blocks.py            # per-store pause/backoff state
│   ├── pipelines.py         # SQLitePipeline (price history)
│   └── categories.py        # categories.yaml loader
├── data/                    # prices.db, blocks.json, runner_state.json (git-ignored)
├── logs/                    # runner and per-store logs (git-ignored)
├── aliexpress_scraper/      # AliExpress
├── amazon_scraper/          # Amazon Brasil
├── boticario_scraper/       # O Boticário
├── drogasil_scraper/        # Drogaria São Paulo
│   ├── spiders/
│   │   └── product_spider.py
│   ├── pipelines.py         # FixPricePipeline: cleans prices, drops invalid items
│   ├── items.py
│   ├── settings.py          # imports common.settings_base, store overrides
│   ├── scrapy.cfg
│   └── products.json        # scraper output (git-ignored)
├── mglu_scraper/            # Magazine Luiza
├── shopee_scrapper/         # Shopee (broken)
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
- **Stale data in discount detection:** `process/` still reads every store's
  `products.json`, including stores that aren't running, so old prices get
  mixed in. It should read `data/prices.db` instead.
- **Hard-coded queries:** the unconverted scrapers (Magazine Luiza, Boticário,
  AliExpress, Shopee) still have hard-coded search terms or category URLs.
- **Single IP:** converted scrapers run from your own connection with no
  rotation; heavy use can get it blocked or shown CAPTCHAs.
- **Search only:** `categories.yaml` takes search terms, not category URLs.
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
- [x] Single runner for all scrapers (`runner.py`)
- [x] Scheduling (run scrapers periodically, 24/7)
- [x] Price history storage (SQLite, `data/prices.db`)
- [x] Scraping without paid proxies: Chrome impersonation, throttling, block
      detection and backoff (Drogaria São Paulo, Amazon)
- [x] Queries configured in `categories.yaml` (Drogaria São Paulo, Amazon)
- [ ] Discount detection reads `data/prices.db` instead of `products.json`
- [ ] Use price history to detect fake "discounts"
- [ ] Convert Magazine Luiza, Boticário and AliExpress to the shared setup
- [ ] Fix or replace the Shopee scraper
- [ ] Category URLs in `categories.yaml`, not only search terms
- [ ] Check flagged deals against Mercado Livre prices before reporting them
- [ ] Capture retail/list price alongside selling price
- [x] Telegram bot notifications (deals, and blocked or failing stores)
- [ ] Automatic purchasing with safety limits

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
