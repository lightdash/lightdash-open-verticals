# Lightdash open verticals

Industry showcases built on public data with [Lightdash](https://www.lightdash.com). Each vertical joins open datasets for one industry into a dbt semantic layer, with Lightdash dashboards, data apps and a weekly refresh. They are built for the public interest: anyone can read the code, run a vertical against their own BigQuery project, or reuse the models.

## Verticals

| Vertical | Folder | Refresh (UTC) |
|---|---|---|
| AI Infrastructure | [`verticals/ai-infrastructure`](verticals/ai-infrastructure) | Mondays 13:00 |
| Consultancy | [`verticals/consultancy`](verticals/consultancy) | Mondays 17:45 |
| Energy | [`verticals/energy`](verticals/energy) | Mondays 14:15 |
| Esports | [`verticals/esports`](verticals/esports) | Mondays 10:45 |
| Home Truths (housing) | [`verticals/housing`](verticals/housing) | Mondays 10:45 |
| UK Retail | [`verticals/retail`](verticals/retail) | Mondays 15:15 |
| Startups | [`verticals/startups`](verticals/startups) | Mondays 14:30 |
| US Hospitals (healthcare) | [`verticals/healthcare`](verticals/healthcare) | Mondays 07:00 |
<!-- one row per vertical, added as each one moves here -->

## Run one locally

```sh
cd verticals/<name>
make install
make build
```

Each vertical's README lists its sources, their licences and the credentials a load needs.

## How it runs

- `Refresh` reloads, rebuilds and redeploys each vertical at its own time, from the `cron` in its `showcase.json`. A push that changes `verticals/<name>/` refreshes only that vertical. One vertical failing never stops another.
- `Admin` uploads custom chart types, data app thumbnails and homepages after each refresh.
- `Validate` runs on every pull request with no secrets: unit tests, dbt parse and Lightdash lint for the verticals a change touches, plus a secret scan.

Healthcare and esports keep their own workflows (`.github/workflows/healthcare-*.yml` and `.github/workflows/esports-*.yml`).

Working on this with a coding agent? Point it at [`AGENTS.md`](AGENTS.md).

After editing a `cron` or `api_keys` in a `showcase.json`, run `python3 scripts/verticals.py render-schedules && python3 scripts/verticals.py render-secrets`.
