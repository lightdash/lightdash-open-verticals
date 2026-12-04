# Consultancy

A Lightdash open-data showcase of the US consulting industry: how big it is, who pays for it, what it pays and charges, and how the listed consultancies are doing. Four public sources (Census, BLS, USAspending.gov and SEC filings) are joined on industry codes, quarters, federal years and firms.

"Consultancy" on analytics.lightdash.cloud, project `15d47cff-3f24-491a-b012-33223c62a359`.

Each loader pulls one source and replaces a raw table in BigQuery. dbt builds the models. Charts and dashboards are kept as code in `lightdash/`. A weekly GitHub Action reloads, rebuilds and redeploys. `showcase.json` records how it was provisioned.

## Setup

You need `uv`, Node 24, the Google Cloud CLI and a Google Cloud project with BigQuery, named in `GCP_PROJECT` (see below).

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
| `GCP_PROJECT` | `make load`, `make build`, `make deploy` | Your Google Cloud project with BigQuery. Read by the loaders, `profiles/profiles.yml` and the dbt sources; without it they use the maintainers' project, which you cannot write to |
| Google credentials | `make load`, `make build`, `make deploy` | Run `make auth` to sign in with your own Google account (application default credentials, used by the default `dev` target). Or set `GOOGLE_APPLICATION_CREDENTIALS` to a service account key file and `DBT_TARGET=ci`, as the weekly refresh does. The account must be able to create tables and run jobs in BigQuery (for example the BigQuery Data Editor and BigQuery Job User roles) |
| `BLS_API_KEY` (optional) | `make load` (the BLS source) | A free BLS v2 key, which lifts the daily limit of the keyless v1 API |

The weekly refresh sets these from each vertical's GitHub environment secrets. Locally, export them in your shell. A Lightdash target stops with `Set LIGHTDASH_URL ...`, `Set LIGHTDASH_API_KEY ...` or `Set LIGHTDASH_PROJECT ...` when one is missing; it never falls back to another instance.

## Commands

Run `make` to list everything. The common ones:

```bash
make test                 # unit tests for the loaders and the generated content
make load                 # load every source with a new edition
make build                # dbt seed, run and test
make content              # write charts and dashboards from lightdash/build_content.py
make deploy               # deploy the semantic layer (set DBT_TARGET=ci, or it points at the dev datasets)
make upload               # upload charts and dashboards
```

## Where the data goes

| Dataset | Contents |
|---|---|
| `lightdash-analytics.lightdash_demo_consultancy_raw` | One table per source, plus `_load_log` |
| `lightdash-analytics.lightdash_demo_consultancy`, `_stg` | Models Lightdash reads and the staging views under them (the `ci` target) |
| `lightdash-analytics.lightdash_demo_consultancy_dev`, `_dev_stg`, `_dev_raw` | The same from a local `make build` |

## Data app

Who buys from whom (`lightdash/apps/who-buys-from-whom`) follows each federal year's consulting money from the agencies that buy it, through the four industries, to the contractors that win it. It sits on a tile of the Consulting for the US government dashboard, so `make upload` pushes it with the dashboards, and the homepage links it under "Play with the data". Its pure logic is in `src/flow/logic.js`, with `node --test` tests run by `make test`. `thumbnail.png` is the picture on the homepage card; the Admin workflow uploads it.

## Sources

`sources.yml` lists each source with its publisher, licence and attribution.

| Source | What it holds | Licence |
|---|---|---|
| Census Bureau, Quarterly Services Survey (`census_qss`) | Quarterly revenue of the four consulting industries, and revenue from businesses, governments and households | US government work, public domain |
| Bureau of Labor Statistics, CES and PPI (`bls_industry`) | Monthly jobs and hourly pay for each industry, and producer price indexes for three of them | US government work, public domain |
| USAspending.gov (`usaspending_months`, `_recipients`, `_agencies`) | Federal contract obligations under the four industry codes, by month, the 100 largest contractors per year, and by agency | US government work, public domain |
| SEC EDGAR company facts (`sec_consultancies`) | Quarterly revenue and operating income of ten listed consultancies | US government work, public domain |

## Things to know before reading a chart

- The four industries are NAICS 5416 (management consulting), 5415 (IT consulting, "computer systems design"), 5413 (engineering) and 5412 (accounting). The industry codes are the join key between Census, BLS and USAspending.
- Census revenue is not seasonally adjusted, so compare a quarter with the same quarter a year before. Census withholds some figures for who pays (gaps in the government share chart).
- The BLS management consulting price index steps up 18% between December 2020 and January 2021, a break in the series, not a price rise. Charts of price growth start in 2022.
- Federal obligations are commitments, not payments, and are counted by the industry code the contracting officer chose. Shipbuilders and defence firms show up under engineering.
- Contractors are matched to firms with a hand-kept list of name patterns in `dbt/seeds/firm_recipients.csv`. Science Applications International Corporation counts as Leidos up to federal 2013 and as the spun-off SAIC after.
- SEC figures are as first filed. Where a 10-K tags all four quarters and they add to its full year, those are used as a set, so a restatement never mixes old and new figures within a year (Huron restated after selling its legal business in 2015). Fiscal quarters sit in the calendar quarter holding their midpoint.
- Leidos's 2012 quarters are its restated figures after the split from SAIC, and its 2016 jump is the purchase of Lockheed Martin's IT business.

The reasoning behind each choice is in `docs/decisions.md`; the original plan is in `docs/plan.md`.
