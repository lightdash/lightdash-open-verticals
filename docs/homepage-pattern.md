# Showcase homepage pattern

Each showcase's project homepage is a homepage as code in `lightdash/homepages/<name>.yml`, with `name:` at the top level and `publication: {isDefault: true, groups: [], roles: []}` so every visitor gets it. `verticals/housing/lightdash/homepages/housing.yml` is the reference.

## Block order

1. **Headline** (markdown): `# <the question the showcase answers>` and one short paragraph saying what data is here, who publishes it and that it refreshes weekly.
2. **Ask** (ask-ai-hero): `showGreeting: false`, `showRecommendedActions: false`, `density: compact`. It uses the project's default agent, so that agent must be the showcase's analyst.
3. **Next steps** (quick-actions): Ask AI (primary), Browse dashboards, About the data. No "Run a query": visitors on the demo can do little there.
4. **The numbers right now** (metrics): three or four KPIs a visitor should remember.
5. **Start with the story** (collection, manual, card): the three or four lead dashboards in story order, all verified or none.
6. **Answer a real question** (collection, manual, list) beside **Where the data comes from** (resources, links to the publishers). If the showcase has data apps, add a resources block with `kind: data-app` items for live thumbnails.
7. **See this on your own data** (cta): identical on every homepage. Title "See this on your own data", the same description, button "Talk to our team" linking to https://www.lightdash.com/start, `theme: custom`, `customColor: "#7262FF"` (Lightdash purple), `background: theme`, alone in the last row so it runs full width.

## The demo's project picker

The first time a visitor reaches a showcase on demo.lightdash.com, a picker offers one card per showcase. Each card is built from this repository's content, so a showcase on the demo needs:

- **A published homepage whose first heading pitches the showcase.** The card's text is the first `# ` heading in the homepage's first markdown block (the headline above). Make it read well on its own as a one-line pitch. Without a published homepage or that heading, the card shows the project name only.
- **At least one data app with a thumbnail.** The card's picture is the thumbnail of the project's most-viewed data app (custom chart types do not count). Thumbnails are 1600x400 and the card shows roughly the middle 40% of the width at 16:10, so keep the subject in the middle and no essential text near the left or right edge. Without one, the card is a plain coloured tile.

`python3 scripts/verticals.py check` fails on a showcase on the demo that has no default homepage, a homepage that does not open with a `# ` heading, no data-app thumbnail, or a thumbnail that is not 1600x400. Adding the showcase to the picker list is a separate step for Lightdash staff (see AGENTS.md).

## Rules

- **Nothing per viewer.** No greeting, recent, favorites or most-viewed blocks: every demo visitor is the same user.
- **Copy:** plain, specific, sentence case, no em dashes.
- **Rows:** at most two blocks per row. Keep the headline and the ask on separate rows, because side by side the headline gets squeezed.

## Gotchas

- **KPI labels:** the `label` on a KPI item is ignored; the card shows the metric's own label, so set the label in the semantic layer.
- **KPI time dimension:** each KPI metric's table needs a `default_time_dimension` with a monthly default, and `DAY` in that dimension's `time_intervals`, or the card fails ("unknown dimension ..._day"). The card shows the latest month with data in the last 13 months against the month before, so the metric needs recent data. A table with future rows and empty values gives an empty card.
- **KPI colours:** use the default colours (up green, down red) unless good and bad is obvious to every visitor. Set `flipColors: true` on the item where a rise is plainly bad (a price cap, a wholesale price, CO2 per kWh); Housing leaves house price and rent unflipped. The Admin workflow's CLI keeps `flipColors`; CLI versions before 3.507.1 strip it.
- **KPI units:** put the unit in the metric's format (for example a `g/kWh` suffix) or its label, so the card makes sense on its own.
- **Whole months:** the card picks the newest month with data, so a daily metric compares a few days of the current month with all of the last one and swings wildly. Give such metrics a time dimension that is empty for days in the incomplete month, so the newest month with data is the last complete one. Avoid a percentage change of a percentage (a share); show a level instead, such as average GWh a day.
- **No monthly data:** if the data is yearly, skip the metrics block and put one striking fact in bold in the headline paragraph instead. Remember to update it when the next year's figures are published.
- **Dashboard thumbnails:** collections can't show them. Card layout also truncates long titles and shows view counts, so the list layout usually reads better.
- **No static images:** don't put pictures in homepage markdown or picture cards (`imageUrl`). A static PNG reads as foreign next to the product's own charts and goes stale when the data refreshes. Show visuals with native blocks: `metrics` for headline numbers with sparklines, a `collection` of dashboards (it keeps verified ticks and view counts) and `resources` items of `kind: data-app`, whose thumbnails are native.
- **Data-app thumbnails:** Lightdash no longer captures them. Commit `lightdash/apps/<app>/thumbnail.png` (PNG, under 10 MB, cropped to the homepage card's 4:1 shape, showing the app mid-use); the Admin workflow uploads it to each app on both instances.
- **CTA theme:** the `brand` theme makes the button text unreadable; use `custom` with `#7262FF`.
- **Personality:** every homepage keeps an Ask AI entry, a "Where the data comes from" list and the "Talk to our team" CTA, and varies the rest: the opening (a fact, numbers or an app first), block order, layouts, a showcase-specific quick action (Housing's "Find your area" opens the dashboard with the council filter). The CTA bar never varies: same text, colour and full-width last row on every showcase.
- **Spacing:** the ask block keeps product spacing above and below it (32px and 56px in compact), and the headline markdown is always a bordered card. Neither can be configured.
- **Admin upload:** homepages need project Admin. The Refresh uploads with `--skip-homepages`; the Admin workflow uploads and publishes them with the Admin service accounts on analytics and the demo, after every Refresh. To test locally: `lightdash upload --homepages <name> --publish --project <uuid> -p ./lightdash`.
