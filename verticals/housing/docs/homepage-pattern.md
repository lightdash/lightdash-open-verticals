# Showcase homepage pattern

Each showcase's project homepage is a homepage as code in `lightdash/homepages/<name>.yml`, with `name:` at the top level and `publication: {isDefault: true, groups: [], roles: []}` so every visitor gets it. `lightdash/homepages/housing.yml` is the reference.

## Block order

1. **Headline** (markdown): `# <the question the showcase answers>` and one short paragraph saying what data is here, who publishes it and that it refreshes weekly.
2. **Ask** (ask-ai-hero): `showGreeting: false`, `showRecommendedActions: false`, `density: compact`. It uses the project's default agent, so that agent must be the showcase's analyst.
3. **Next steps** (quick-actions): Ask AI (primary), Browse dashboards, About the data. No "Run a query": visitors on the demo can do little there.
4. **The numbers right now** (metrics): three or four KPIs a visitor should remember.
5. **Start with the story** (collection, manual, card): the three or four lead dashboards in story order, all verified or none.
6. **Answer a real question** (collection, manual, list) beside **Where the data comes from** (resources, links to the publishers). If the showcase has data apps, add a resources block with `kind: data-app` items for live thumbnails.
7. **See this on your own data** (cta): button "Talk to our team" linking to https://www.lightdash.com/start, `theme: dark`, `background: theme`.

## Rules

- **Nothing per viewer.** No greeting, recent, favorites or most-viewed blocks: every demo visitor is the same user.
- **Copy:** plain, specific, sentence case, no em dashes.
- **Rows:** at most two blocks per row. Keep the headline and the ask on separate rows, because side by side the headline gets squeezed.

## Gotchas

- **KPI labels:** the `label` on a KPI item is ignored; the card shows the metric's own label, so set the label in the semantic layer.
- **KPI time dimension:** each KPI metric's table needs a `default_time_dimension` with a monthly default, and `DAY` in that dimension's `time_intervals`, or the card fails ("unknown dimension ..._day"). The card shows the latest month with data in the last 13 months against the month before, so the metric needs recent data. A table with future rows and empty values gives an empty card.
- **KPI colours:** use the default colours (up green, down red) unless good and bad is obvious to every visitor. Housing leaves all four unflipped. CLI 3.240.5 strips `flipColors`; use 3.507.1 or later if a showcase needs it.
- **Dashboard thumbnails:** collections can't show them; only data apps get live thumbnails.
- **CTA theme:** the `brand` theme makes the button text unreadable; use `dark`.
- **Spacing:** the ask block keeps product spacing above and below it (32px and 56px in compact), and the headline markdown is always a bordered card. Neither can be configured.
- **Admin upload:** homepages need project Admin. The weekly refresh uploads with `--skip-homepages`; the "Chart types and homepages" workflow uploads and publishes them with the Admin service accounts on analytics and the demo, after every Refresh. To test locally: `lightdash upload --homepages <name> --publish --project <uuid> -p ./lightdash`.
