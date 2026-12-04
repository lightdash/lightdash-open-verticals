# Growing a vertical: data, semantic layer and content

How to add data and content to an existing vertical. Read `AGENTS.md` first for how to build, test and ship. This file covers what to add and how to check it once it is live.

## 1. Add an open dataset

**Choose the source by its licence.** Read the publisher's terms before writing any code.
- Prefer an openly licensed source, such as the Open Government Licence, CC BY 4.0, or US public domain.
- Use a restricted source, such as one needing an API key or commercial consent, only when no open source covers the same ground.
- Record the decision in the vertical's `sources.yml` `licence` field, with the terms URL.
- Check carefully before calling a source restricted. Several "needs a key" sources had a keyless open file alongside, and one "needs permission" database turned out to be under the Open Government Licence.

**Write the loader** as one module in `loaders/sources/<source>.py`, registered in `sources.yml` (`module`, `tables`, `cadence`, `attribution`). Follow the existing modules:
- **Docstring:** what the data is, the raw columns, what the edition is, the guards and the licence.
- **`edition()`:** returns a cheap marker of the newest release, such as the newest month or a hash of the file, so the refresh loads only when the source changes.
- **`load(client, workdir)`:** downloads, parses and checks the data, then writes it with `replace_table`.
- **Guards:** fail loudly with the helpers in `loaders/checks.py`. Check that expected columns exist, that keys are unique, that periods have no gaps, that numbers parse, and that the row count is above a minimum. A truncated or changed file should stop the refresh, not reach a dashboard.
- **Third-party hosts:** retry with backoff on timeouts and 5xx responses, and pause between requests when the publisher asks for it.
- **Tests:** add a parser test in `tests/` using a small fixture.

## 2. Join in the semantic layer, not in pre-joined marts

Keep one model per grain, and let Lightdash do the joins:
- Give every fact model a `primary_key`.
- Declare joins in the model's `meta.joins`, with a `relationship`.
- Hang shared attributes on hub dimensions that several facts join to, rather than copying columns into each fact. Examples: Housing's `dim_local_authority_year`, and country or county dimensions elsewhere.
- Do not build a wide mart that duplicates columns from several sources. When retiring one, move every column it offered onto a hub first, so nothing is lost.

## 3. Content as code

Everything a visitor sees is generated and committed under `lightdash/`.
- **Charts and dashboards:** come from `lightdash/build_content.py` where a vertical has one. Edit the script, regenerate, and commit both the script and its output. Never hand-edit generated YAML.
- **Verified dashboards:** set `verified: true` in the dashboard YAML. Keep the verified set in one place in the script. Mark all of a homepage's lead dashboards verified, or none, so the tick means something. The refresh's Developer service account can verify.
- **Metrics catalog:** each `dbt/lightdash.config.yml` defines spotlight categories, and metrics opt in with `meta.spotlight.categories`. Write metric labels and descriptions in plain words, since the catalog and the AI agent both read them.
- **AI agents:** live in `lightdash/ai-agents/<name>.yml`. The CLI requires `enableSelfImprovement`, though it is not documented. The project's default agent powers the homepage's ask box.
- **Pins:** `lightdash/pin_home.py` pins dashboards after upload. Pin dashboards only: a chart saved inside a dashboard accepts a pin but never shows on the home page.
- **Homepages:** see [homepage-pattern.md](homepage-pattern.md).
- **Data-app thumbnails:** commit `lightdash/apps/<app>/thumbnail.png`, a 1600x400 PNG (the homepage card's 4:1 shape). The Admin workflow uploads it, because Lightdash no longer captures app thumbnails itself. The demo's project picker also uses it: its card shows roughly the middle 40% of the width at 16:10, so put the subject in the middle and no essential text near the left or right edge. Every showcase on the demo needs at least one data app with a thumbnail; `verticals.py check` enforces this and the size.

## 4. Check it as a visitor

The logs and the two instances below are for Lightdash staff. Anyone else checks the same things on their own Lightdash project after `make deploy` and `make upload`.

A green workflow does not mean the page is right.
- **Read the logs:** after merging, read the Refresh and Admin logs for each instance. A failed demo step lets the analytics steps finish, then marks the run failed; read the failed step's log.
- **Open the real pages:** in a browser at 1440px wide, check the homepage and every dashboard you changed, on both the analytics instance and the demo. View them as a visitor would, and look for empty cards, truncated titles, missing units, colours that make a value judgement, and verified ticks.
- **Check the values:** compare every headline number against the warehouse before calling it done.

## 5. Writing

- **Plain language:** use ordinary words, not analyst shorthand, and no em dashes. Use sentence case for titles and labels.
- **Copy that explains itself:** every chart title, description and headline should make sense to someone who arrived from a search, with no other context. Name the unit, the place and the period.
- **Say what the data does not cover:** coverage limits, press-reported figures and revisions.
