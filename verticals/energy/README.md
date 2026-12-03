# Energy: Britain's suppliers and grid, France and Europe

A [Lightdash](https://www.lightdash.com) showcase built on real, public energy data, kept entirely as code: loaders, a dbt project, and the charts, dashboards, data apps and custom chart types that sit on top. It is one of the [Lightdash open verticals](../../README.md).

It answers four sets of questions:

- **Great Britain's household energy market.** Who supplies Britain's homes and how that has changed since 2004, how many suppliers there are and who has come and gone, how many customers switch, what tariffs cost against the price cap, what the cap is made of, and how each supplier treats its customers. From Ofgem's retail market indicators and Citizens Advice's star ratings.
- **Wholesale prices and bills.** What gas and electricity cost on the wholesale market, against consumer prices. From Ofgem's wholesale market indicators and the ONS.
- **Britain's grid.** What Great Britain's electricity has been made from every half hour since 2009, and its carbon intensity. From NESO.
- **France and Europe.** What France's grid runs on every half hour since 2023, region by region, how much CO2 it emits and what crosses each border (from RTE's éCO2mix), and how Europe's countries make and price their power (from Ember). Two data apps sit on the French data: a replay of a day on the grid, and a "when to plug in" helper.

## Data sources

This folder contains code, not data: the loaders download each source from its publisher. `sources.yml` lists every source with its licence and the attribution lines that the "About the data" dashboard shows.

