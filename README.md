# Iowa Business Atlas

An end-to-end data engineering project on every active business entity registered in Iowa. A PostgreSQL pipeline (bronze, silver, gold) turns one raw, messy open-data file into a tested star schema, and a Streamlit dashboard explores it with maps and charts.

![Overview page](docs/screenshots/overview.png)

**Live demo:** _add link_

## Highlights

- **351,617** active entities processed, from a 211 MB download to a star schema, in repeatable, rebuildable steps.
- **Three-layer design** (bronze, silver, gold) with every change to a value flagged, so the raw record can always be traced.
- **Typo and abbreviation cleaning** of city names using the data itself (ZIP codes, spelling similarity), with safeguards so real towns are never merged.
- **Automated tests** that reconcile each layer against the one before it, so a wrong number fails the build.
- **Dashboard** with filters, an animated map of Iowa filling in over time, world and US-state maps, light and dark themes, and an organization search that never exposes corporation numbers.

## What the data shows

- **LLCs are 70.9%** of active entities (249,366), corporations 17.1% and non-profits 9.6%.
- **84.1%** of entities with a known head office are based in Iowa. About 53,700 are headquartered in other US states and 284 in other countries.
- Des Moines holds **7.9%** of Iowa head offices. Cedar Rapids, West Des Moines, Davenport and Ankeny follow.
- **Half** of the active entities became effective in 2020 or later (see the survivorship note under limitations).
- Registered agents are highly concentrated: 168,882 distinct agent names serve 351,617 entities, and a small group of commercial agents serves thousands each.

## Architecture

```mermaid
flowchart LR
  A["Iowa Data Hub<br/>ZIP of JSON Lines"] --> B[("Bronze<br/>raw, all text")]
  B --> C[("Silver<br/>typed, cleaned, flagged")]
  C --> D[("Gold<br/>star schema")]
  D --> E["Streamlit dashboard"]
  C -.-> F["City correction<br/>tables"]
  T["pytest checks"] -.-> C
  T -.-> D
```

| Layer | What happens | Main objects |
|---|---|---|
| **Bronze** | Raw records loaded exactly as received, all columns as text, plus `source_file` and `ingested_at`. | `bronze.iowa_businesses_raw` |
| **Silver** | Types applied, text cleaned, ZIPs validated, cities corrected, every change flagged. | `silver.iowa_businesses`, `silver.city_corrections`, `silver.intl_city_corrections` |
| **Gold** | Star schema for analysis and the app. | `fact_business_entity`, `dim_date`, `dim_corporation_type`, `dim_location`, aggregates |

## Data source

The Iowa Data Hub dataset of active business entities (dataset 554). Despite the `.json` URL, the download is a ZIP containing **JSON Lines** (one record per line), so the loader streams it line by line instead of loading 211 MB into memory. Each record has a corporation number, legal name, type, effective date, registered agent, and registered-agent and head-office address fields with coordinates. Check the portal's terms of use before reusing the data.

## How the layers are built

### Bronze

The download script saves and extracts the ZIP, and `load_bronze.py` streams the file in batches of 5,000 rows. It truncates and reloads inside one transaction, so a re-run is safe and a failure leaves the table untouched.

### Silver

- **Types:** dates, `NUMERIC(11,8)` coordinates, two-letter state codes, `corp_number` as the primary key (text, so leading zeros survive).
- **Text cleaning:** quotes, padding and repeated spaces removed through one shared SQL function.
- **ZIPs:** valid 5-digit or ZIP+4 only. 72 invalid registered-agent ZIPs (mostly 4-digit fragments) are set to `NULL` and flagged in `ra_zip_invalidated`.
- **Flags:** `ho_city_corrected`, `ra_city_corrected` and `ra_zip_invalidated` show exactly which values differ from the source.

### City cleaning

City names were the messiest field: typos (`CEDAR RAPIDS` written 20 ways), abbreviations (`MT. VERNON`), state codes typed into the city field (`IA`), and spelling variants (`DESMOINES`). The fixes are built as reviewable mapping tables, not hidden in a query, and applied in order:

1. **Deterministic normalization:** periods, trailing `IA`/`IOWA`, `MT`→`MOUNT`, `FT`→`FORT`, `HTS`→`HEIGHTS`, `SAINT`→`ST`, directional prefixes (`N. LIBERTY`→`NORTH LIBERTY`, only when the full name exists in the data).
2. **Spelling-variant merge:** forms that differ only by spaces (`DESMOINES`, `DES MOINES`) become the most common form in that ZIP, with a short override list for official spellings.
3. **ZIP-based fill:** a two-letter value (`OP`, `CH`, `IA`) is replaced by the dominant city of its ZIP, only when that city covers at least 90% of a ZIP with at least 5 rows.
4. **Fuzzy typo fix:** a rare value (under 5 rows) within 2 edits of its ZIP's dominant city is corrected. Real alternate cities such as `DES MOINES` inside a Windsor Heights ZIP are protected by the rarity rule, and a test checks it.

**International cities** have no comparable ZIP evidence, so they are cleaned per country: postal fragments and region or country words are stripped, the first remaining part is kept, typos are fixed against frequent cities in the same country, and a handful of hand-picked overrides cover cases rules cannot settle. About 150 values were corrected. Head-office rows with a blank country but a US-style address (4,294 rows) are treated as US for this step, and the country itself is left blank.

### Gold (star schema)

![Gold ERD](docs/erd_gold.png)

