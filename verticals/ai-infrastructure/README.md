# AI infrastructure demo

A Lightdash demo project built on public data about the build-out of AI: the money, buildings, hardware and computing power behind it. Six sources, joined on the calendar quarter and the company:

- what AI hardware the United States imports and where it comes from (Census trade figures, monthly from 2013)
- what is being built: data centres, power plants and chip factories (Census construction spending, monthly from 1993)
- what the cloud companies spend and what the chip makers sell (SEC filings, quarterly)
- where the world's large AI clusters are and who owns them (Epoch AI)
- how many AI chips are sold each quarter and who buys them (Epoch AI)
- the world's largest AI data centres, their power and their plans to 2030 (Epoch AI)
- what the AI labs earn and raise, as reported, with Epoch AI's confidence in each figure (Epoch AI)
- TSMC's and Taiwan's AI server makers' revenue every month (Taiwan Stock Exchange)
- what the world's fastest public supercomputers run on (TOP500)

"AI Infrastructure" on analytics.lightdash.cloud, project `4ef72532-ae7c-43c7-84a4-7ca79461d185`: https://analytics.lightdash.cloud/projects/4ef72532-ae7c-43c7-84a4-7ca79461d185/home. It connects to BigQuery as the service account `lightdash-demo-ai-infra@lightdash-analytics.iam.gserviceaccount.com`.

Each loader pulls one source and replaces a raw table in BigQuery. dbt builds the models. Charts and dashboards are kept as code in `lightdash/`. A weekly GitHub Action reloads, rebuilds and redeploys. The layout follows `lightdash-demo-retail`, `lightdash-demo-energy` and `lightdash-demo-housing`.

## Setup

