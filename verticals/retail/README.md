# UK retail at Christmas

A Lightdash demo project built on open data about Christmas in British shops. It has two halves, and a third dashboard that joins more open data to the first:

- **How Britain shops at Christmas.** How much busier the Christmas weeks are than the rest of the year, which kinds of shop depend on them, how Black Friday has pulled spending into November, and how much is bought online. From the Office for National Statistics' retail sales, reloaded each month, and daily Revolut card spending published by ONS about every two weeks.
- **What moves Christmas shopping.** Shop visits, consumer prices, the weather and bank holidays joined to the card spending: is this Christmas really bigger after prices, does Black Friday fill shops or online baskets, and does the weather keep anyone at home.
- **Inside a gift retailer's peak season.** The run-up to Christmas inside one real UK online giftware retailer, from its published invoices for December 2009 to December 2011.

Loaders pull each publisher's data and replace a raw table in BigQuery. dbt builds the models. Charts and dashboards are kept as code in `lightdash/`. The layout follows `lightdash-demo-energy` and `lightdash-demo-housing`.

## Setup

You need `uv`, Node 24, the Google Cloud CLI and access to the `lightdash-analytics` BigQuery project.

```bash
make install
make auth
```

### Environment variables for a local run

| Variable | Needed by | Value |
|---|---|---|
| `LIGHTDASH_URL` | `make deploy`, `make upload` and every other target that talks to Lightdash | The address of your Lightdash instance, such as `https://app.lightdash.cloud` |
| `LIGHTDASH_API_KEY` | The same targets | A Lightdash personal access token (Settings, then Personal access tokens). Uploading custom chart types and homepages needs Admin on the project |
| `LIGHTDASH_PROJECT` | The same targets | The UUID of your Lightdash project: printed by `lightdash deploy --create`, and in the project's URL |
| Google Cloud project | `make load`, `make build`, `make deploy` | Not read from the environment yet: this vertical uses the `lightdash-analytics` project, written in `loaders/bq.py` (`PROJECT`), `profiles/profiles.yml` and `dbt/models/staging/_sources.yml` (`database`). To run it in your own Google Cloud project, change all three |
| Google credentials | `make load`, `make build`, `make deploy` | Run `make auth` to sign in with your own Google account (application default credentials, used by the default `dev` target). Or set `GOOGLE_APPLICATION_CREDENTIALS` to a service account key file and `DBT_TARGET=ci`, as the weekly refresh does. The account must be able to create tables and run jobs in BigQuery (for example the BigQuery Data Editor and BigQuery Job User roles) |

The weekly refresh sets these from each vertical's GitHub environment secrets. Locally, export them in your shell. A Lightdash target stops with `Set LIGHTDASH_URL ...`, `Set LIGHTDASH_API_KEY ...` or `Set LIGHTDASH_PROJECT ...` when one is missing; it never falls back to another instance.

## Commands

Run `make` to list everything. The common ones:

```bash
make test                           # unit tests for the loaders and the generated content
make load                           # load every source that has a new edition
make load SOURCE=ons_retail_sales   # load one source
make load FORCE=1                   # reload even if the edition is unchanged
make build                          # dbt seed, run and test
make deploy                         # deploy the semantic layer
make upload                         # upload charts and dashboards
```

## Where the data goes

| Dataset | Contents |
|---|---|
| `lightdash-analytics.lightdash_demo_retail_raw` | One table per source, plus `_load_log` |
| `lightdash-analytics.lightdash_demo_retail`, `_stg` | Models Lightdash reads and the staging views under them (the `ci` target) |
| `lightdash-analytics.lightdash_demo_retail_dev`, `_dev_stg` | The same from a local `make build` |

`sources.yml` lists every source with its publisher, licence and attribution lines.

## Sources

