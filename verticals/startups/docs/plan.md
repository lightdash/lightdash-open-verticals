# Startups showcase: plan

**Story.** Y Combinator has funded about 6,400 companies that launched publicly since 2005. Batch by batch, what did it fund, what happened to those companies, how fast did AI take over, and did launching on Hacker News go with doing well?

## Sources

| id | URL | Licence | Cadence | Newest | Grain | Join keys |
|---|---|---|---|---|---|---|
| `yc_companies` | https://raw.githubusercontent.com/yc-oss/api/main/companies/all.json | None stated (YC's directory, copied by yc-oss) | daily | today | company | company name, former names, slug; batch |
| `hn_launches` | https://hn.algolia.com/api/v1/search_by_date (query "Launch HN") | Public posts via public API | daily | today | Hacker News post | name and batch code in the title |
| `sec_form_d` | https://www.sec.gov/dera/data/form-d | Public records | quarterly | latest quarter | Form D filing and issuer | issuer name; filing date after batch start |

## Joins

```
dim_batches 1──* fct_yc_companies 1──* fct_hn_launches
                       1──* fct_company_tags
                       1──* (later) fct_form_d_raises
```

Joins are declared in the marts' `meta.joins`. `fct_yc_companies.hn_launches` / `has_launched_on_hn` are also computed in dbt so company-level shares need no fan-out.

## Dashboards

1. **Y Combinator, batch by batch**: how many per batch, what happened to them, the rise of AI, industries and tags, where they are, how big.
2. **Launching on Hacker News**: how many launch, how they are received, when in the batch, outcomes of launchers against non-launchers.
3. **About the data**.

## Next

- Done: SEC Form D is loaded (every quarter from 2008, 75 in all) and matched to YC companies in `fct_form_d_raises`; it drives the Raising money after YC dashboard.
- Other accelerators (Techstars, 500 Global, Entrepreneur First) if open cohort data appears.
