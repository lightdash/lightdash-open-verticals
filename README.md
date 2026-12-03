# Lightdash open verticals

Industry showcases built on public data with [Lightdash](https://www.lightdash.com). Each vertical joins open datasets for one industry into a dbt semantic layer, with Lightdash dashboards, data apps and a weekly refresh. They are built for the public interest: anyone can read the code, run a vertical against their own BigQuery project, or reuse the models.

## Verticals

| Vertical | Folder | Refresh (UTC) |
|---|---|---|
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

Healthcare and esports keep their own workflows (`.github/workflows/healthcare-*.yml`, `esports-*.yml`).

After editing a `cron` or `api_keys` in a `showcase.json`, run `python3 scripts/verticals.py render-schedules && python3 scripts/verticals.py render-secrets`.
