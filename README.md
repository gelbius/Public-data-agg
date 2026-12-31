# Public Data Dashboards

Dashboards built from **public data**. Every headline is computed from the source numbers, so nothing on the pages is typed by hand. Dashboards 01–02 use government data and refresh themselves every day; dashboard 03 is refreshed every weekday after the market close. Dashboard 04 is curated by hand from linked sources, and dashboards 05 and 06 are historical maps that rarely change (see below).

| # | Dashboard | What it shows |
|---|---|---|
| 01 | [The Consumer: an economic state of the union](dashboards/macro/) | Inflation, rates, jobs, wages, business price pressure, housing affordability, credit, who owns the wealth, sentiment and household spending in the US, plus what everyday items cost against pay since 1997 |
| 02 | [AI at work](dashboards/ai/) | How many US businesses use AI, which industries lead, and its effect on jobs so far (Census BTOS) |
| 03 | [Tech valuations & deals](dashboards/tech/) | Valuation multiples (TTM) by tech category, how they moved over 6 and 12 months, notable deals of the last six months, and the biggest private AI valuations |
| 04 | [AI 2027 vs reality](dashboards/ai2027/) | The AI 2027 scenario's 36 dated predictions scored against what happened, a scroll-driven seismograph of whether AI progress runs behind or ahead of the script, and a split-flap board of every prediction |
| 05 | [Two hundred years of American railroads](dashboards/railroads/) | A full-screen glowing map of every US railroad since 1827. Swipe sideways to move through time, scroll to zoom, tap a line to see when it was built and whether it is still in service |
| 06 | [The age of exploration, mapped](dashboards/ships/) | British, Dutch, Spanish and French ships from 1750 to 1855, drawn day by day from their logbooks. Tap a country to see its routes alone, tap a line to meet the ship and its captain |