You need `uv`, Node 24, the Google Cloud CLI, access to the `lightdash-analytics` BigQuery project and a free Census API key (https://api.census.gov/data/key_signup.html), either in `CENSUS_API_KEY` or in `~/.census_api_key`.

```bash
make install
make auth
```

## Commands

Run `make` to list everything. The common ones:

```bash
make test                 # unit tests for the loader and the generated content
make load                 # reload every month (about five minutes)
make build                # dbt seed, run and test
make deploy               # deploy the semantic layer (set DBT_TARGET=ci, or it points at the dev datasets)
make upload               # upload charts and dashboards
```

## Where the data goes

| Dataset | Contents |
|---|---|
| `lightdash-analytics.lightdash_demo_ai_infrastructure_raw` | `census_imports`, `census_construction`, `sec_financials`, `epoch_gpu_clusters`, `epoch_chip_sales`, `epoch_chip_owners`, `epoch_data_centers`, `epoch_data_center_timelines`, `eia_electricity_sales`, `epoch_ai_companies`, `epoch_ai_company_revenue`, `epoch_ai_company_funding`, `twse_monthly_revenue`, `fed_twd_rate`, `top500_systems`, plus `_load_log` |
| `lightdash-analytics.lightdash_demo_ai_infrastructure`, `_stg` | Models Lightdash reads and the staging views under them (the `ci` target) |
| `lightdash-analytics.lightdash_demo_ai_infrastructure_dev`, `_dev_stg` | The same from a local `make build` |

`sources.yml` lists each source with its publisher, licence and attribution.

## Sources

| Source | What it holds | Licence |
|---|---|---|
| `census_imports` | US imports from the Census Bureau's [International Trade API](https://www.census.gov/data/developers/data-sets/international-trade.html) (`timeseries/intltrade/imports/hs`): value, value cleared for use in the US, estimated duty and quantity for every ten digit product code under 8542 (chips), 8471 (computers and servers), 8473 (computer parts), 8486 (chip-making machines), 851762 (data communication equipment) and 852351 (solid state storage), by country of origin and month from January 2013. Groups of countries are dropped. Every month is reloaded each time, because Census revises recent months | US government work, public domain |
| `census_construction` | US private construction spending by month and kind of building from January 1993, as spent and as a seasonally adjusted yearly rate, from Census's [construction spending](https://www.census.gov/construction/c30/c30index.html) spreadsheets (`privtime.xlsx`, `privsatime.xlsx`). Data centres are counted on their own from January 2014; the construction spending API stops at broader kinds, so the spreadsheets are used | US government work, public domain |
| `sec_financials` | Capital spending (cash paid for property and equipment) and revenue for Microsoft, Amazon, Alphabet, Meta, Oracle, CoreWeave, Nvidia, Broadcom and AMD, every figure as filed in their 10-Q and 10-K filings, from the SEC's [company facts API](https://www.sec.gov/search-filings/edgar-application-programming-interfaces). No key needed | Public records |
| `epoch_gpu_clusters` | Epoch AI's [GPU clusters](https://epoch.ai/data/gpu-clusters) list: owner, country, start date, chips, computing power in H100 equivalents, power draw and estimated cost. Clusters in China are anonymised and rounded. The public list thins out after early 2025 | CC BY 4.0 |
| `epoch_ai_chips` | Epoch AI's [AI chip sales](https://epoch.ai/data/ai-chip-sales) (`epoch_chip_sales`: chips sold by designer, chip and calendar quarter from 2022) and [AI chip owners](https://epoch.ai/data/ai-chip-owners) (`epoch_chip_owners`: chips bought by owner, chip and quarter), each with a median and a 5th to 95th percentile range, in chips and H100 equivalents | CC BY 4.0, cite Epoch AI |
| `epoch_data_centers` | Epoch AI's [AI data centers](https://epoch.ai/data/ai-data-centers): about a hundred of the largest AI data centres (`epoch_data_centers`) and a dated timeline of observations and plans for each to 2030 (`epoch_data_center_timelines`): power, computing power, capital and running cost, water | CC BY 4.0, cite Epoch AI |
| `eia_electricity` | Electricity sold each month in every US state and DC by sector (homes, businesses, industry, transport and the total), with revenue, customers and average price, from January 2010, from the EIA's [form EIA-861M](https://www.eia.gov/electricity/data/eia861m/) sales and revenue spreadsheet (`sales_revenue.xlsx`, no key needed) | US government work, public domain, cite EIA |
| `epoch_ai_companies` | Epoch AI's [Data on AI companies](https://epoch.ai/data/ai-companies): the labs (`epoch_ai_companies`), every revenue figure reported for them (`epoch_ai_company_revenue`) and their funding rounds (`epoch_ai_company_funding`). Most revenue figures are annualised run rates from press reports, each with Epoch's confidence (Confident, Likely, Uncertain) and source type | CC BY 4.0, cite Epoch AI |
| `twse_monthly_revenue` | Monthly revenue from January 2015 of TSMC, Foxconn (Hon Hai), Quanta, Wistron, Wiwynn and ASE, from the Taiwan Stock Exchange's monthly revenue summary of listed companies ([open data API](https://openapi.twse.com.tw/) for the newest month, the MOPS archive pages for earlier ones). This is the open route to TSMC's figures; TSMC's own site states no licence and its SEC 6-K filings are not machine readable | [Open Government Data License, version 1.0](https://data.gov.tw/license) (Taiwan), compatible with CC BY 4.0 |
| `fed_twd_rate` | New Taiwan dollars per US dollar each working day from 2000, from the Federal Reserve's [H.10 release](https://www.federalreserve.gov/releases/h10/hist/dat00_ta.htm), to put Taiwanese revenue in US dollars | US government work, public domain |
| `top500` | Every [TOP500](https://top500.org/) list from June 2012: the 500 fastest public supercomputers with country, maker, accelerator, LINPACK speed and power | No open licence stated ([Copyright TOP500.org](https://top500.org/imprint/)). No open source covers the same systems, so it is included at Josh's decision, 2026-12-03. Cite TOP500.org |

## Things to know before reading a chart

**Most AI chips arrive inside something else.** Graphics chips and processors are usually fitted to boards and built into servers abroad, so they are counted as servers or circuit boards, not chips. The bare chip figures are small.

**Graphics chips and central processors only have their own codes from July 2024.** Before that every processor shared one code, which the models call "Processors (all kinds before July 2024)".

**Servers and desktop units share one code.** Census does not separate them. The rise in value per unit since 2024 points to large AI servers.

**Not every dollar is AI.** The same products go into phones, laptops and cars. Keyboards, scanners and parts for typewriters and cash registers, which share some of the same headings, are left out (`dbt/seeds/product_groups.csv` decides what counts).

**Capital spending is more than AI.** It is everything a company pays for buildings and equipment, and leaves out equipment taken on finance leases. Since 2023 most of the growth has been data centres.

**Company quarters are turned into calendar quarters.** Cash flow figures are filed year to date, so each quarter is the year-to-date total less the one three months before. A three-month figure as filed is used only for each fiscal year's first quarter, because a few filers have tagged a full year as three months. Each fiscal quarter goes in the calendar quarter holding its midpoint (Oracle's quarter to August counts as July to September).

**Epoch's chip and data centre figures are estimates.** Each comes with a range. The newest quarter of chip sales and purchases is still being counted, so the models flag the last quarter counted in full (`is_reported_quarter`) and the charts stop there.

**AI lab revenue is mostly press reports.** Most of these labs are private, so most figures in `fct_ai_lab_revenue` are annualised run rates that the press reported, each with Epoch's confidence level. Charts show them as dated points and say so; filter on `is_whole_company_run_rate` to compare like with like.

**TOP500 is public supercomputers only.** The AI companies' own clusters are mostly not on it, so it shows how AI chips took over scientific and government computing, not the size of the AI build-out.

**Data centre quarters are snapshots.** `fct_data_centre_quarters` carries each data centre's latest figures as at each quarter's end, through to the end of 2030, holding the last known figure once Epoch's timeline ends. Add data centres up within a quarter, never across quarters. Quarters after today are plans (`is_plan`).

**Data centres buy electricity as businesses.** EIA counts them in the commercial sector with offices and shops, so growth there well beyond the rest of the US is mostly data centres. Some large data centres buy as industrial customers or straight from a power plant and do not show. Sectors overlap with "All sectors"; never add them together. The 2019 index (`electricity_index_2019`) works for any group of states because each row carries its state and sector's 2019 monthly average; use whole years.

**Construction kinds overlap.** Data centres are part of offices, which are part of all buildings, so never add kinds together.

**Twelve month blocks, not calendar years.** Comparisons use the twelve months to the newest month published against the twelve before, because the newest calendar year is never complete.

## Models

| Model | Grain |
|---|---|
| `fct_imports` | Month, country of origin and ten digit product code |
| `dim_products` | Ten digit product code, with a plain name and category |
| `fct_construction` | Month and kind of building |
| `fct_company_quarters` | Company and calendar quarter |
| `fct_gpu_clusters` | Cluster, or phase of a cluster; `added_` measures subtract the phase before |
| `fct_chip_sales` | Chip designer, chip and calendar quarter |
| `fct_chip_purchases` | Owner, chip and calendar quarter; joins the owner's company quarter |
| `fct_data_centre_quarters` | Data centre and calendar quarter, to the end of 2030, with the US state read from the address |
| `fct_electricity_sales` | Month, US state and sector |
| `fct_taiwan_monthly_revenue` | Month and Taiwanese company, in New Taiwan dollars and US dollars, with the same month a year before |
| `fct_ai_lab_revenue` | Reported revenue figure for an AI lab, with Epoch's confidence and source type |
| `fct_ai_lab_funding` | Funding round of an AI lab |
| `dim_ai_labs` | AI lab. Joins its revenue reports and funding rounds |
| `fct_top500_systems` | TOP500 list and rank, with country group and accelerator maker |
| `dim_quarters` | Calendar quarter to the end of 2030. The hub that joins company quarters, construction, imports, clusters, chip sales, chip purchases, data centres, electricity sales, Taiwanese monthly revenue, AI lab revenue reports and funding rounds, and the TOP500 lists on the quarter |
| `dim_us_states` | US state (and DC). The hub that joins electricity sales and the largest AI data centres on the state |
| `dim_companies` | Company. Joins each company's quarters and the clusters, chips and data centres it owns |
| `data_sources` | Raw table, with licence and last load |

Sources are joined in the semantic layer, not in dbt. Every fact table has a `primary_key` and every join a `relationship`, so Lightdash keeps totals right when one quarter or company matches many rows. The explores that join are AI build-out by quarter (`dim_quarters`), Companies (`dim_companies`), US states (`dim_us_states`) and AI computing clusters (each cluster to its owner and the owner's quarter). Filter each source on its own whole-quarter or reported flag (`is_in_whole_quarter`, `all_big_five_reported`) so the newest quarter is not part counted.

`fct_imports.country_group` keeps the eight countries that sent the most AI hardware in the latest twelve months and groups the rest, so charts by month and country stay under Lightdash's 5,000 row limit.

## Content

Two spaces. The AI build-out holds the dashboard of the same name, which joins every source, and AI chips and data centres. AI hardware imports holds AI hardware coming into the US and About the data. The chart and dashboard files in `lightdash/charts` and `lightdash/dashboards` are written by `lightdash/build_content.py` (`uv run python lightdash/build_content.py`), so change the script, not the files. The one exception is `charts/data-sources-and-loads.yml`, which is kept by hand.

`make upload` needs Node 24 and the 3.240.5 CLI. The two custom chart types in `lightdash/chart-types` are uploaded with `make upload-chart-types`. Do not change the `vite` pin or lock file of a chart type: the server build fails.

Around the dashboards:
- **The AI build-out is the verified lead dashboard.** `build_content.py` sets `verified: true` on it.
- **`make upload` pins it to the project home page**, through `lightdash/pin_home.py`. Pinning isn't part of content as code, so the script uses the API and only pins what isn't pinned already.
- **The AI Infrastructure analyst** (Ask AI) is defined in `lightdash/ai-agents/ai-infrastructure-analyst.yml` and uploaded with the content.
- **The Metrics Catalog groups metrics into five categories,** set in `dbt/lightdash.config.yml` and picked per model under `config.meta.spotlight`. The load log and helper baselines are hidden from the catalog.

See `docs/data-roadmap.md` for the open datasets that could be joined in next.

## Refresh

`.github/workflows/refresh.yml` runs on Mondays at 09:00 UTC and on every push to main. It needs these repo secrets: `GCP_SERVICE_ACCOUNT_KEY` (the service account's JSON key), `CENSUS_API_KEY`, `LIGHTDASH_API_KEY`, `LIGHTDASH_URL` and `LIGHTDASH_PROJECT_UUID`.