- **Grain:** one row per business entity (351,617 rows), with `entity_count` as the measure.
- **`dim_date`:** every calendar day from 1828 to 2027.
- **`dim_corporation_type`:** the state's 33 types, grouped into 7 categories (LLC, Corporation, Non-profit, Partnership, Cooperative, Financial & insurance, Other), plus a domestic/foreign flag.
- **`dim_location`:** a role-playing dimension used twice by the fact table (head office and registered agent), with a `region_group` (Iowa, other US state, US territory, international, unknown).
- **Unknown members:** each dimension has a `-1` row, so no foreign key is ever null and totals always add up to 351,617.
- **Aggregates:** `agg_registered_agents` (agents serving 10 or more entities) and `agg_map_grid` (1 km cells).
- **Coordinates:** each row has a status of `OK`, `MISSING` or `SUSPECT` (Iowa addresses outside Iowa's bounding box). Suspect points are excluded from maps.

## Data quality

`pytest` runs three suites against the live database:

- **Silver checks:** row counts match bronze, `corp_number` is unique, states and ZIPs are valid, coordinates are in range, text is clean, no city is split across two common spellings, and the flags reconcile exactly with the correction tables.
- **Gold checks:** the fact table matches silver, flag totals match, the unknown and Iowa classifications match silver, and the map grid covers every usable coordinate.
- **App checks:** every dashboard query reconciles with gold and honours the sidebar filters. Headless runs of each page catch errors, and a rule fails the build if any query touches the corporation number.

Failures stop the run. Known, expected exceptions (such as 2 unresolved short city codes) are explicit allowances in the tests, not silent passes.

## Dashboard

Built with Streamlit and Plotly, in light or dark mode.

- **Sidebar filters** (category, domestic or foreign, effective years) apply to every chart and map.
- **Overview:** KPI tiles, an animated density map ("press play" to watch Iowa fill in by effective year), category donut with a highlight control, top cities and head-office regions.
- **Geography:** density maps for head offices and registered agents, top cities, a world map by country, a US-states map, cities outside Iowa, and **Find an organization** (search by name, map, detail card).
- **Privacy by design:** corporation numbers and street addresses are never selected by the app queries, and registered-agent names are shown only for agents serving 10 or more entities.

![Geography page](docs/screenshots/geography.png)

## Project structure

```
active_iowa_pg/
├── .streamlit/config.toml     # themes and fonts
├── app/
│   ├── main.py                # app shell, sidebar, navigation
│   ├── queries.py             # all SQL for the dashboard
│   ├── ui.py, filters.py      # styling, components, filter object
│   └── views/                 # overview.py, geography.py
├── config/                    # db.py (connection), data.yaml (source settings)
├── sql/                       # silver and gold builds, correction tables, overrides
├── scripts/                   # download, create_schema, load_bronze, build_silver_layer, build_gold, export_erd
├── tests/                     # data quality, gold and app tests
├── docs/                      # ERD and screenshots
├── img/                       # Flag of Iowa
└── data/                      # downloaded files (git-ignored)
```

## Setup

**Requirements:** PostgreSQL with the `fuzzystrmatch` extension, and Python 3.12 or newer (developed on 3.14).

```
pip install sqlalchemy psycopg2-binary python-dotenv pyyaml requests pandas plotly streamlit pytest graphviz
```

Create a `.env` file in the project root with either a full URL or the separate parts:

```
DATABASE_URL=postgresql://user:password@localhost:5432/active_iowa
# or POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_HOST, POSTGRES_PORT, POSTGRES_DATABASE
```

## Run the pipeline

```
python scripts/download_data.py        # download and unzip the source file
python scripts/create_schema.py        # bronze, silver and gold schemas
python scripts/load_bronze.py          # stream the JSON Lines into bronze
python scripts/build_silver_layer.py   # correction tables, then silver
python scripts/build_gold.py           # star schema and aggregates
python -m pytest -v                    # data quality tests
streamlit run app/main.py              # open the dashboard
```

The optional `python scripts/export_erd.py` redraws the ERD as a PDF and PNG (needs the Graphviz program installed).

## Deployment

Only the **gold** schema is needed by the app, so only gold is restored to the hosted database (Neon). Restore with the direct connection string (`pg_restore --no-owner --no-privileges`), and give the app the pooled connection string through `DATABASE_URL`. Bronze and silver stay on the machine where the pipeline runs.

## Design decisions

- **Mapping tables, not hidden fixes.** Corrections are stored and reviewed before they are applied, and each changed value is flagged, so cleaning is auditable and reversible.
- **Evidence from the data itself.** ZIP codes and spelling frequency decide corrections. No outside city list is used.
- **Conservative by default.** A value stays as it is when the evidence is weak. A few typos are left in rather than risk a wrong merge.
- **Star schema with unknown members.** Joins are safe and every total reconciles to silver.
- **Tests as the safety net.** Every layer is checked against the layer before it, so a wrong number fails the build.

## Known limitations

- **Survivorship.** Only entities that are active today are included, so earlier years are undercounted and year-over-year trends are biased. "Effective year" is not "registrations per year".
- **Registered-agent names are not standardized**, so one company written two ways counts as two agents.
- **Some source values are wrong and are not fixed:** a few country codes (for example an Omaha address coded as Niue), junk in city fields (`TRAFFIC TICKET`), street addresses typed as cities, and 2 short city codes that cannot be resolved.
- **State and ZIP can disagree** on a few rows. The city was corrected and the state was not.
- **606 head offices and 564 registered agents** in Iowa have coordinates outside Iowa and are excluded from maps. About 12,100 entities have no head-office information at all.
- **Registered agents have no country field**, so they are treated as US, and the world maps cover head offices only.
- **International cleaning is heuristic**, with hand-picked overrides, and only about 300 rows are affected.
- A small number of effective dates are in the future (delayed-effective filings), and the oldest, from 1828 to 1859, are non-profits.

## Tech stack

PostgreSQL, Python, SQLAlchemy, psycopg2, PyYAML, pandas, Plotly, Streamlit, pytest, Neon.


## Author

Desmond Boako Obeng