**Films:** [The World's Water](films/worlds-water/), a 54-second short that rolls all of Earth's water into drops. The research and tables behind it are in [`data/water/`](data/water/). Neither is part of the site build.

Design follows the [Foundry Solutions](https://foundrysolutions.ai) brand. Charts use [Apache ECharts](https://echarts.apache.org).

---


## Share images

Links to any page unfurl in iMessage, Slack, X, etc. as a large card (Open Graph tags in each template, images in
`site/assets/og/`). The cards hold titles only, no numbers, so they never go stale. To redraw them after a title or
design change: `python3 pipeline/build.py && node tools/make_og_images.js` (needs Node + Playwright), then rebuild.

## YOLO mode

YOLO mode is the site's default look. Every page has a **YOLO** / **Exit YOLO** button in the top bar; YOLO is a night-black alter ego inspired by
Phase Loom from the [Astra Interaction Atlas](https://gelbius-foundry.github.io/astra-interaction-atlas/#phase-loom):
glowing threads that bend toward your pointer (WebGL), glass cards, poster type, neon charts, a ticker of the page's
key numbers, and line charts you can *play*: drag sideways across one and the pitch follows the data. It only restyles
(`site/assets/yolo.css`, `site/assets/yolo.js`); every number is the same. The choice is remembered per browser, and
Esc or the button returns to the forest. Reduced-motion settings get a still version.

## How it works

Think of it as a small kitchen that cooks fresh every morning:

```
 1. SHOP     pipeline/fetch.py   downloads raw data (FRED, BLS)    → data/<dashboard>/
 2. COOK     dashboards/*/compute.py  turns raw data into every number,
                                      chart series and headline sentence
 3. PLATE    pipeline/build.py   pours those numbers into the page → dist/
 4. SERVE    Cloudflare Pages    publishes dist/ to the web
```

A GitHub Action (`.github/workflows/refresh-data.yml`) runs steps 1–3 four times a day (8:47 AM, 10:47 AM, 3:47 PM and late evening Eastern), timed just after the big release windows. GitHub often starts scheduled runs hours late or skips one, so the extra runs are a safety net. If the data changed, it commits it, and Cloudflare redeploys automatically.

**Ground rules**
- Only public data. FRED is read through its official API with a free key (`FRED_API_KEY`, a GitHub Actions secret; get one at fredaccount.stlouisfed.org/apikeys). Without a key the pipeline falls back to FRED's public CSV files, which FRED stopped serving to cloud machines in Dec 2026, so locally they may still work. An optional free `BLS_API_KEY` raises the BLS rate limit.
- Sources so far: FRED (Federal Reserve Bank of St. Louis), BLS, BEA, EIA, Freddie Mac, University of Michigan, the Census Bureau's Business Trends and Outlook Survey, Zillow Research (free with attribution), and the Federal Reserve's Distributional Financial Accounts. We avoid data whose terms restrict reprinting (e.g. NAR's tables).
- Every number on a page comes from `compute.py`. Templates never contain hand-typed statistics.
- Every chart cites its exact source series and latest observation date, and has a "Show the data" table.
- Chart colors are tested for color-blind safety in both light and dark mode.
- **Every change badge (vs a year ago, vs last year) is color-graded:** green = better for households, red = worse, gray = neutral. Bigger changes get stronger color on a continuous gradient, and an ▲/▼ arrow always shows direction too. Use `viz.deltaBadge(value, {goodUp, full, text})`, where `goodUp` says whether up is good and `full` is the change size that earns the strongest color. Add `viz.deltaKey()` near the badges as the legend.
- Where a fair benchmark exists, color against it instead of zero. For example, household spending is colored by whether it grew **faster or slower than inflation**, not just up or down.
- On phones, swap wide charts for phone-native forms. The spending flow becomes a scroll-driven vertical flow (`viz.flowStory`): an overview, then one cluster of sub-categories per scroll step.

## Repo layout

```
pipeline/            shared tools
  fetch.py           download a dashboard's data (FRED, BLS, Census BTOS, Zillow, Fed wealth data, SEC)
  sec.py             SEC EDGAR company financials (needs SEC_USER_AGENT, see below)
  tech_snapshot.py   validate and write dashboard 03's price snapshot
  btos.py            extract Census BTOS questions by wording
  xlsx.py            tiny Excel reader (standard library only)
  series.py          time-series helpers (year-over-year, streaks, "lowest since"…)
  build.py           build every dashboard + the home page into dist/
dashboards/
  macro/             dashboard 01
  ai/                dashboard 02 (same four files)
  tech/              dashboard 03 (plus fin.py: trailing-12-month math from SEC filings)
    sources.json     which series to download
    compute.py       all the math and headline sentences
    template.html    page layout
    page.js          wires the data to the charts
site/                shared look and home page
  assets/foundry.css design system (brand colors, type, cards, light/dark)
  assets/viz.js      chart helpers (crosshair tooltips, bands, tables)
  hub.html           home page listing all dashboards
data/                downloaded raw data, committed so every number is traceable
```

## Run it on your own computer

You need Python 3.10 or newer. Nothing else to install.

```bash
python3 pipeline/fetch.py macro     # download fresh data (optional, data is committed)
python3 pipeline/build.py           # build the site into dist/
python3 -m http.server 8000 -d dist # open http://localhost:8000
```

## Refreshing dashboard 03 (tech)

The daily GitHub job skips dashboard 03. A scheduled Claude session refreshes it every weekday at 5:47 PM Eastern, after the market close:

1. Pulls market caps, share counts and split-adjusted closes through the owner's brokerage data connector: today, the previous trading day, 6 and 12 months ago, and month-end closes for the last 12 months (for the sector-multiples chart). Then runs `python3 pipeline/tech_snapshot.py build raw.json`. The script refuses to write if a ticker is missing or a market cap disagrees with shares × price.
2. Re-pulls SEC filings: `python3 pipeline/fetch.py tech --force`. The SEC requires a contact email in the request header. It comes from the `SEC_USER_AGENT` environment variable, set privately on the cloud environment. Never commit it.
3. Reviews the curated lists. `data/tech/deals.json` keeps every deal (the page filters by date, sector and type); new deals need a primary source link, and acquired private companies get their funding history and key investors. `data/tech/quotes.json` holds investor quotes, copied word for word with a link. `data/tech/private.json` holds private valuations. Delisted deal targets keep their SEC filings via `sec.cik` in `sources.json`.
4. Rebuilds, checks the page and pushes to `main`.

To run it yourself:

```bash
export SEC_USER_AGENT="public-data-agg dashboard you@example.com"
python3 pipeline/tech_snapshot.py dates          # the dates to pull closes for
python3 pipeline/tech_snapshot.py build raw.json # after writing raw.json (format in the script)
python3 pipeline/fetch.py tech --force
python3 pipeline/build.py
```

## Updating dashboard 04 (AI 2027 vs reality)

Dashboard 04 has no automatic download: its inputs are hand-curated JSON files in `data/ai2027/`, each with a `_doc` note explaining its fields.

- `predictions.json`: the 36 predictions, their verdicts, dates and source links. When new evidence lands, update `reality`, `verdict`, `actual` / `verdict_on`, and the `checkpoints` that feed the schedule-gap trend, then bump `as_of`.
- `events.json`: dated real-world events shown on the seismograph and in the telegraph slip. Every event needs a primary link.
- `scenario.json`: the AI 2027 scenario's own research-speed figures (quoted from ai-2027.com) that shape the red "script" curve.
- `story.json`: the scroll story. Readings in `{braces}` are filled in by `compute.py`, so the text never goes stale.
- `watch.json`: what to watch next.

Then run `python3 pipeline/build.py`. `compute.py` recomputes the counts, the trend, both curves and every reading quoted on the page.

## Updating dashboard 05 (railroads)

Nothing here refreshes daily. The page loads two prepared files, `data/railroads/rails.bin` (every line, squeezed to 1.4 MB) and `base.json` (states, lakes, cities). `moments.json` holds the captions and the stops behind the "Next moment" button; edit it freely, then rebuild. `mileage.csv` holds the official yearly miles.

To rebuild the map from scratch (for example when the U.S. DOT updates its rail map), put the downloads in a work folder as described at the top of each script, then:

```bash
pip install numpy scipy shapely pyogrio geopandas pyproj
python3 tools/railroads/fetch_network.py <work-folder>  # today's rail network, U.S. DOT
python3 tools/railroads/prepare.py <work-folder>        # dates every line, checks what is still in service
python3 tools/railroads/basemap.py <work-folder>        # states, lakes, cities
```

A link remembers the view: `/railroads/#1869.4` opens that year, and zooming adds the place to the address.
The page is always dark because the map is made of light, so it skips the YOLO and light/dark switches.

## Updating dashboard 06 (ships)

Nothing here refreshes daily: the logbooks are a finished collection (CLIWOC 2.1). `data/ships/moments.json` holds the captions and the stops behind "Next moment"; edit it freely, then rebuild. The other files in `data/ships/` are written by one script. To remake them, unzip `cliwoc21.gpkg` from [HistoricalClimatology.com](https://www.historicalclimatology.com/cliwoc.html) into a work folder, add Natural Earth's `ne_50m_land.zip`, then run:

```bash
pip install numpy shapely pyproj pyogrio geopandas
python3 tools/ships/prepare.py <work-folder>
```

The map shows logbooks that survived and were digitized, not all ship traffic. British logs end in 1829, so later years are almost all Dutch. Keep that caveat on the page.

A link remembers the view: `/ships/#1769.5` opens mid-1769.

---

## Publish with Cloudflare Pages

In the Cloudflare dashboard: **Workers & Pages → Create → Pages → Connect to Git**, pick this repo, then:

| Setting | Value |
|---|---|
| Production branch | `main` |
| Framework preset | None |
| Build command | `python3 pipeline/build.py` |
| Build output directory | `dist` |
| Environment variable | `PYTHON_VERSION` = `3.12` |

Every push to `main` (including the daily data commit) redeploys the site.

**Troubleshooting:** if Cloudflare stops deploying new commits (its Deployments page shows a "disconnected from your Git account" warning), the repo was probably renamed or the Cloudflare GitHub app lost access. Fix it under **Settings → Builds → Git repository → Manage**, make sure this repo is selected, then push a new commit. Pushes made while it was disconnected are not redeployed automatically.

## Add a new dashboard

1. Create `dashboards/<name>/` with `sources.json`, `compute.py` (a `compute(data_dir)` function returning `title`, `slug`, `description`, `fetched`, `hub_headline` and your sections), `template.html` and `page.js`. Copying `macro/` is the easiest start.
2. Run `python3 pipeline/fetch.py <name>` and `python3 pipeline/build.py`.
3. It appears on the home page automatically, and the daily job refreshes it too.

## License

Code: MIT (see `LICENSE`). Data: public-domain US government sources; see each dashboard's Method section for series and caveats. Exceptions: the 1826–1911 railroad map in dashboard 05 is by Jeremy Atack (Vanderbilt University), free to use with credit, and its base map is Natural Earth (public domain). The ship logbooks in dashboard 06 are CLIWOC 2.1 (García-Herrera et al. 2007, [doi.org/10.1594/PANGAEA.743343](https://doi.org/10.1594/PANGAEA.743343)), CC BY 3.0: credit is required. ECharts is Apache-2.0 (`site/assets/vendor/`).
