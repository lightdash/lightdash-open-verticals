# Decisions made without Josh (2026-12-02 night)

Worth a second look are marked **(check)**.

1. **Slug and title: `startups` / "Startups"**, broad so other accelerators fit later. Space "Y Combinator".
2. **YC data from yc-oss, which has no licence (check).** Josh accepted it in chat ("Yep go for it") for this non-commercial showcase. Attribution says it is YC's directory copied by yc-oss and not endorsed by YC.
3. **Hacker News via the Algolia search API**, not BigQuery's `hacker_news` public dataset: current, small, no scan cost. Only titles starting "Launch HN" are kept.
4. **Launch HN matching rule**: normalised name (letters and digits, trailing ai/hq/inc/labs/app/io dropped) against name, slug and former names, plus same batch when the title has a code. Spring is coded X (2025) and P (2026) on HN; both map to Spring. Uncoded posts match only when exactly one company has the name and its batch began before the post. 92% of coded posts match. Reception charts use matched posts only, because people outside YC used "Launch HN" in 2019 to 2021.
5. **"Working on AI"** = AI-type tag or AI words in the one-liner. Two signals agree within a few points by year.
6. **Batch start dates are approximate** (Jan, Apr, Jun, Sep). Used only for ordering and "days after batch start".
7. **Upcoming batches** (Winter 2027, Summer 2027: 28 companies listed early) are excluded from batch and year charts by `is_upcoming`.
8. **SEC Form D matching (check).** Loaded once Josh set the SEC contact (2026-12-03). A raise is a CIK and its date of first sale, folding amendments in. It matches a YC company when the issuer name (legal ending stripped, then the shared normaliser) is a name only one YC company has used, at least four characters, the issuer is a corporation incorporated between four years before the batch and the batch year, and it filed no earlier than a year before the batch. The corporation and incorporation rules removed false matches such as Noble Corp (the driller) and True North, LLC. 671 YC companies match; spot checks of 30 found no wrong ones. Raises by companies whose Form D name differs from every name YC lists are missed.
9. **Built by hand in the ai-infrastructure layout (check).** The new-vertical skill refers to `showcase.py`, `showcase.json` and `content_kit.py`, which do not exist yet. Retrofit when they do.
10. **Lightdash CLI login renewed through Josh's signed-in Crest session** (OAuth "Authorize" for Lightdash CLI) so the project could be created overnight.
11. **Weekly refresh Mondays 10:00 UTC**, an hour after AI Infrastructure.
