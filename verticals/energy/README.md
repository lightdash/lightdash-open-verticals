# Energy demo: Britain's suppliers and grid, France and Europe

A Lightdash demo project built on real data about Great Britain's household energy suppliers: market share by supplier since 2004, how many suppliers there are and who has entered or left, customers switching, tariff prices against the price cap, what the cap is made of, and customer accounts by supplier and tariff type.

"Energy" on analytics.lightdash.cloud, project `f323954f-5f2a-4bc7-8c6a-f21d024e4f10`: https://analytics.lightdash.cloud/projects/f323954f-5f2a-4bc7-8c6a-f21d024e4f10/home. It connects to BigQuery as the service account `lightdash-demo-energy@lightdash-analytics.iam.gserviceaccount.com`.

Loaders pull each publisher's data and replace a raw table in BigQuery. dbt builds the models. Charts and dashboards will be kept as code in `lightdash/`. The layout follows `lightdash-demo-housing`.

## Setup

You need `uv`, Node 24, the Google Cloud CLI and access to the `lightdash-analytics` BigQuery project.

```bash
make install
make auth
```

## Commands

Run `make` to list everything. The common ones:

```bash
make test                       # loader unit tests
make load                       # load every source that has a new edition
make load SOURCE=ofgem_retail   # load one source
make load FORCE=1               # reload even if the edition is unchanged
make build                      # dbt seed, run and test
make deploy                     # deploy the semantic layer
make upload                     # upload charts and dashboards
```

## Where the data goes

| Dataset | Contents |
|---|---|
| `lightdash-analytics.lightdash_demo_energy_raw` | One table per source, plus `_load_log` |
| `lightdash-analytics.lightdash_demo_energy`, `_stg` | Models Lightdash reads and the staging views under them (the `ci` target) |
| `lightdash-analytics.lightdash_demo_energy_dev`, `_dev_stg` | The same from a local `make build` |

`sources.yml` lists every source with its publisher, licence and attribution lines.

## Sources

| Source | What it holds |
|---|---|
| `rte_eco2mix` | RTE's [éCO2mix](https://odre.opendatasoft.com/explore/dataset/eco2mix-national-cons-def/) for France: demand, generation by source, CO2 intensity and trade across each border, every half hour from 2023, for the country (`rte_eco2mix_national`) and for the 12 mainland regions (`rte_eco2mix_regional`). The last three months come from the real-time feed. Licence Ouverte v2.0 |
| `neso_generation_mix` | NESO's [historic GB generation mix](https://www.neso.energy/data-portal/historic-generation-mix): Britain's generation by source and carbon intensity every half hour (UTC) since 2009, refreshed daily. NESO Open Data Licence, "Supported by National Energy SO Open Data" |
| `ofgem_wholesale` | Five charts from Ofgem's [wholesale market indicators](https://www.ofgem.gov.uk/wholesale-market-indicators) (`ofgem_wholesale_chart_values`): monthly day-ahead gas and electricity prices, weekly forward prices, and spark and dark spreads. Same chart reading as `ofgem_retail` |
| `ons_consumer_prices` | ONS consumer price index (2015 = 100) for all items, electricity and gas, monthly since 1988 |
| `ember_generation` | Ember's [monthly electricity data](https://ember-energy.org/data/monthly-electricity-data) (`ember_generation_monthly`): generation, demand, net imports and emissions by area, month and source for 88 countries and regions (most European countries from 2015). CC BY 4.0 |
| `ember_wholesale_prices` | Ember's [European wholesale electricity prices](https://ember-energy.org/data/european-wholesale-electricity-price-data) (`ember_wholesale_prices_monthly`): average day-ahead price by country and month from 2015 (the UK from June 2016), in euros per MWh, sourced from ENTSO-E, EMR and SEMOpx. CC BY 4.0 |
| `citizens_advice_ratings` | Citizens Advice's [historic star rating data](https://www.citizensadvice.org.uk/policy/publications/historic-star-rating-data/): the overall star rating (every supplier rated since Q4 2017, including those since failed), the contact ease rating (from Q3 2020), the average call wait and complaints per 10,000 customers (current suppliers), each quarter. Read from the published Google Sheets the page links, found by chart title. Not an open licence: Citizens Advice reserves copyright and its [website terms](https://www.citizensadvice.org.uk/about-us/information/terms-and-conditions/) forbid commercial reuse without written permission. Included by Josh Elston-Green's decision of 2026-12-03, credited to Citizens Advice on every chart |
| `ofgem_retail` | All 21 charts on Ofgem's [retail market indicators](https://www.ofgem.gov.uk/retail-market-indicators) page, as one long table (`ofgem_chart_values`). Charts are found by title, because the chart ids change when Ofgem republishes |

