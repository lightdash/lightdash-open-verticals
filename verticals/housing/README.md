# UK housing

A [Lightdash](https://www.lightdash.com) showcase built on real, public UK housing data, kept entirely as code: loaders, a dbt project, and the charts, dashboards, custom chart types and AI agent that sit on top. It is one of the [Lightdash open verticals](../../README.md).

It covers every home sale in England and Wales since 1995 and the official house price index, tied to each neighbourhood and local authority, plus the wider market around them: private rents, house prices against earnings, council tax, new homes and house building, empty homes, planning decisions, possession claims and repossessions, Bank Rate and mortgage rates, and short-term lets on Airbnb in four cities. Council-level house prices, new homes, population and pay for Scotland and Northern Ireland let the four nations be compared. For each of the 35,672 neighbourhoods in England and Wales it adds what the place is like: Census 2021, deprivation, broadband, transport, flood risk, schools and their Ofsted grades, crime, population, household energy use and the energy ratings of its homes.

Its dashboards are Prices and sales, Market health, Across the UK, Should I sell my flat?, Where to invest, What makes a place expensive, Homes on Airbnb, and About the data.

## Data sources

This folder contains code, not data: the loaders download each source from its publisher. A few small samples of published files sit in `tests/fixtures` for the loader tests, with made-up street addresses. `sources.yml` lists every source with its licence and the attribution lines that the "About the data" dashboard shows.

- [Price Paid Data](https://www.gov.uk/government/statistical-data-sets/price-paid-data-downloads), HM Land Registry. Licence: Open Government Licence v3.0. Address data is subject to Royal Mail and Ordnance Survey conditions.
  Attribution: Contains HM Land Registry data © Crown copyright and database right 2021. This data is licensed under the Open Government Licence v3.0.
- [National Statistics Postcode Lookup](https://geoportal.statistics.gov.uk/), Office for National Statistics. Licence: Open Government Licence v3.0.
  Attribution: Contains OS data © Crown copyright and database right 2026; Contains Royal Mail data © Royal Mail copyright and database right 2026; Source: Office for National Statistics licensed under the Open Government Licence v.3.0
- [UK House Price Index](https://www.gov.uk/government/collections/uk-house-price-index-reports), HM Land Registry and Office for National Statistics. Licence: Open Government Licence v3.0.
  Attribution: Contains HM Land Registry data © Crown copyright and database right 2020. This data is licensed under the Open Government Licence v3.0.
- [Price Index of Private Rents](https://www.ons.gov.uk/economy/inflationandpriceindices/datasets/priceindexofprivaterentsukmonthlypricestatistics), Office for National Statistics. Licence: All content is available under the Open Government Licence v3.0, except where otherwise stated.
  Attribution: Crown copyright © 2026; Source: Office for National Statistics
- [Private rent price median and quartiles, England and Wales](https://www.ons.gov.uk/peoplepopulationandcommunity/housing/datasets/privaterentpricemedianandquartilesenglandandwales), Office for National Statistics. Licence: All content is available under the Open Government Licence v3.0, except where otherwise stated.
  Attribution: Crown copyright © 2026; Source: Office for National Statistics
- [Code History Database (local authority district code changes)](https://www.ons.gov.uk/methodology/geography/geographicalproducts/namescodesandlookups/codehistorydatabasechd), Office for National Statistics. Licence: Lookup products are supplied under the Open Government Licence (https://www.ons.gov.uk/methodology/geography/licences).
  Attribution: Source: Office for National Statistics licensed under the Open Government Licence v.3.0
- [House price to workplace-based earnings ratio](https://www.ons.gov.uk/peoplepopulationandcommunity/housing/datasets/ratioofhousepricetoworkplacebasedearningslowerquartileandmedian), Office for National Statistics. Licence: You may re-use this information (not including logos) free of charge in any format or medium, under the terms of the Open Government Licence.
  Attribution: These statistics were adapted from data from the Land Registry licensed under the Open Government Licence v.3.0.; Source: Office for National Statistics
- [Annual Survey of Hours and Earnings, Table 8 (earnings by local authority of residence)](https://www.ons.gov.uk/employmentandlabourmarket/peopleinwork/earningsandworkinghours/datasets/placeofresidencebylocalauthorityashetable8), Office for National Statistics. Licence: All content is available under the Open Government Licence v3.0, except where otherwise stated.
  Attribution: Source: Annual Survey of Hours and Earnings, Office for National Statistics.
- [Mortgage and landlord possession statistics (local authority)](https://www.gov.uk/government/collections/mortgage-and-landlord-possession-statistics), Ministry of Justice. Licence: All content is available under the Open Government Licence v3.0, except where otherwise stated.
  Attribution: Contains public sector information licensed under the Open Government Licence v3.0.
- [UK House Price Index repossession sales](https://www.gov.uk/government/collections/uk-house-price-index-reports), HM Land Registry and Office for National Statistics. Licence: Open Government Licence v3.0.
  Attribution: Contains HM Land Registry data © Crown copyright and database right 2020. This data is licensed under the Open Government Licence v3.0.
- [Council Tax stock of properties (by band, property type and build period)](https://www.gov.uk/government/collections/valuation-office-council-tax-statistics), Valuation Office Agency. Licence: All content is available under the Open Government Licence v3.0, except where otherwise stated.
  Attribution: Contains public sector information licensed under the Open Government Licence v3.0.
- [Council tax levels set by local authorities in England (Band D and average per dwelling)](https://www.gov.uk/government/statistical-data-sets/live-tables-on-council-tax), Ministry of Housing, Communities and Local Government. Licence: All content is available under the Open Government Licence v3.0, except where otherwise stated.
  Attribution: Contains public sector information licensed under the Open Government Licence v3.0.
- [Net additional dwellings by local authority district, England (live tables 122 and 123)](https://www.gov.uk/government/statistical-data-sets/live-tables-on-net-supply-of-housing), Ministry of Housing, Communities and Local Government. Licence: All content is available under the Open Government Licence v3.0, except where otherwise stated.
  Attribution: Contains public sector information licensed under the Open Government Licence v3.0.
- [Vacant dwellings by local authority district, England (live table 615)](https://www.gov.uk/government/statistical-data-sets/live-tables-on-dwelling-stock-including-vacants), Ministry of Housing, Communities and Local Government. Licence: All content is available under the Open Government Licence v3.0, except where otherwise stated.
  Attribution: Contains public sector information licensed under the Open Government Licence v3.0.
- [House building, permanent dwellings started and completed by tenure and district, England (live tables 253 and 253a)](https://www.gov.uk/government/statistical-data-sets/live-tables-on-house-building), Ministry of Housing, Communities and Local Government. Licence: All content is available under the Open Government Licence v3.0, except where otherwise stated.
  Attribution: Contains public sector information licensed under the Open Government Licence v3.0.
- [Planning application statistics for district planning authorities, England (open data tables PS1 and PS2)](https://www.gov.uk/government/statistical-data-sets/live-tables-on-planning-application-statistics), Ministry of Housing, Communities and Local Government. Licence: All content is available under the Open Government Licence v3.0, except where otherwise stated.
  Attribution: Contains public sector information licensed under the Open Government Licence v3.0.
- [Bank Rate and quoted mortgage interest rates (Bank of England statistical database)](https://www.bankofengland.co.uk/boeapps/database/), Bank of England. Licence: Reproduction of data in the Database is subject to the terms of the UK Open Government Licence, allowing and encouraging free and flexible data reuse.
  Attribution: Source: Bank of England. Contains public sector information licensed under the Open Government Licence v3.0.
- [Census 2021 topic summaries for neighbourhoods (LSOAs), England and Wales (tenure, household composition, age, occupation, bedrooms)](https://www.nomisweb.co.uk/sources/census_2021_bulk), Office for National Statistics. Licence: All content is available under the Open Government Licence v3.0, except where otherwise stated.
  Attribution: Contains public sector information licensed under the Open Government Licence v3.0.; Source: Office for National Statistics
- [English indices of deprivation, all ranks, scores, deciles and population denominators by neighbourhood (File 7)](https://www.gov.uk/government/collections/english-indices-of-deprivation), Ministry of Housing, Communities and Local Government. Licence: All content is available under the Open Government Licence v3.0, except where otherwise stated.
  Attribution: Contains public sector information licensed under the Open Government Licence v3.0.; Source: Ministry of Housing, Communities and Local Government
- [Welsh Index of Multiple Deprivation 2025, index and domain ranks by neighbourhood](https://www.gov.wales/welsh-index-multiple-deprivation-2025), Welsh Government. Licence: All content is available under the Open Government Licence v3.0, except where otherwise stated.
  Attribution: Contains public sector information licensed under the Open Government Licence v3.0.; Source: Welsh Government
- [State-funded school inspections and outcomes, management information, latest inspection per school (England)](https://www.gov.uk/government/statistical-data-sets/monthly-management-information-ofsteds-school-inspections-outcomes), Ofsted. Licence: Open Government Licence v3.0.
  Attribution: Contains public sector information licensed under the Open Government Licence v3.0.; Source: Ofsted
- [Get Information about Schools, all establishment data (identity, size and place columns)](https://get-information-schools.service.gov.uk/Downloads), Department for Education. Licence: All content is available under the Open Government Licence v3.0, except where otherwise stated.
  Attribution: Contains public sector information licensed under the Open Government Licence v3.0.; Source: Department for Education, Get Information about Schools
- [Ofcom Connected Nations, fixed broadband coverage by output area, all premises](https://www.ofcom.org.uk/phones-and-broadband/coverage-and-speeds/infrastructure-research), Ofcom. Licence: Open Government Licence; the material must be acknowledged as Ofcom copyright and the title of the publication specified.
  Attribution: © Ofcom copyright 2026; Source: Ofcom, Connected Nations. Licensed under the Open Government Licence.
- [Domestic electricity and gas consumption by neighbourhood (LSOA), stacked files, Great Britain](https://www.gov.uk/government/statistical-data-sets/stacked-electricity-consumption-statistics-data), Department for Energy Security and Net Zero. Licence: All content is available under the Open Government Licence v3.0, except where otherwise stated.
  Attribution: Contains public sector information licensed under the Open Government Licence v3.0.; Source: Department for Energy Security and Net Zero
- [Transport connectivity metric 2025, scores by neighbourhood (LSOA), England and Wales](https://www.gov.uk/government/publications/transport-connectivity-metric), Department for Transport. Licence: The GOV.UK default, Open Government Licence v3.0 ("All content is available under the Open Government Licence v3.0, except where otherwise stated"); the file's own metadata says "license: TBA".
  Attribution: Contains public sector information licensed under the Open Government Licence v3.0.; Source: Department for Transport, transport connectivity metric 2025 (published on GOV.UK; the file's own metadata says "license: TBA", so the GOV.UK default, the Open Government Licence v3.0, is used)
- [NaPTAN, National Public Transport Access Nodes (stop points, Great Britain)](https://beta-naptan.dft.gov.uk/Download/National), Department for Transport. Licence: Open Government Licence v3.0 ("The NaPTAN dataset is published under the Open Government Licence.").
  Attribution: Contains public sector information licensed under the Open Government Licence v3.0.; Source: Department for Transport, NaPTAN
- [Police recorded crime and anti-social behaviour, street level, England and Wales (the last 36 months)](https://data.police.uk/data/archive/), data.police.uk (Single Online Home National Digital Team, from data supplied by each police force). Licence: Open Government Licence v3.0.
  Attribution: Contains public sector information licensed under the Open Government Licence v3.0.; Source: data.police.uk
- [ONS UPRN Directory (address points to statistical areas, England and Wales)](https://geoportal.statistics.gov.uk/), Office for National Statistics. Licence: Open Government Licence v3.0 ("Our UPRN products (derived from AddressBase®) are subject to the Open Government Licence.", ONS geography licences page, UPRN products).
  Attribution: Contains OS data © Crown copyright and database right 2026; Contains Royal Mail data © Royal Mail copyright and Database right 2026; Contains GeoPlace data © Local Government Information House Limited copyright and database right 2026; Source: Office for National Statistics licensed under the Open Government Licence v.3.0
- [Risk of Flooding from Rivers and Sea, properties in areas at risk, England](https://www.data.gov.uk/dataset/6cad6ebf-3b15-4c3f-9e5d-7f2240a60058/risk-of-flooding-from-rivers-and-sea-properties-in-areas-at-risk2), Environment Agency. Licence: Open Government Licence v3.0 ("These RoFRS products are available for use under the Open Government Licence.").
  Attribution: © Environment Agency copyright and/or database right 2025. All rights reserved.; Some of the data in the database has been produced using data licensed from the Centre for Ecology and Hydrology, © NERC. © Crown Copyright and Database Rights 2025 OS AC0000807064.
- [Mid-year population estimates, by area of the UK (MYE4) and by neighbourhood (LSOA), England and Wales](https://www.ons.gov.uk/peoplepopulationandcommunity/populationandmigration/populationestimates/datasets/populationestimatesforukenglandandwalesscotlandandnorthernireland), Office for National Statistics. Licence: All content is available under the Open Government Licence v3.0, except where otherwise stated.
  Attribution: Contains public sector information licensed under the Open Government Licence v3.0.; Source: Office for National Statistics
- [Domestic energy performance certificates, England and Wales (every certificate lodged since 2008, address fields left out)](https://get-energy-performance-data.communities.gov.uk/), Ministry of Housing, Communities and Local Government. Licence: Open Government Licence v3.0 ("All data fields other than the address and postcode data (address, address 1, address 2, address 3, postcode) available via this website are licensed under the Open Government Licence v3.0, which includes Ordnance Survey UPRNs."). The address and postcode fields are not loaded.
  Attribution: Contains public sector information licensed under the Open Government Licence v3.0.; Source: Ministry of Housing, Communities and Local Government
- [Residential properties sales and price, by council area (Scotland)](https://data.gov.scot/dataset/house_prices___residential_properties_sales_and_price), Registers of Scotland. Licence: Open Government Licence v3.0.
  Attribution: Contains Registers of Scotland data © Crown copyright and database right. This data is licensed under the Open Government Licence v3.0.
- [New build housing starts and completions, by council area (Scotland)](https://data.gov.scot/dataset/new_build_housing_starts_and_completions), Scottish Government. Licence: Open Government Licence v3.0.
  Attribution: Contains public sector information licensed under the Open Government Licence v3.0.; Source: Scottish Government, Housing Statistics
- [Northern Ireland annual descriptive house price statistics, by council (LGD)](https://www.data.gov.uk/dataset/northern-ireland-annual-descriptive-house-price-statistics-lgd-level), Land & Property Services, Department of Finance (Northern Ireland). Licence: Open Government Licence v3.0.
  Attribution: Contains public sector information licensed under the Open Government Licence v3.0.; Source: Land & Property Services, Department of Finance (Northern Ireland)
- [Northern Ireland new dwelling starts and completions, by council (LGD)](https://www.data.gov.uk/dataset/northern-ireland-new-dwelling-completions), Department of Finance (Northern Ireland). Licence: Open Government Licence v3.0.
  Attribution: Contains public sector information licensed under the Open Government Licence v3.0.; Source: Department of Finance (Northern Ireland), Building Control
- [New dwellings started and completed, by council (Wales)](https://stats.gov.wales/en-GB/9b6ebb74-1e7f-43e3-9835-89cac8fec942), Welsh Government (StatsWales). Licence: Open Government Licence v3.0.
  Attribution: Contains public sector information licensed under the Open Government Licence v3.0.; Source: Welsh Government, StatsWales, new house building
- [Airbnb listings in London, Bristol, Greater Manchester and Edinburgh (the newest scrape of each)](https://insideairbnb.com/get-the-data/), Inside Airbnb. Licence: Creative Commons Attribution 4.0 International (CC BY 4.0). A scraped, independent source, not Airbnb's own data (https://insideairbnb.com/data-policies/).
  Attribution: Source: Inside Airbnb (insideairbnb.com), licensed under CC BY 4.0. Listing titles and host details removed.
- Council boundaries in the Could you afford it? data app (`lightdash/apps/could-you-afford-it/src/afford/councils.json`): [Local Authority Districts (May 2025) Boundaries UK BUC](https://geoportal.statistics.gov.uk/), Office for National Statistics, thinned once and bundled with the app. Licence: Open Government Licence v3.0.
  Attribution: Source: Office for National Statistics licensed under the Open Government Licence v.3.0; Contains OS data © Crown copyright and database right 2025; Contains LPS Intellectual Property © Crown copyright and database right 2025.

If you publish charts or screenshots made from this project, keep these attribution lines with them.

## Run it on your own Lightdash

You need:

- A Lightdash instance, Lightdash Cloud or [self-hosted](https://docs.lightdash.com/self-host/self-host-lightdash), and a personal access token for it
- A Google Cloud project with BigQuery, and the [Google Cloud CLI](https://cloud.google.com/sdk/docs/install)
- [`uv`](https://docs.astral.sh/uv/) and Node 24
- Room for the data: the sales file alone is about 5.5 GB to download, and a full load takes a while

### Environment variables for a local run

| Variable | Needed by | Value |
|---|---|---|
| `LIGHTDASH_URL` | `make deploy`, `make upload` and every other target that talks to Lightdash | The address of your Lightdash instance, such as `https://app.lightdash.cloud` |
| `LIGHTDASH_API_KEY` | The same targets | A Lightdash personal access token (Settings, then Personal access tokens). Uploading custom chart types and homepages needs Admin on the project |
| `LIGHTDASH_PROJECT` | The same targets | The UUID of your Lightdash project: printed by `lightdash deploy --create`, and in the project's URL |
| `GCP_PROJECT` | `make load`, `make build`, `make deploy` | Your Google Cloud project with BigQuery. Read by the loaders, `profiles/profiles.yml` and the dbt sources; without it they use the maintainers' project, which you cannot write to |
| Google credentials | `make load`, `make build`, `make deploy` | Run `make auth` to sign in with your own Google account (application default credentials, used by the default `dev` target). Or set `GOOGLE_APPLICATION_CREDENTIALS` to a service account key file and `DBT_TARGET=ci`, as the weekly refresh does. The account must be able to create tables and run jobs in BigQuery (for example the BigQuery Data Editor and BigQuery Job User roles) |
| `EPC_API_TOKEN` (optional) | `make load SOURCE=energy_certificates` only | Your token from the energy certificates service; the source is loaded by hand, not by the weekly refresh |

The weekly refresh sets these from each vertical's GitHub environment secrets. Locally, export them in your shell. A Lightdash target stops with `Set LIGHTDASH_URL ...`, `Set LIGHTDASH_API_KEY ...` or `Set LIGHTDASH_PROJECT ...` when one is missing; it never falls back to another instance.

Point the project at your own Google Cloud project, create the raw dataset the loaders write to, then install:

```bash
export GCP_PROJECT=<your-gcp-project>
bq mk --location=US "$GCP_PROJECT:lightdash_demo_housing_dev_raw"
make install   # Python deps, dbt packages and the Lightdash CLI
make auth      # sign in to Google Cloud
```

Load the data and build the models. `make load` writes to `lightdash_demo_housing_dev_raw` unless `DBT_TARGET=ci`. `make build` uses the `dev` target in `profiles/profiles.yml`, which signs in with your own Google account and writes to `lightdash_demo_housing_dev` and the datasets beside it.

```bash
make test                 # loader unit tests
make load                 # download every source that loads unattended
make load SOURCE=uk_hpi   # or one source at a time
make build                # dbt seed, run and test
```

Two sources are loaded by hand and skipped by `make load`: Ofcom broadband, whose site refuses some cloud machines, and energy performance certificates, which need a free account and an access token. [How it works](docs/how-it-works.md) explains both.

Create a Lightdash project from the dbt project, then upload the content. The deploy check and the home page pinning read your Lightdash URL and token from the environment:

```bash
export LIGHTDASH_URL=<your-lightdash-url>
export LIGHTDASH_API_KEY=<your personal access token>
cd dbt && lightdash deploy --create "UK housing" --profiles-dir ../profiles --select tag:lightdash && cd ..
export LIGHTDASH_PROJECT=<uuid of the project you just created>
lightdash upload --chart-types-only --allow-custom-dependencies --project "$LIGHTDASH_PROJECT" -p ./lightdash   # the custom chart types
make upload   # charts, dashboards, the data app and the AI agent, then pins the lead dashboards to the home page
lightdash upload --homepages housing --publish --project "$LIGHTDASH_PROJECT" -p ./lightdash   # the project homepage
```

The spaces in `lightdash/spaces` are open to everyone in the project and name no users, so they upload as they are. The AI agent in `lightdash/ai-agents` needs Lightdash's AI features; delete the folder if your instance does not have them. After that, `make deploy` and `make upload` redeploy your changes. Both stop with a message if `LIGHTDASH_PROJECT` is not set. Run `make` to list every command.

`DBT_TARGET=ci` switches to the `ci` target, which uses application default credentials (a service account key named by `GOOGLE_APPLICATION_CREDENTIALS`, or Workload Identity Federation) and the `lightdash_demo_housing` datasets, with raw data in `lightdash_demo_housing_raw`. That is what the monorepo's weekly `Refresh` workflow uses: at the `cron` in `showcase.json` it reloads any source with a new edition, rebuilds, redeploys, and checks every source is fresh. The `Admin` workflow then uploads the chart types and publishes the homepage.

## How it fits together

Each loader pulls one publisher's file into a holding table and swaps it in only if it is not much smaller than the table it replaces, so a truncated download never wipes good data. If one source fails, the others still load. dbt builds staging views, intermediate models that map old local authority codes to today's, one fact table per source, and roll-ups by local authority and neighbourhood. Charts and dashboards in `lightdash/` are kept as code.

One data app sits in `lightdash/apps`, placed on the Across the UK dashboard so `make upload` pushes it, and listed on the homepage under Play with the data:
- **Could you afford it?** Set a household income and deposit and pick a kind of home; a map of every UK council turns green where the average home is within 4.5 times the income plus the deposit, and warms to red as the price runs away from it. Click a council for the income or deposit it would take, the monthly repayment at the Bank of England's newest five-year fixed rate, and how many years of local pay the home costs. Prices come from the UK House Price Index, so every council in all four nations is covered; Northern Ireland has no figures by kind of home, and no council pay figures.

The council boundaries are bundled in the app, so it needs no external connection. Its sums are unit tested with `node --test` (part of `make test`), and its `thumbnail.png` is uploaded by the Admin workflow.

[How it works](docs/how-it-works.md) has the detail: what fails the weekly run and why, the sources left out, the by-hand loads, and notes on every table and model.

## Licence

The code in this folder is released under the [MIT licence](../../LICENSE). The data belongs to its publishers and is used under the licences listed above.