| Source | What it holds | Licence |
|---|---|---|
| `ons_retail_sales` | Every series in the ONS [Retail Sales Index](https://www.ons.gov.uk/businessindustryandtrade/retailindustry/datasets/retailsales) time series file, monthly from 1988, as one long table (`ons_series_values`). The models read the online sales series from it, picked by series id, never by title | Open Government Licence v3.0 |
| `ons_retail_pounds` | ONS [retail sales in pounds](https://www.ons.gov.uk/businessindustryandtrade/retailindustry/datasets/poundsdatatotalretailsales), not seasonally adjusted: average weekly sales for about fifty sectors, monthly from 1986 (`ons_pounds_values`) | Open Government Licence v3.0 |
| `ons_revolut_spending` | ONS [UK spending on Revolut debit cards](https://www.ons.gov.uk/economy/economicoutputandproductivity/output/datasets/revolutspendingondebitcards): daily spending per account from January 2020, as 7-day rolling averages, by category, by age and the share online (`revolut_spending_values`). The loader finds the newest file from the dataset's landing page, because each release has a new file name | Open Government Licence v3.0 (data from Revolut) |
| `ons_retail_footfall` | ONS [UK retail footfall](https://www.ons.gov.uk/economy/economicoutputandproductivity/output/datasets/ukretailfootfall) from BT Active Intelligence: weekly shop visits from July 2024 by region and by kind of place, 2023 = 100 (`footfall_values`). Weeks end on a Sunday. The loader takes the newest dated file from the landing page | Open Government Licence v3.0 (data from BT Active Intelligence) |
| `ons_consumer_prices` | Four ONS [consumer price indices](https://www.ons.gov.uk/economy/inflationandpriceindices/timeseries/d7bt/mm23) (all items, food, clothing, household goods), monthly from 1988, 2015 = 100 (`cpi_values`), one ONS API call per series | Open Government Licence v3.0 |
| `open_meteo_weather` | [Open-Meteo historical weather](https://open-meteo.com/en/docs/historical-weather-api) (ERA5): daily temperature, rain, snow and sunshine from January 2020 for twelve cities, one per footfall region (`weather_daily`). Reloaded every run. The free API is for non-commercial use, which this showcase is | CC BY 4.0 |
| `govuk_bank_holidays` | [GOV.UK bank holidays](https://www.gov.uk/bank-holidays) for England and Wales, Scotland and Northern Ireland (`bank_holidays`). gov.uk lists 2021 onwards only | Open Government Licence v3.0 |
| `uci_online_retail_ii` | [Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii): 1,067,371 invoice lines from a UK online giftware retailer, 1 December 2009 to 9 December 2011 (`uci_invoice_lines`). Loaded once | CC BY 4.0 |
| `insolvency_service_companies` | [Company insolvency statistics](https://www.gov.uk/government/collections/company-insolvency-statistics-releases), record-level data: every company that entered insolvency in England, Wales and Scotland since January 2016, counted by month, kind of insolvency and industry code, with no company names (`company_insolvencies`). Monthly | OGL v3.0 |
| `cdrc_retail_centres` | Consumer Data Research Centre [retail centre boundaries, typology and open indicators](https://data.geods.ac.uk/dataset/retail-centre-boundaries-and-open-indicators) (DOI 10.20390/retailcentres2022): the 6,423 UK retail centres of the 2021 boundaries with a point inside each (`cdrc_retail_centres`), the 2022 typology and indicators for the 1,245 with at least 50 retail units (`cdrc_typology`, `cdrc_indicators`), the classification hierarchy and the centre to output area lookup. The files need a free GeoDS login, so they were downloaded once on 3 December 2026 and kept in `data/cdrc/`, reduced by `scripts/derive_cdrc_retail_centres.py`. Fixed edition, loaded once. Attribution: "The data for this research have been provided by the Consumer Data Research Centre, an ESRC data investment, under project ID CDRC 498-01, ES/L011840/1; ES/L011891/1" | OGL v3.0 |
| `boe_consumer_credit` | Bank of England [consumer credit](https://www.bankofengland.co.uk/statistics/money-and-credit) to UK households from the Bank of England Database, monthly from March 1993: credit cards (`LPMVZRJ`, `LPMVZRE`, `LPMVZQX`, `LPMVZQS`, `LPMVZQO`, `LPMVZQH`) and all consumer credit excluding the Student Loans Company (`LPMBI2O`, `LPMBI2P`, `LPMB3PS`, `LPMB3PT`, `LPMB3PU`, `LPMB3PV`): the amount owed, net lending and gross lending, each seasonally adjusted and not, in £m (`boe_consumer_credit`). The whole series is reloaded with each monthly release. The Bank's legal page puts the Database under the Open Government Licence; its general website terms, which ask for permission, do not apply to it | OGL v3.0 |

## Two things to know before reading a chart

**ONS months are four or five weeks long.** They are reporting periods, not calendar months, so a five week month is bigger than a four week month for that reason alone. Every ONS chart compares an average week in each month, never the month's total. The Christmas charts also use the figures that are not seasonally adjusted, because the adjusted ones remove the peak.

**Card spending is per Revolut account.** Revolut customers are younger and more urban than the UK as a whole, and the index is not adjusted for inflation. Each day's figure is the average of the seven days ending on it, so Black Friday shows up in the figures for the week after it. The Christmas models compare each day with an average day in the October before, which lines the years up.

**The joined data is matched on the same seven days.** A Revolut figure for a Sunday is the average of Monday to Sunday, the same days as the ONS footfall week ending that Sunday, and `dim_days` gives each day the weather of the seven days ending on it. So card spending, shop visits and weather join on one date. Prices join by month; months ONS has not priced yet carry the newest month's prices forward and are marked. The UK's weather is the plain average of twelve cities.

**The gift retailer is history.** Its data is from 2009 to 2011 and describes one business, most of whose customers were shops buying stock. It is never combined with the ONS figures. Insolvencies are: see `docs/data-roadmap.md`. Three rules shape its numbers:

- The publisher's two sheets both hold 1 to 9 December 2010. Staging keeps those days once.
- A sale cancelled the same day by the same customer, for the same product, quantity and price, counts as neither a sale nor a cancellation. Two such mistakes (about £168,000 and £77,000) are bigger than any real day's sales.
- The data stops on 9 December 2011, so the two years are compared over the 14 weeks from 3 September to 9 December.

The retailer did not record which customers were businesses. A "bulk buyer" is a customer whose typical order is 200 items or more.

## Models

| Model | Grain |
|---|---|
| `fct_retail_sales` | Sector and month, 1986 on |
| `fct_internet_sales` | Sector and month, 2006 on |
| `fct_ons_series` | ONS series and month, every series as published |
| `fct_christmas_spending` | Spending category or age band and day, 1 November to 6 January, each Christmas from 2020 |
| `fct_christmas_peaks` | Spending category or age band and Christmas: the peak day, and the highest day in Black Friday week and the week before Christmas |
| `fct_card_spending` | Spending category, age band or online share and day, every day from 2020, with spending after price rises |
| `fct_footfall_weeks` | Region or kind of place and week, from July 2024 |
| `dim_days` | Day from 2020: UK weather that day and that week, bank holidays, days to Christmas |
| `dim_region_weather_days` | Footfall region and day: the weather in its largest city |
| `dim_months` | Month from 1988: consumer prices and the factor to state pounds in the newest month's prices |
| `fct_order_lines` | Invoice line |
| `fct_orders` | Invoice |
| `fct_daily_sales` | Trading day and kind of customer |
| `fct_product_run_up` | Christmas product, season (2010 or 2011) and week of the run-up |
| `fct_consumer_credit` | Kind of credit (credit cards, other consumer credit) and month, 1993 on: amount owed, net and gross lending, seasonally adjusted and not, and growth on the year the Bank's way. Other consumer credit is all consumer credit less cards, so student loans are left out |
| `fct_company_insolvencies` | Month, country, kind of insolvency and industry class, 2016 on. Retail rows carry the ONS sector, and `fct_retail_sales` joins it one-to-many on sector and month in the semantic layer |
| `dim_retail_centres` | UK retail centre (CDRC), with its kind, region, retail units, typology and indicators, and the footfall kind of place and region it belongs to |
| `bridge_retail_centre_output_areas` | Retail centre and census output area it overlaps, with the share of the centre in each |
| `dim_footfall_places` | Each place the ONS footfall covers (UK, nations, regions, three kinds of place): the hub between footfall and retail centres |
| `dim_customers` | Customer |
| `dim_products` | Stock code |
| `data_sources` | Raw table, with licence and last load |

## Joins in the semantic layer

- `fct_card_spending` joins `dim_days` (weather and holidays), `dim_months` (prices) and `fct_footfall_weeks` as `uk_footfall` (UK shop visits that week).
- `fct_footfall_weeks` joins `dim_days` (UK weather), `dim_region_weather_days` as `region_weather` (the region's own weather), and `fct_card_spending` three times: `card_all`, `card_shopping` and `card_online`.
- `fct_christmas_spending` joins `dim_days` and `dim_months`; `fct_retail_sales` joins `dim_months`.
- `dim_footfall_places` joins `fct_footfall_weeks` (one-to-many, on the place) and `dim_retail_centres` (one-to-many, on the centre's footfall kind of place or region), so a chart can set a place's shop visits beside its centres' online risk. Both sides have primary keys; use averages or distinct counts across the two, not sums. `dim_retail_centres` joins `bridge_retail_centre_output_areas` one-to-many.

- `fct_consumer_credit` joins `dim_months` (prices), `fct_ons_series` as `retail_volume` (the ONS retail sales volume, change on a year before, series J45U) and `fct_retail_sales` as `all_retail_sales` (all retailing, that month), all many-to-one on the month.

Chart fields from an aliased join are named after the alias, such as `card_shopping_average_against_seven_days_before`.

## Content

Two spaces and six dashboards: How Britain shops at Christmas, What moves Christmas shopping, When shops go bust, Britain's high streets, A gift retailer's peak season, 2009 to 2011, and About the data. The chart and dashboard files in `lightdash/charts` and `lightdash/dashboards` are written by `lightdash/build_content.py` (`uv run python lightdash/build_content.py`), so change the script, not the files. The one exception is `charts/data-sources-and-loads.yml`, which is kept by hand.

The shopper dashboard holds a data app, The Christmas countdown (`lightdash/apps/christmas-countdown`): pick a spending category or age band and a day between 1 November and 6 January, and it shows that day in every Christmas since 2020 and when each one peaked. It reads `fct_christmas_spending`. Its logic has tests (`node --test lightdash/apps/christmas-countdown/tests/logic.test.mjs`).

The gift retailer dashboard holds a second, The Christmas order book (`lightdash/apps/christmas-order-book`): pick a Christmas product and the week you would order it, and it shows how many other shops had already bought it. It reads `fct_product_run_up`. Its week and summary logic has tests (`node --test lightdash/apps/christmas-order-book/tests/logic.test.mjs`); check an app with `lightdash apps validate <app folder> --build --live`, which runs against the CLI's current project, so run `lightdash config set-project --uuid 379b9052-a427-4319-84ba-482ef45886b2` first. `make upload` uploads both because a dashboard tile points at each, and a content test fails if an app has no tile.

`make upload` needs Node 24. The two custom chart types in `lightdash/chart-types` are uploaded with `make upload-chart-types`. Do not change the `vite` pin or lock file of a chart type: the server build fails.

Two years are written into `build_content.py` and need moving on each January, once ONS has published December: `SHAPE_YEARS` (its last entry is the newest complete year) and `RECENT_FROM`.