## Models

| Model | Grain |
|---|---|
| `fct_market_share` | Supplier, fuel and quarter, 2004 on |
| `fct_active_suppliers` | Supplier group and month |
| `fct_supplier_entries_exits` | Quarter, 2016 on |
| `fct_switching` | Fuel and month, 2003 on |
| `fct_tariff_prices` | Tariff group and month, 2012 on |
| `fct_price_cap_costs` | Payment method, cap period and cost |
| `fct_supplier_accounts` | Supplier, fuel and tariff type (latest quarter only) |
| `fct_supplier_tariff_prices` | Supplier (latest month only) |
| `fct_ofgem_indicators` | Every chart as published, one row per filled cell |
| `fct_fr_grid` | France and half hour, 2023 on |
| `fct_fr_grid_regional` | French region and half hour, 2023 on |
| `fct_fr_border_flows` | Border and half hour, 2023 on |
| `fct_fr_grid_daily` | France or region, and day |
| `dim_months` | Month, 2003 on. The hub that joins the monthly sources in the semantic layer |
| `fct_wholesale_prices` | Fuel and month: day-ahead wholesale prices, 2009 on |
| `fct_consumer_prices` | CPI series and month, 1988 on |
| `fct_gb_grid_daily` | Day in UK time: Britain's supply, low carbon and fossil totals and CO2, 2009 on |
| `fct_gb_generation_by_source` | Day and source, 2009 on |
| `dim_countries` | Country or Ember region (EU, World). The hub for Ember's tables, with UK and France flags and each European country's CO2 place over the latest 12 months |
| `fct_power_by_country_month` | Country (or region) and month: generation, demand, emissions and the mix, from Ember |
| `fct_power_by_source` | Country (or region), month and source, from Ember |
| `fct_europe_wholesale_prices` | European country and month: day-ahead wholesale price in euros, 2015 on |
| `fct_supplier_ratings` | Supplier and quarter, Q4 2017 on: Citizens Advice star rating, contact ease, call wait and complaints. Joins electricity market share on supplier and quarter, and the month hub |
| `data_sources` | Raw table, with licence and last load |

Sources are joined in the semantic layer, not in dbt. Every joined table has a `primary_key` and every join a `relationship`, so Lightdash keeps totals right. Energy by month (`dim_months`) joins tariff prices, switching, wholesale prices, consumer prices and Britain's grid on the month; Britain's grid by day (`fct_gb_grid_daily`) joins France's grid on the day. `docs/data-roadmap.md` lists the next datasets worth joining.

## Content

Six dashboards in the "Energy" space, and one in "French grid": The supplier market, Prices and the price cap, Wholesale prices and bills, Britain's grid, Europe's power, and About the data. The supplier market ends with "Who serves customers best?", the Citizens Advice ratings set against market share. The chart and dashboard files in `lightdash/charts` and `lightdash/dashboards` are written by `lightdash/build_content.py` (`uv run python lightdash/build_content.py`), so change the script, not the files. `make upload` needs Node 24. The three custom chart types in `lightdash/chart-types` are uploaded with `lightdash upload --chart-types-only --allow-custom-dependencies`; charts do not pin a chart type version, so each instance renders the latest version that builds there.

Around the dashboards:

