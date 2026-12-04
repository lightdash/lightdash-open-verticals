# Startups demo

A Lightdash demo project built on public data about startups. The first topic is Y Combinator, batch by batch:

- every company YC has funded and launched publicly since 2005, with its batch, status today, industry, tags, location and team size
- every "Launch HN" post on Hacker News, matched to the YC company it launched, with its points and comments
- every private raise filed with the SEC on Form D since 2008, matched to the YC company that filed it

"Startups" on analytics.lightdash.cloud, project `7df85142-225f-45ad-8f2e-650714e4dcdf`: https://analytics.lightdash.cloud/projects/7df85142-225f-45ad-8f2e-650714e4dcdf/home. It connects to BigQuery as the service account `lightdash-demo-startups@lightdash-analytics.iam.gserviceaccount.com`.

Each loader pulls one source and replaces a raw table in BigQuery. dbt builds the models. Charts and dashboards are kept as code in `lightdash/`. A weekly GitHub Action reloads, rebuilds and redeploys. The layout follows `lightdash-demo-ai-infrastructure`.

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
| `SEC_USER_AGENT` | `make load` (the SEC Form D source) | A name and contact email; the SEC refuses requests without one. The loader also reads `~/.sec_user_agent` |

The weekly refresh sets these from each vertical's GitHub environment secrets. Locally, export them in your shell. A Lightdash target stops with `Set LIGHTDASH_URL ...`, `Set LIGHTDASH_API_KEY ...` or `Set LIGHTDASH_PROJECT ...` when one is missing; it never falls back to another instance.

## Commands

Run `make` to list everything. The common ones:

```bash
make test                 # unit tests for the loaders and the generated content
make load                 # reload every source (Form D takes about five minutes)
make build                # dbt seed, run and test
make deploy               # deploy the semantic layer (set DBT_TARGET=ci, or it points at the dev datasets)
make upload               # upload charts and dashboards
```

## Where the data goes

| Dataset | Contents |
|---|---|
| `lightdash-analytics.lightdash_demo_startups_raw` | `yc_companies`, `hn_launches`, `sec_form_d_issuers`, `sec_form_d_offerings`, plus `_load_log` |
| `lightdash-analytics.lightdash_demo_startups`, `_stg` | Models Lightdash reads and the staging views under them (the `ci` target) |
| `lightdash-analytics.lightdash_demo_startups_dev`, `_dev_stg` | The same from a local `make build` |

`sources.yml` lists each source with its publisher, licence and attribution.

## Sources

| Source | What it holds | Licence |
|---|---|---|
| `yc_companies` | Every company with a public page on [YC's directory](https://www.ycombinator.com/companies), from the community [yc-oss API](https://github.com/yc-oss/api), which copies the directory daily from the search index behind YC's site. One row per company | None stated. YC's directory, used for a non-commercial showcase with attribution; not endorsed by YC |
| `hn_launches` | Every Hacker News story whose title starts with "Launch HN", with points and comments, from the [HN Search API by Algolia](https://hn.algolia.com/api) | Public posts read through the public API |

| `sec_form_d` | Every Form D filing by an operating company from the SEC's quarterly [Form D data sets](https://www.sec.gov/dera/data/form-d), 2008 on: the issuer, and what each filing offered and sold. Investment funds are dropped | Public records, free to reuse |

The SEC refuses requests without a contact in the User-Agent. The loader reads it from `SEC_USER_AGENT` or `~/.sec_user_agent`.

## Things to know before reading a chart

**Only companies that launched publicly are in YC's directory.** Companies that never got a public page are missing, so older batches look smaller and more successful than they were.

**Status is what YC lists today**: Active, Acquired, Public or Inactive (shut down). Recent batches look healthy mostly because their companies have not had time to fail or sell.

**Batch start dates are approximate.** YC does not publish them; winter starts in January, spring in April, summer in June, fall in September. YC ran two batches a year until 2024 and four since, so compare years, not batches, across 2024.

**Upcoming batches are left out.** YC lists some companies before their batch starts; `is_upcoming` filters them.

**"Working on AI"** means an AI tag (AI, Generative AI, Machine Learning, AI Assistant and similar) or AI words in the one-line description.

**Launch HN matching.** A post matches a YC company when its title's name, reduced to letters and digits, matches the company's name, page name or a former name, and the batch code in the title matches the company's batch (spring is X or P on Hacker News). Posts without a code match only when exactly one company has that name and its batch began before the post. About 92% of coded posts match. People outside YC used "Launch HN" for their own posts from 2019 to 2021; those stay unmatched and charts of reception count YC launches only.

**Form D undercounts early rounds.** Many seed rounds are sold on SAFEs that are never filed, and companies outside the US file elsewhere, so recent batches show few raises. A raise is a company's first filing and its amendments, with amounts from the latest filing. It matches a YC company when the issuer's name, with Inc., Corp. or LLC removed, is a name only that company has used, the issuer is a corporation incorporated up to four years before the batch, and it filed no earlier than a year before the batch. Common names that two companies share are left unmatched.

**Launching is linked to, not the cause of, better outcomes.** The comparison of launchers and non-launchers shows correlation only.

## Models

| Model | Grain |
|---|---|
| `dim_batches` | YC batch. Joins companies and their Launch HN posts |
| `fct_yc_companies` | YC company. Joins its Launch HN posts |
| `fct_company_tags` | Company and tag. Joins the company |
| `fct_hn_launches` | Launch HN post, with the matched `company_id` (null when no single company matches). Joins the company |
| `fct_form_d_raises` | Form D raise (company and date of first sale), with the matched `company_id`. Joins the company |
| `data_sources` | Raw table, with licence and last load |

## Content

One space, Y Combinator, with four dashboards: Y Combinator, batch by batch; Launching on Hacker News; Raising money after YC; About the data. The chart and dashboard files in `lightdash/charts` and `lightdash/dashboards` are written by `lightdash/build_content.py` (`uv run python lightdash/build_content.py`), so change the script, not the files. The one exception is `charts/data-sources-and-loads.yml`, which is kept by hand.

One data app in `lightdash/apps`, placed on Y Combinator, batch by batch so `make upload` pushes it (the upload includes the app folders, and new apps land in the Y Combinator space), and listed on the homepage:
- **The YC yearbook**: turn to any class since 2005 and see every company in it as a card, sized by its team today and grouped by what became of it (listed, acquired, still running, shut down), under a chart of every class. Pick a company for its entry, or highlight the ones working on AI, launched on Hacker News, with a Form D raise or on YC's top companies list. The class, company and highlight are kept in the page address.

Its data shaping is unit tested with `node --test` (part of `make test`). Its `thumbnail.png` is uploaded by the Refresh and Admin workflows.

`make upload` needs Node 24 and the 3.240.5 CLI. The two custom chart types in `lightdash/chart-types` are uploaded with `make upload-chart-types`. Do not change the `vite` pin or lock file of a chart type: the server build fails.

## Refresh

`.github/workflows/refresh.yml` runs on Mondays at 10:00 UTC and on every push to main. It needs these repo secrets: `GCP_SERVICE_ACCOUNT_KEY` (the service account's JSON key), `LIGHTDASH_API_KEY`, `LIGHTDASH_URL`, `LIGHTDASH_PROJECT_UUID`, and `SEC_USER_AGENT`.

`docs/plan.md` has the plan and `docs/decisions.md` the calls made while building it.