| Source | Publisher | Licence | Attribution |
|---|---|---|---|
| [Retail market indicators](https://www.ofgem.gov.uk/retail-market-indicators) | Ofgem | Open Government Licence v3.0 for Ofgem's own material. Some indicators reproduce third-party data with permission | Source: Ofgem retail market indicators. Contains public sector information licensed under the Open Government Licence v3.0. |
| [Wholesale market indicators](https://www.ofgem.gov.uk/wholesale-market-indicators) | Ofgem | Open Government Licence v3.0 for Ofgem's own material. Prices are assessed by price reporting agencies, credited by Ofgem on the page | Source: Ofgem wholesale market indicators. Contains public sector information licensed under the Open Government Licence v3.0. |
| [Consumer price inflation](https://www.ons.gov.uk/economy/inflationandpriceindices) | Office for National Statistics | Open Government Licence v3.0 | Source: Office for National Statistics, consumer price inflation. Licensed under the Open Government Licence v3.0. |
| [Historic GB generation mix](https://www.neso.energy/data-portal/historic-generation-mix) | National Energy System Operator (NESO) | NESO Open Data Licence | Supported by National Energy SO Open Data. |
| [éCO2mix](https://odre.opendatasoft.com/explore/dataset/eco2mix-national-cons-def/) | RTE | Licence Ouverte v2.0 (Etalab) | Source: RTE éCO2mix, via ODRÉ. Licence Ouverte v2.0. |
| [Monthly electricity data](https://ember-energy.org/data/monthly-electricity-data) | Ember | CC BY 4.0 | Source: Ember, monthly electricity data. Licensed under CC BY 4.0. |
| [European wholesale electricity prices](https://ember-energy.org/data/european-wholesale-electricity-price-data) | Ember | CC BY 4.0. Ember sources the prices from ENTSO-E, EMR and SEMOpx | Source: Ember, European wholesale electricity price data. Licensed under CC BY 4.0. |
| [Historic star rating data](https://www.citizensadvice.org.uk/policy/publications/historic-star-rating-data/) | Citizens Advice | Not an open licence: Citizens Advice reserves copyright, and its [website terms](https://www.citizensadvice.org.uk/about-us/information/terms-and-conditions/) forbid commercial reuse without written permission | Source: Citizens Advice energy supplier rating. © Citizens Advice. |

Ofgem's retail page says some indicators reproduce third-party data with permission. The tariff and price charts credit Energylinx, Energyhelpline and Cornwall Insight, so those figures are not covered by the Open Government Licence.

If you publish charts or screenshots made from this project, keep these attribution lines with them.

## Run it on your own Lightdash

You need:

- A Lightdash instance, Lightdash Cloud or [self-hosted](https://docs.lightdash.com/self-host/self-host-lightdash), and a personal access token for it
- A Google Cloud project with BigQuery, and the [Google Cloud CLI](https://cloud.google.com/sdk/docs/install)
- [`uv`](https://docs.astral.sh/uv/) and Node 24

### Environment variables for a local run

| Variable | Needed by | Value |
|---|---|---|
| `LIGHTDASH_URL` | `make deploy`, `make upload` and every other target that talks to Lightdash | The address of your Lightdash instance, such as `https://app.lightdash.cloud` |
| `LIGHTDASH_API_KEY` | The same targets | A Lightdash personal access token (Settings, then Personal access tokens). Uploading custom chart types and homepages needs Admin on the project |
| `LIGHTDASH_PROJECT` | The same targets | The UUID of your Lightdash project: printed by `lightdash deploy --create`, and in the project's URL |
| `GCP_PROJECT` | `make load`, `make build`, `make deploy` | Your Google Cloud project with BigQuery. Read by the loaders, `profiles/profiles.yml` and the dbt sources; without it they use the maintainers' project, which you cannot write to |
| Google credentials | `make load`, `make build`, `make deploy` | Run `make auth` to sign in with your own Google account (application default credentials, used by the default `dev` target). Or set `GOOGLE_APPLICATION_CREDENTIALS` to a service account key file and `DBT_TARGET=ci`, as the weekly refresh does. The account must be able to create tables and run jobs in BigQuery (for example the BigQuery Data Editor and BigQuery Job User roles) |

The weekly refresh sets these from each vertical's GitHub environment secrets. Locally, export them in your shell. A Lightdash target stops with `Set LIGHTDASH_URL ...`, `Set LIGHTDASH_API_KEY ...` or `Set LIGHTDASH_PROJECT ...` when one is missing; it never falls back to another instance.

Point the project at your own Google Cloud project, create the raw dataset the loaders write to, then install:

```bash
export GCP_PROJECT=<your-gcp-project>
bq mk --location=US "$GCP_PROJECT:lightdash_demo_energy_raw"
make install   # Python deps, dbt packages and the Lightdash CLI
make auth      # sign in to Google Cloud
```

Load the data and build the models. `make build` uses the `dev` target in `profiles/profiles.yml`, which signs in with your own Google account and writes to `lightdash_demo_energy_dev`.

```bash
make test                       # loader unit tests
make load                       # load every source that has a new edition
make load SOURCE=ofgem_retail   # load one source
make load FORCE=1               # reload even if the edition is unchanged
make build                      # dbt seed, run and test
```

Create a Lightdash project from the dbt project, then upload the content. The Makefile reads your Lightdash URL and token from the environment:

```bash
export LIGHTDASH_URL=<your-lightdash-url>
export LIGHTDASH_API_KEY=<your personal access token>
cd dbt && lightdash deploy --create "Energy" --profiles-dir ../profiles --select tag:lightdash && cd ..
export LIGHTDASH_PROJECT=<uuid of the project you just created>
lightdash upload --chart-types-only --allow-custom-dependencies --project "$LIGHTDASH_PROJECT" -p ./lightdash
make upload-theme   # the data app theme, uploaded to your organization
make upload         # charts, dashboards, the AI agent and the data app on a dashboard
```

The spaces in `lightdash/spaces` are open to everyone in the project and name no users, so they upload as they are. After that, `make deploy` and `make upload` redeploy your changes. Both stop with a message if `LIGHTDASH_PROJECT` is not set. Run `make` to list every command.

`DBT_TARGET=ci` switches to the `ci` target, which uses application default credentials (a service account key named by `GOOGLE_APPLICATION_CREDENTIALS`, or Workload Identity Federation) and the `lightdash_demo_energy` dataset. That is what the weekly refresh uses.

## How it fits together

Each loader pulls one publisher's data and replaces a raw table in BigQuery, only if the new table is not much smaller than the old one, so a truncated download never wipes good data. dbt builds the models. The monorepo's weekly `Refresh` workflow reloads any source with a new edition, rebuilds and redeploys, at the `cron` in `showcase.json`.

| Dataset | Contents |
|---|---|
| `lightdash_demo_energy_raw` | One table per source, plus `_load_log` |
| `lightdash_demo_energy`, `_stg` | Models Lightdash reads and the staging views under them (the `ci` target) |
| `lightdash_demo_energy_dev`, `_dev_stg` | The same from a local `make build` |

## Sources

| Source | What it holds |
|---|---|
| `rte_eco2mix` | RTE's [éCO2mix](https://odre.opendatasoft.com/explore/dataset/eco2mix-national-cons-def/) for France: demand, generation by source, CO2 intensity and trade across each border, every half hour from 2023, for the country (`rte_eco2mix_national`) and for the 12 mainland regions (`rte_eco2mix_regional`). The last three months come from the real-time feed. Licence Ouverte v2.0 |
| `neso_generation_mix` | NESO's [historic GB generation mix](https://www.neso.energy/data-portal/historic-generation-mix): Britain's generation by source and carbon intensity every half hour (UTC) since 2009, refreshed daily. NESO Open Data Licence, "Supported by National Energy SO Open Data" |
| `ofgem_wholesale` | Five charts from Ofgem's [wholesale market indicators](https://www.ofgem.gov.uk/wholesale-market-indicators) (`ofgem_wholesale_chart_values`): monthly day-ahead gas and electricity prices, weekly forward prices, and spark and dark spreads. Same chart reading as `ofgem_retail` |
| `ons_consumer_prices` | ONS consumer price index (2015 = 100) for all items, electricity and gas, monthly since 1988 |
| `ember_generation` | Ember's [monthly electricity data](https://ember-energy.org/data/monthly-electricity-data) (`ember_generation_monthly`): generation, demand, net imports and emissions by area, month and source for 88 countries and regions (most European countries from 2015). CC BY 4.0 |
| `ember_wholesale_prices` | Ember's [European wholesale electricity prices](https://ember-energy.org/data/european-wholesale-electricity-price-data) (`ember_wholesale_prices_monthly`): average day-ahead price by country and month from 2015 (the UK from June 2016), in euros per MWh, sourced from ENTSO-E, EMR and SEMOpx. CC BY 4.0 |
| `citizens_advice_ratings` | Citizens Advice's [historic star rating data](https://www.citizensadvice.org.uk/policy/publications/historic-star-rating-data/): the overall star rating (every supplier rated since Q4 2017, including those since failed), the contact ease rating (from Q3 2020), the average call wait and complaints per 10,000 customers (current suppliers), each quarter. Read from the published Google Sheets the page links, found by chart title. Not an open licence: Citizens Advice reserves copyright and its [website terms](https://www.citizensadvice.org.uk/about-us/information/terms-and-conditions/) forbid commercial reuse without written permission. Credited to Citizens Advice on every chart |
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

To change an app: edit `src/` in its folder, run `lightdash apps validate . --live --build` there (with the CLI's project set to yours: `lightdash config set-project --uuid $LIGHTDASH_PROJECT`), then `lightdash upload --project $LIGHTDASH_PROJECT -p ./lightdash --apps <slug> --apps-only` from the repo root. Both apps have helper tests: `node --test tests/` in each folder. The weekly refresh uploads charts, dashboards and any app that sits on a dashboard (When to plug in), always from the files here, so commit an app change before the next refresh or it is replaced. France grid replay and the chart types are uploaded by hand.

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

## Licence

The code in this folder is released under the [MIT licence](../../LICENSE). The data belongs to its publishers and is used under the licences listed above.