- **The four story dashboards are verified:** The supplier market, Prices and the price cap, Wholesale prices and bills, and Britain's grid, the ones the homepage leads with. `build_content.py` writes `verified: true` on them and `verified: false` on the rest, so the upload adds and removes the badge.
- **`make upload` pins it to the project home page,** with Britain's grid and Europe's power, through `lightdash/pin_home.py`. Charts that belong to a dashboard don't appear in the home page's pinned list, so the script pins dashboards only. Pinning isn't part of content as code, so the script calls the API and only pins what isn't pinned already.
- **The Energy analyst** (Ask AI) is defined in `lightdash/ai-agents/energy-analyst.yml` and uploaded with the content. Its instructions cover the data, the joins and the caveats (Ember against NESO CO2, France's regional estimate, Citizens Advice credit).
- **The Metrics Catalog groups metrics into six categories,** set in `dbt/lightdash.config.yml` and picked per model under `config.meta.spotlight`. The source list and the long-format Ofgem indicators table are hidden from the catalog but stay in Explore.

## The French grid

The "French grid" space holds content built on RTE's data: a dashboard, and two data apps.

| What | Where | How it was made |
|---|---|---|
| France grid replay | `lightdash/apps/france-grid-replay` | As code: `lightdash apps create`, then edited here |
| When to plug in | `lightdash/apps/when-to-plug-in` | In the Lightdash data app builder, then downloaded. The prompts are in `docs/demo/when-to-plug-in-prompts.md` |
| Day mix clock | `lightdash/chart-types/day-mix-clock` | A custom chart type, used by the clock on the dashboard |
| Grid at night | `lightdash-org/themes/grid-at-night` | A data app theme. It lives in its own folder so `make upload-theme` can only touch themes, never users, groups or roles |
| Region outlines | `lightdash/apps/france-grid-replay/src/grid/regionShapes.json` | The 12 mainland regions the replay app draws its map from, bundled with the app (IGN Admin Express via [france-geojson](https://github.com/gregoiredavid/france-geojson), Licence Ouverte) |

To change an app: edit `src/` in its folder, run `lightdash apps validate . --live --build` there (with the CLI's project set to this one: `lightdash config set-project --uuid f323954f-5f2a-4bc7-8c6a-f21d024e4f10`), then `lightdash upload --project f323954f-5f2a-4bc7-8c6a-f21d024e4f10 -p ./lightdash --apps <slug> --apps-only` from the repo root. Both apps have helper tests: `node --test tests/` in each folder. The weekly refresh uploads charts, dashboards and any app that sits on a dashboard (When to plug in), always from the files here, so commit an app change before the next refresh or it is replaced. France grid replay and the chart types are uploaded by hand.

## Data notes

- Ofgem mistypes one date in the retail price chart (September 2027 for September 2026). `fct_tariff_prices` counts months from each chart's first row and does not read the later dates.
- Ofgem spells suppliers differently between charts (`EON` and `E.ON`, `EDF` and `EDF Energy`). The `supplier_name` macro gives one spelling each.
- Supplier exits are published as negative numbers and are positive in `fct_supplier_entries_exits`.
- The page says some indicators reproduce third-party data with permission, without saying which. The licence has not been confirmed chart by chart.
- RTE publishes rows for 02:00 to 02:59 on the day the clocks go forward, an hour that does not exist. The loader drops them, so that day has 46 half hours. On the day the clocks go back RTE publishes the repeated hour once, so that day has 48.
- RTE leaves the odd half hour empty (midnight on 1 January 2026, for one). `slot` counts half hours since midnight in France, so a missing half hour is a gap in the numbers, not a shift.
- RTE publishes CO2 intensity for France only. `co2_g_per_kwh_estimate` in `fct_fr_grid_regional` shares France's emissions in each half hour between regions by how much gas, coal, oil and bioenergy each is running. It is an estimate and is labelled as one everywhere.
- Border flows are commercial exchanges, with RTE's sign: positive is power coming into France.
- Ember counts greenhouse gases over the whole life of each fuel (wood pellets and the gas supply chain included), so its CO2 per kWh for the UK runs well above NESO's chimney-only figure for Great Britain (218 against 130 grams in 2025). The Europe's power dashboard charts the two side by side.
- Ember's "United Kingdom" includes Northern Ireland; NESO's tables cover Great Britain. `dim_countries.is_uk` marks Ember's UK.
- Ember's European price file includes the current month while it runs; `fct_europe_wholesale_prices.is_complete_month` leaves it out of charts. Some countries have gaps (Switzerland, Montenegro, North Macedonia, Albania, Kosovo).
