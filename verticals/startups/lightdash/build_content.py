"""Writes the charts, dashboards and spaces in this folder. Change this script, not the YAML files.

Run it with `uv run python lightdash/build_content.py`. The one chart it does not write is
`charts/data-sources-and-loads.yml`, the table on the About the data dashboard, which is kept by hand.
"""
import pathlib
import uuid

import yaml

OUT = pathlib.Path(__file__).resolve().parent
SPACE = "y-combinator"
D_BATCHES, D_LAUNCHES, D_RAISES, D_ABOUT = "y-combinator-batch-by-batch", "launching-on-hacker-news", "raising-money-after-yc", "about-the-data"
# The one place that says which dashboards carry the verified badge: the three story dashboards, not About the data.
VERIFIED = {D_BATCHES, D_LAUNCHES, D_RAISES}

ORANGE, TEAL, GOLD, INK, GREY, RED, BLUE, PURPLE, GREEN = "#f26522", "#1a9e8f", "#d4a017", "#2c3e50", "#9aa5b1", "#c0392b", "#3b6fb6", "#7b4fa8", "#2b8a3e"
STATUS_COLOURS = f"Active=active={TEAL}; Acquired=acquired={BLUE}; Public=public={PURPLE}; Inactive=inactive={GREY}"
INDUSTRY_COLOURS = (f"B2B=b2b={ORANGE}; Consumer=consumer={BLUE}; Healthcare=healthcare={TEAL}; Fintech=fintech={GOLD}; "
                    f"Industrials=industrials={PURPLE}; Real Estate and Construction=real estate={GREY}; Education=education={GREEN}; Government=government={RED}")
LAUNCH_COLOURS = f"Launched on Hacker News=launched={ORANGE}; No Launch HN post=no launch={GREY}"
MATCH_COLOURS = f"YC company=yc company={ORANGE}; Not matched to a YC company=not matched={GREY}"
ISSUER_COLOURS = f"YC company=yc company={ORANGE}; Other company=other={GREY}"
FORM_D_COLOURS = f"Filed a Form D=filed={ORANGE}; No Form D raise=no form d={GREY}"

C, L, T, F = "fct_yc_companies_", "fct_hn_launches_", "fct_company_tags_", "fct_form_d_raises_"
STARTED = (C + "is_upcoming", "equals", [False])
MATCHED = (L + "is_matched", "equals", [True])
IS_YC = (F + "is_yc", "equals", [True])
TECH = (F + "industry_group", "equals", ["Other Technology", "Computers"])
YC = (" From Y Combinator's public company directory, as copied daily by the yc-oss API. It lists only companies with a public page on YC's site, so"
      " companies that never launched publicly are missing and older batches look smaller and more successful than they were.")
STATUS_NOTE = " Status is what YC lists today: Active, Acquired, Public, or Inactive (shut down)."
AI_NOTE = " A company counts as working on AI if it has an AI tag (AI, Generative AI, Machine Learning and similar) or AI words in its one-line description."
HN = (" From Hacker News, through the HN Algolia search API. Posts are matched to a YC company on the name and batch in the title;"
      " posts by people outside YC who borrowed the Launch HN name are left unmatched.")
FD = (" From the SEC's quarterly Form D data sets. A US company selling shares or notes privately files Form D within 15 days of the first sale;"
      " many early rounds on SAFEs are never filed, so this undercounts. A raise is matched to a YC company when the issuer's name is one only that"
      " company has used, it is a corporation, and its timing fits the batch. Amounts are what had been sold on the latest filing.")


def fid(seed): return str(uuid.uuid5(uuid.NAMESPACE_URL, "startups/" + seed))


def flt(slug, rules):
    """Rules are (field, operator, values), with a fourth item "metric" for a rule on a metric."""
    if not rules: return {}
    out = {}
    for i, rule in enumerate(rules):
        field, op, values = rule[0], rule[1], rule[2]
        kind = "metrics" if len(rule) > 3 and rule[3] == "metric" else "dimensions"
        out.setdefault(kind, {"and": [], "id": fid(f"{slug}/{kind}")})["and"].append(
            {"id": fid(f"{slug}/{i}"), "operator": op, "target": {"fieldId": field}, "values": values})
    return out


def chart(slug, name, desc, dims, metrics, config, rules=(), sorts=(), limit=500, dash=D_BATCHES, table="fct_yc_companies"):
    doc = {
        "chartConfig": config, "contentType": "chart", "dashboardSlug": dash, "description": desc,
        "metricQuery": {"additionalMetrics": [], "customDimensions": [], "dimensions": dims, "exploreName": table,
                        "filters": flt(slug, rules), "limit": limit, "metricOverrides": {}, "metrics": metrics,
                        "sorts": [{"descending": d, "fieldId": f} for f, d in sorts], "tableCalculations": [],
                        "timezone": "project_timezone"},
        "name": name, "slug": slug, "spaceSlug": SPACE, "tableConfig": {"columnOrder": dims + metrics},
        "tableName": table, "verification": None, "version": 1}
    (OUT / "charts" / f"{slug}.yml").write_text(yaml.safe_dump(doc, sort_keys=True, allow_unicode=True, width=100))


def cart(x, m, split=None, **opts):
    fields = {"x": x}
    for i, f in enumerate(m if isinstance(m, list) else [m], start=1): fields[f"m{i}"] = f
    if split: fields["splitBy"] = split
    return {"type": "data_app_viz", "config": {"dataAppVizSlug": "customizable-cartesian-chart",
                                                 "fieldMapping": fields, "optionValues": opts}}


def headline(value, time, label, cmp_label, fmt="percentage", color=INK, **extra):
    opts = {"colorSparklineByTrend": False, "comparisonFormat": fmt, "comparisonLabel": cmp_label, "comparisonSource": "previousPeriod",
            "comparisonDecimals": 1, "label": label, "labelTransform": "none", "showCardBorder": False, "showCardShadow": False,
            "sparklineColor": color, "valueAggregation": "latest"}
    opts.update(extra)
    return {"type": "data_app_viz", "config": {"dataAppVizSlug": "big-number-with-sparkline-trend",
                                                 "fieldMapping": {"value": value, "time": time}, "optionValues": opts}}


def table_config(names):
    return {"type": "table", "config": {"columns": {f: {"name": n, "visible": True} for f, n in names.items()}, "hideRowNumbers": True,
                                        "showColumnCalculation": False, "showResultsTotal": False, "showTableNames": False}}


def space(slug, name):
    (OUT / "spaces" / f"{slug}.space.yml").write_text(yaml.safe_dump({
        "access": {"groups": [], "inheritParentPermissions": True, "projectMemberAccessRole": None, "users": []},
        "contentType": "space", "slug": slug, "spaceName": name, "version": 1}))


class Dash:
    def __init__(self): self.tiles, self.y = [], 0
    def md(self, title, content, h): self.tiles.append({"h": h, "properties": {"content": content, "hideFrame": False, "title": title}, "tabSlug": None, "type": "markdown", "w": 36, "x": 0, "y": self.y}); self.y += h
    def heading(self, text): self.tiles.append({"h": 1, "properties": {"showDivider": False, "text": text}, "tabSlug": None, "type": "heading", "w": 36, "x": 0, "y": self.y}); self.y += 1
    def row(self, h, *charts):
        x = 0
        for slug, title, w in charts:
            name = yaml.safe_load((OUT / "charts" / f"{slug}.yml").read_text())["name"]
            self.tiles.append({"h": h, "properties": {"chartName": name, "chartSlug": slug, "hideTitle": False, "title": title}, "tabSlug": None, "tileSlug": slug, "type": "saved_chart", "w": w, "x": x, "y": self.y}); x += w
        self.y += h
    def app(self, slug, title, h):  # a data app in lightdash/apps/<slug>; upload pushes the apps its dashboards use
        self.tiles.append({"h": h, "properties": {"appSlug": slug, "hideTitle": True, "title": title}, "tabSlug": None, "type": "data_app", "w": 36, "x": 0, "y": self.y}); self.y += h
    def save(self, slug, name, desc):
        doc = {"config": {"isAddFilterDisabled": False, "isDateZoomDisabled": True}, "contentType": "dashboard", "description": desc,
               "filters": {"dimensions": [], "metrics": [], "tableCalculations": []}, "name": name, "slug": slug, "spaceSlug": SPACE,
               "tabs": [], "tiles": self.tiles, "verification": None, "version": 1}
        # Always written, so upload also takes the badge off a dashboard that drops out of the story.
        doc["verified"] = slug in VERIFIED
        (OUT / "dashboards" / f"{slug}.yml").write_text(yaml.safe_dump(doc, sort_keys=True, allow_unicode=True, width=100))


for folder in ("charts", "dashboards", "spaces"): (OUT / folder).mkdir(exist_ok=True)
for old in (OUT / "charts").glob("*.yml"):
    if old.stem != "data-sources-and-loads": old.unlink()
space(SPACE, "Y Combinator")

BATCH_DAY, YEAR = C + "batch_start_day", C + "batch_year"

# ---------- Y Combinator, batch by batch ----------
chart("latest-batch-headline", "Companies in YC's latest batch",
      "How many companies are listed in the newest batch that has started, against the batch before. YC moved from two batches a year to four in 2024, so batches are smaller than before but the yearly total is larger. The line shows every batch since 2005." + YC,
      [BATCH_DAY], [C + "total_companies"],
      headline(C + "total_companies", BATCH_DAY, "Companies in the latest batch", "on the batch before", color=ORANGE),
      rules=[STARTED], sorts=[(BATCH_DAY, True)])
chart("ai-share-latest-batch-headline", "Share of YC's latest batch working on AI",
      "The share of companies in the newest batch that has started that work on AI, against the batch before. Before 2022 it was under a third; since 2024 it has been between two thirds and nine in ten." + AI_NOTE + YC,
      [BATCH_DAY], [C + "share_ai"],
      headline(C + "share_ai", BATCH_DAY, "Working on AI, latest batch", "on the batch before", color=PURPLE),
      rules=[STARTED], sorts=[(BATCH_DAY, True)])
chart("companies-each-year-headline", "Companies YC funded each year",
      "How many companies are listed across all of a year's batches, for the latest year, against the year before. 2026 is the largest year on record, with about 850 companies across four batches." + YC,
      [YEAR], [C + "total_companies"],
      headline(C + "total_companies", YEAR, "Companies funded in {fct_yc_companies_batch_year}", "on the year before", color=TEAL),
      rules=[STARTED], sorts=[(YEAR, True)])
chart("acquired-headline", "YC companies acquired, all batches",
      "How many YC companies YC lists as acquired, across every batch since 2005. The line shows how many from each batch year, highest for the 2020 and 2021 batches, the largest before AI took over. Another 22 are public companies." + STATUS_NOTE + YC,
      [YEAR], [C + "acquired_companies"],
      headline(C + "acquired_companies", YEAR, "Companies acquired, all batches", "", valueAggregation="sum", showComparison=False, color=BLUE),
      rules=[STARTED], sorts=[(YEAR, True)])

chart("companies-per-batch-by-status", "Companies in each YC batch, by what happened to them",
      "Every YC batch since 2005, with each company coloured by its status today. Batches grew from 8 companies in 2005 to about 400 in 2021 and 2022. From 2024 there are four smaller batches a year. Older batches are mostly acquired or shut down; recent ones are nearly all still active." + STATUS_NOTE + YC,
      [BATCH_DAY, C + "status"], [C + "total_companies"],
      cart(BATCH_DAY, C + "total_companies", C + "status", seriesType="bar", stack="normal", showLegend=True, legendPosition="top",
           xAxisType="time", xTimeFormat="{yyyy}", xName="Batch", yName="Companies", splitColorGroups=STATUS_COLOURS),
      rules=[STARTED], sorts=[(BATCH_DAY, False)], limit=1000)
chart("outcomes-by-batch-year", "What happened to each year's YC companies",
      "For each batch year, the share of companies YC lists today as active, acquired, public or shut down. About a third of the companies from 2010 to 2015 were acquired and a third shut down. Recent years look healthier mostly because their companies have not had time to fail or sell." + STATUS_NOTE + YC,
      [YEAR, C + "status"], [C + "total_companies"],
      cart(YEAR, C + "total_companies", C + "status", seriesType="bar", stack="percent", showLegend=True, legendPosition="top",
           xAxisType="category", xName="Batch year", yName="Share of companies", splitColorGroups=STATUS_COLOURS),
      rules=[STARTED], sorts=[(YEAR, False)], limit=1000)
chart("ai-share-by-batch-year", "Share of YC companies working on AI, by batch year",
      "The share of each year's YC companies that work on AI. Under 5% until 2013, about a fifth from 2017 to 2021, then a jump to two thirds in 2023, the year after ChatGPT came out, and about four in five since 2024." + AI_NOTE + YC,
      [YEAR], [C + "share_ai"],
      cart(YEAR, C + "share_ai", seriesType="line", lineWidth=3, showSymbols=True, showLegend=False, m1Color=PURPLE, m1Name="Working on AI",
           xAxisType="category", xName="Batch year", yName="Share of companies"),
      rules=[STARTED, (YEAR, "greaterThanOrEqual", [2008])], sorts=[(YEAR, False)], limit=100)
chart("industries-by-batch-year", "YC companies by industry, by batch year",
      "The mix of YC's top-level industries in each batch year. Business software (B2B) went from about two in five of each year's companies in 2015 to 2018 to about three in five since 2023, while consumer companies shrank from about a quarter to under a tenth." + YC,
      [YEAR, C + "industry"], [C + "total_companies"],
      cart(YEAR, C + "total_companies", C + "industry", seriesType="bar", stack="percent", splitSort="total", showLegend=True, legendPosition="top",
           xAxisType="category", xName="Batch year", yName="Share of companies", splitColorGroups=INDUSTRY_COLOURS),
      rules=[STARTED, (C + "industry", "notNull", []), (YEAR, "greaterThanOrEqual", [2008])], sorts=[(YEAR, False)], limit=1000)
chart("top-tags-since-2025", "What YC companies since 2025 say they do",
      "The tags most often listed by companies in batches from 2025 on. AI is on about half of them, followed by business software, developer tools, robotics and infrastructure. A company lists several tags, so the bars add up to more than the number of companies." + YC,
      [T + "tag"], [T + "companies_with_tag"],
      cart(T + "tag", T + "companies_with_tag", seriesType="bar", orientation="horizontal", showDataLabels=True, showLegend=False, m1Color=ORANGE,
           m1Name="Companies", xName="", yName="Companies"),
      rules=[(YEAR, "greaterThanOrEqual", [2025]), STARTED], sorts=[(T + "companies_with_tag", True)], limit=15, table="fct_company_tags")
chart("where-yc-companies-are", "Where YC companies are based",
      "YC companies by the country of the first location on their directory page, across all batches. About three quarters are in the United States, followed by the United Kingdom, India and Canada. A company's location is where it is today, not where it started." + YC,
      [C + "country"], [C + "total_companies"],
      cart(C + "country", C + "total_companies", seriesType="bar", orientation="horizontal", showDataLabels=True, showLegend=False, m1Color=TEAL,
           m1Name="Companies", xName="", yName="Companies"),
      rules=[(C + "country", "notNull", []), (C + "country", "notEquals", ["Remote"])], sorts=[(C + "total_companies", True)], limit=12)
chart("team-size-by-status", "How big YC companies are today, by status",
      "YC companies grouped by the team size YC lists today, coloured by status. Most active companies have ten people or fewer, because most are from recent batches. Shut down companies were mostly small. The 22 public companies employ hundreds or thousands each." + STATUS_NOTE + YC,
      [C + "team_size_band", C + "team_size_band_order", C + "status"], [C + "total_companies"],
      cart(C + "team_size_band", C + "total_companies", C + "status", seriesType="bar", stack="normal", showLegend=True, legendPosition="top",
           xAxisType="category", xName="People", yName="Companies", splitColorGroups=STATUS_COLOURS),
      rules=[(C + "team_size_band", "notEquals", ["Not known"])], sorts=[(C + "team_size_band_order", False)], limit=100)
big = {C + "company": "Company", C + "batch": "Batch", C + "status": "Status", C + "industry": "Industry", C + "country": "Country",
       C + "one_liner": "What it does", C + "team_size": "People"}
chart("largest-yc-companies", "The 25 largest YC companies by team size",
      "YC companies with the most people as YC lists them today, with their batch, status, industry, country and one-line description. Team sizes come from the companies' own YC pages and are not always up to date." + YC,
      list(big)[:-1] + [C + "team_size"], [], table_config(big),
      sorts=[(C + "team_size", True)], limit=25)

# ---------- Launching on Hacker News ----------
POSTED = L + "posted_year"
chart("yc-launches-this-year-headline", "YC launches on Hacker News this year",
      "How many YC companies have launched on Hacker News so far this year, against the whole of last year. The line shows every year since 2017, when YC began putting the batch in Launch HN titles." + HN,
      [POSTED], [L + "matched_posts"],
      headline(L + "matched_posts", POSTED, "YC launches in {fct_hn_launches_posted_year}", "on last year", color=ORANGE),
      rules=[MATCHED, (POSTED, "greaterThanOrEqual", [2017])], sorts=[(POSTED, True)], dash=D_LAUNCHES, table="fct_hn_launches")
chart("median-points-headline", "Median points for a YC launch this year",
      "The middle number of points (upvotes) that YC companies' Launch HN posts received this year, against last year. It peaked in 2023 at about 160 and has fallen since, to about 70 this year." + HN,
      [POSTED], [L + "median_points"],
      headline(L + "median_points", POSTED, "Median points, {fct_hn_launches_posted_year}", "on last year", color=GOLD),
      rules=[MATCHED, (POSTED, "greaterThanOrEqual", [2017])], sorts=[(POSTED, True)], dash=D_LAUNCHES, table="fct_hn_launches")
chart("share-of-batch-launched-headline", "Share of YC companies that launched on Hacker News",
      "Of each year's YC companies, the share with a Launch HN post, for the latest batch year. It was about a quarter from 2017 to 2021 and has fallen as batches grew; recent companies may still launch, so the latest year will rise." + HN + YC,
      [YEAR], [C + "share_launched_on_hn"],
      headline(C + "share_launched_on_hn", YEAR, "Launched on Hacker News, batch of {fct_yc_companies_batch_year}", "on the year before", color=TEAL),
      rules=[STARTED, (YEAR, "greaterThanOrEqual", [2017])], sorts=[(YEAR, True)], dash=D_LAUNCHES)
chart("median-days-headline", "Median days from batch start to a YC launch",
      "The middle number of days between the start of a company's batch and its Launch HN post, for posts this year, against last year. Most companies launch two to three months in, around Demo Day. Batch start dates are approximate." + HN,
      [POSTED], [L + "median_days_after_batch_start"],
      headline(L + "median_days_after_batch_start", POSTED, "Days after batch start, {fct_hn_launches_posted_year}", "on last year", color=BLUE),
      rules=[MATCHED, (POSTED, "greaterThanOrEqual", [2017])], sorts=[(POSTED, True)], dash=D_LAUNCHES, table="fct_hn_launches")

chart("launch-posts-each-year", "Launch HN posts each year, by whether they are a YC company",
      "Every Hacker News post titled Launch HN, by year, split by whether it is matched to a YC company. YC launches peaked at about 175 in 2021. Most unmatched posts are from 2019 and 2020, when people outside YC used the name for their own launches; they got few points." + HN,
      [POSTED, L + "match_group"], [L + "total_posts"],
      cart(POSTED, L + "total_posts", L + "match_group", seriesType="bar", stack="normal", showLegend=True, legendPosition="top",
           xAxisType="category", xName="Year posted", yName="Posts", splitColorGroups=MATCH_COLOURS),
      rules=[(POSTED, "greaterThanOrEqual", [2017])], sorts=[(POSTED, False)], limit=100, dash=D_LAUNCHES, table="fct_hn_launches")
chart("launch-reception-each-year", "How YC launches were received on Hacker News, each year",
      "The middle number of points and comments YC companies' Launch HN posts received each year. Median points rose from about 80 in 2017 to a peak of about 160 in 2023, and have fallen since to about 70." + HN,
      [POSTED], [L + "median_points", L + "median_comments"],
      cart(POSTED, [L + "median_points", L + "median_comments"], seriesType="line", lineWidth=3, showSymbols=True, showLegend=True, legendPosition="top",
           m1Name="Median points", m2Name="Median comments", m1Color=ORANGE, m2Color=BLUE, xAxisType="category", xName="Year posted", yName="Per post"),
      rules=[MATCHED, (POSTED, "greaterThanOrEqual", [2017])], sorts=[(POSTED, False)], limit=100, dash=D_LAUNCHES, table="fct_hn_launches")
chart("share-launched-by-batch-year", "Share of each year's YC companies that launched on Hacker News",
      "Of the companies in each batch year, the share with a Launch HN post matched to them. About a quarter from 2017 to 2021, falling to about one in eight in 2024 and 2025 as batches grew. Recent companies may still launch." + HN + YC,
      [YEAR], [C + "share_launched_on_hn"],
      cart(YEAR, C + "share_launched_on_hn", seriesType="bar", showDataLabels=True, showLegend=False, m1Color=TEAL, m1Name="Launched on Hacker News",
           xAxisType="category", xName="Batch year", yName="Share of companies"),
      rules=[STARTED, (YEAR, "greaterThanOrEqual", [2017])], sorts=[(YEAR, False)], limit=100, dash=D_LAUNCHES)
chart("outcomes-by-launch", "What happened to YC companies from 2017 to 2022, by whether they launched on Hacker News",
      "YC companies from batches between 2017 and 2022, split by whether they posted a Launch HN, with their status today. About 22% of those that launched have been acquired or gone public, against 13% of those that did not; the share shut down is the same, about 21%. This shows a link, not that launching causes it." + STATUS_NOTE + HN,
      [C + "hn_launch_group", C + "status"], [C + "total_companies"],
      cart(C + "hn_launch_group", C + "total_companies", C + "status", seriesType="bar", stack="percent", orientation="horizontal", showLegend=True, legendPosition="top",
           xName="", yName="Share of companies", splitColorGroups=STATUS_COLOURS),
      rules=[(YEAR, "inBetween", [2017, 2022])], sorts=[(C + "hn_launch_group", False)], limit=100, dash=D_LAUNCHES)
top = {L + "title": "Launch HN post", L + "posted_at_day": "Posted", C + "batch": "Batch", C + "status": "Status today",
       L + "points": "Points", L + "comments": "Comments"}
chart("most-upvoted-yc-launches", "The 25 most upvoted YC launches on Hacker News",
      "The Launch HN posts by YC companies with the most points, with when they were posted, the company's batch and its status today. Hardware, climate and justice companies top the list more often than software." + HN,
      [L + "title", L + "posted_at_day", C + "batch", C + "status", L + "points", L + "comments"], [], table_config(top),
      rules=[MATCHED], sorts=[(L + "points", True)], limit=25, dash=D_LAUNCHES, table="fct_hn_launches")

# ---------- Raising money after YC ----------
FILED = F + "filed_year"
chart("yc-raises-this-year-headline", "Form D raises by YC companies this year",
      "How many private raises YC companies have filed on Form D so far this year, against the whole of last year. The line shows every year since 2009: it peaked at 170 in 2021." + FD,
      [FILED], [F + "yc_raises"],
      headline(F + "yc_raises", FILED, "YC raises filed in {fct_form_d_raises_filed_year}", "on last year", color=ORANGE),
      rules=[IS_YC, (FILED, "greaterThanOrEqual", [2009])], sorts=[(FILED, True)], dash=D_RAISES, table="fct_form_d_raises")
chart("yc-amount-raised-headline", "Amount raised on Form D by YC companies this year",
      "The total YC companies reported selling on Form D raises filed this year, against last year. 2021 was the high point, at about $4.4 billion." + FD,
      [FILED], [F + "total_sold"],
      headline(F + "total_sold", FILED, "Raised by YC companies, {fct_form_d_raises_filed_year}", "on last year", color=TEAL),
      rules=[IS_YC, (FILED, "greaterThanOrEqual", [2009])], sorts=[(FILED, True)], dash=D_RAISES, table="fct_form_d_raises")
chart("yc-median-raise-headline", "Median Form D raise by a YC company this year",
      "The middle amount sold among YC companies' Form D raises filed this year, against last year. It has been about $4 to $8 million since 2018, several times the median for other US tech companies." + FD,
      [FILED], [F + "median_sold"],
      headline(F + "median_sold", FILED, "Median YC raise, {fct_form_d_raises_filed_year}", "on last year", color=GOLD),
      rules=[IS_YC, (FILED, "greaterThanOrEqual", [2009])], sorts=[(FILED, True)], dash=D_RAISES, table="fct_form_d_raises")
chart("yc-share-of-tech-raises-headline", "YC companies' share of US tech raises on Form D this year",
      "Of all Form D raises filed this year by companies in the technology industry groups, the share filed by YC companies, against last year. It rose from under 1% before 2018 to about 2% in 2021." + FD,
      [FILED], [F + "share_yc"],
      headline(F + "share_yc", FILED, "YC share of tech raises, {fct_form_d_raises_filed_year}", "on last year", color=PURPLE),
      rules=[TECH, (FILED, "greaterThanOrEqual", [2009])], sorts=[(FILED, True)], dash=D_RAISES, table="fct_form_d_raises")

chart("yc-raises-each-year", "Form D raises by YC companies each year",
      "How many private raises YC companies filed on Form D each year. Filings rose from about 20 a year in 2012 to 170 in 2021, then fell back with the venture market. Recent batches have filed few so far: most early rounds are on SAFEs, which are often never filed." + FD,
      [FILED], [F + "yc_raises"],
      cart(FILED, F + "yc_raises", seriesType="bar", showDataLabels=True, showLegend=False, m1Color=ORANGE, m1Name="Raises", xAxisType="category", xName="Year filed", yName="Raises"),
      rules=[IS_YC, (FILED, "greaterThanOrEqual", [2009])], sorts=[(FILED, False)], limit=100, dash=D_RAISES, table="fct_form_d_raises")
chart("yc-amount-raised-each-year", "Amount YC companies raised on Form D each year",
      "The total YC companies reported selling on Form D raises filed each year. It passed $1 billion in 2018 and reached about $4.4 billion in 2021, the peak of the venture boom, then fell to $2.3 billion in 2022 and under $1 billion a year since. This year runs to the end of the latest quarter the SEC has published." + FD,
      [FILED], [F + "total_sold"],
      cart(FILED, F + "total_sold", seriesType="bar", showLegend=False, m1Color=TEAL, m1Name="Amount raised", xAxisType="category", xName="Year filed", yName="Amount raised"),
      rules=[IS_YC, (FILED, "greaterThanOrEqual", [2009])], sorts=[(FILED, False)], limit=100, dash=D_RAISES, table="fct_form_d_raises")
chart("median-raise-yc-vs-other-tech", "Median Form D raise, YC companies against other US tech companies",
      "The middle amount sold per raise each year, for YC companies and for every other company filing in the technology industry groups. Other tech raises sat around $1 million until 2018 and about $2 million since; YC companies' raises are usually two to four times that." + FD,
      [FILED, F + "issuer_group"], [F + "median_sold"],
      cart(FILED, F + "median_sold", F + "issuer_group", seriesType="line", lineWidth=3, showSymbols=True, showLegend=True, legendPosition="top",
           xAxisType="category", xName="Year filed", yName="Median raise", splitColorGroups=ISSUER_COLOURS),
      rules=[TECH, (FILED, "greaterThanOrEqual", [2010])], sorts=[(FILED, False)], limit=200, dash=D_RAISES, table="fct_form_d_raises")
chart("share-with-form-d-by-batch-year", "Share of each year's YC companies with a Form D raise",
      "Of the companies in each batch year, the share with at least one Form D raise matched to them. About a fifth of the companies from 2016 to 2019 have one. The share falls for recent batches because they have had less time to raise priced rounds, and companies outside the US may file elsewhere." + FD + YC,
      [YEAR], [C + "share_with_form_d"],
      cart(YEAR, C + "share_with_form_d", seriesType="bar", showDataLabels=True, showLegend=False, m1Color=ORANGE, m1Name="With a Form D raise",
           xAxisType="category", xName="Batch year", yName="Share of companies"),
      rules=[STARTED, (YEAR, "greaterThanOrEqual", [2009])], sorts=[(YEAR, False)], limit=100, dash=D_RAISES)
chart("outcomes-by-form-d", "What happened to YC companies from 2012 to 2020, by whether they filed a Form D",
      "YC companies from batches between 2012 and 2020, split by whether a Form D raise is matched to them, with their status today. 28% of those with a Form D raise have been acquired or gone public and 17% shut down, against 23% and 31% of the rest. Companies that raise priced rounds are the ones still going, so this shows a link, not a cause." + STATUS_NOTE + FD,
      [C + "form_d_group", C + "status"], [C + "total_companies"],
      cart(C + "form_d_group", C + "total_companies", C + "status", seriesType="bar", stack="percent", orientation="horizontal", showLegend=True, legendPosition="top",
           xName="", yName="Share of companies", splitColorGroups=STATUS_COLOURS),
      rules=[(YEAR, "inBetween", [2012, 2020])], sorts=[(C + "form_d_group", False)], limit=100, dash=D_RAISES)
biggest = {C + "company": "Company", C + "batch": "Batch", F + "filed_on_day": "Filed", F + "industry_group": "Industry on Form D",
           F + "security_type": "Security", F + "investors": "Investors", F + "amount_sold": "Amount sold"}
chart("largest-yc-raises", "The 25 largest Form D raises by YC companies",
      "YC companies' Form D raises with the most sold, with the company's batch, when it filed, the industry it gave and how many investors bought in. Rappi, Relativity Space and Legora lead." + FD,
      list(biggest), [], table_config(biggest), rules=[IS_YC], sorts=[(F + "amount_sold", True)], limit=25, dash=D_RAISES, table="fct_form_d_raises")

# ---------- Dashboards ----------
LINKS = ("[Y Combinator, batch by batch](../y-combinator-batch-by-batch/view) · [Launching on Hacker News](../launching-on-hacker-news/view) · "
         "[Raising money after YC](../raising-money-after-yc/view) · [About the data](../about-the-data/view)")

d = Dash()
d.md("Y Combinator, batch by batch",
     "Every company Y Combinator has funded and launched publicly, from the first batch in 2005 to the batches starting now: how many, what they work on, where they are and what happened to them.\n\n"
     "Status is what YC lists today. **Companies that never launched publicly are not in YC's directory**, so older batches look smaller and more successful than they were.\n\n" + LINKS, 3)
d.row(5, ("latest-batch-headline", "Companies in the latest batch", 9), ("ai-share-latest-batch-headline", "Working on AI, latest batch", 9),
      ("companies-each-year-headline", "Companies funded this year", 9), ("acquired-headline", "Acquired", 9))
d.heading("Turn to any class in the yearbook")
d.app("yc-yearbook", "The YC yearbook", 22)
d.heading("How many, and what happened to them?")
d.row(10, ("companies-per-batch-by-status", "Companies in each batch, by status today", 36))
d.row(10, ("outcomes-by-batch-year", "What happened to each year's companies", 36))
d.heading("What do they work on?")
d.row(10, ("ai-share-by-batch-year", "Share working on AI, by batch year", 16), ("industries-by-batch-year", "Industry mix, by batch year", 20))
d.row(10, ("top-tags-since-2025", "What companies since 2025 say they do", 18), ("where-yc-companies-are", "Where YC companies are based", 18))
d.heading("How big are they?")
d.row(9, ("team-size-by-status", "Team size today, by status", 36))
d.row(14, ("largest-yc-companies", "The 25 largest YC companies", 36))
d.save(D_BATCHES, "Y Combinator, batch by batch",
       "Every launched Y Combinator company since 2005: companies per batch, what happened to them, the rise of AI, industries, tags, locations and team sizes. From YC's public directory via the yc-oss API, updated daily.")

d = Dash()
d.md("Launching on Hacker News",
     "Most YC companies get one Launch HN post, pinned near the top of Hacker News, usually a couple of months into their batch. This page reads every post titled Launch HN, matches it to the YC company on the name and batch in the title, and compares the companies that launched with those that did not.\n\n"
     "**Posts by people outside YC who borrowed the name are kept but left unmatched**, and charts of reception count YC launches only.\n\n" + LINKS, 3)
d.row(5, ("yc-launches-this-year-headline", "YC launches this year", 9), ("median-points-headline", "Median points", 9),
      ("share-of-batch-launched-headline", "Share of companies that launched", 9), ("median-days-headline", "Days after batch start", 9))
d.heading("How many launch, and how are they received?")
d.row(10, ("launch-posts-each-year", "Launch HN posts each year", 18), ("launch-reception-each-year", "Median points and comments, each year", 18))
d.row(10, ("share-launched-by-batch-year", "Share of each year's companies that launched", 36))
d.heading("Does launching go with doing well?")
d.row(8, ("outcomes-by-launch", "Status today, 2017 to 2022 batches, by Launch HN", 36))
d.row(14, ("most-upvoted-yc-launches", "The 25 most upvoted YC launches", 36))
d.save(D_LAUNCHES, "Launching on Hacker News",
       "Launch HN posts on Hacker News matched to YC companies: how many launch, how they are received, when in the batch they launch and how launching companies have fared. From the HN Algolia search API and YC's directory.")

d = Dash()
d.md("Raising money after YC",
     "Every private raise filed with the SEC on Form D since 2008, matched to the YC company that filed it: how many raise, how much, how that compares with other US tech companies, and how companies that raised have fared.\n\n"
     "**Form D undercounts early rounds.** Many seed rounds are sold on SAFEs that are never filed, and companies outside the US file elsewhere, so recent batches show few raises.\n\n" + LINKS, 3)
d.row(5, ("yc-raises-this-year-headline", "YC raises filed this year", 9), ("yc-amount-raised-headline", "Raised by YC companies this year", 9),
      ("yc-median-raise-headline", "Median YC raise", 9), ("yc-share-of-tech-raises-headline", "YC share of US tech raises", 9))
d.heading("How many raise, and how much?")
d.row(10, ("yc-raises-each-year", "Raises by YC companies each year", 18), ("yc-amount-raised-each-year", "Amount raised each year", 18))
d.row(10, ("median-raise-yc-vs-other-tech", "Median raise, YC against other US tech", 18), ("share-with-form-d-by-batch-year", "Share of each year's companies with a raise", 18))
d.heading("Does raising go with doing well?")
d.row(8, ("outcomes-by-form-d", "Status today, 2012 to 2020 batches, by Form D", 36))
d.row(14, ("largest-yc-raises", "The 25 largest raises by YC companies", 36))
d.save(D_RAISES, "Raising money after YC",
       "Private raises filed with the SEC on Form D, matched to YC companies: how many raise, how much, against other US tech companies, and how they have fared. From the SEC's Form D data sets and YC's directory.")

d = Dash()
d.md("About this project",
     "**Y Combinator's company directory.** Every company with a public page on ycombinator.com/companies, one row per company, with batch, status, industry, tags, locations and team size. "
     "YC publishes no API; the community yc-oss project copies the directory every day from the search index behind YC's site, and this project loads that copy. No licence is stated; it is used here for a non-commercial showcase with attribution, and is not endorsed by Y Combinator.\n\n"
     "**Hacker News Launch HN posts.** Every Hacker News story whose title starts with Launch HN, with its points and comments, through the HN Search API by Algolia.\n\n"
     "**How the sources join.** A Launch HN post is matched to a YC company when the name in its title, reduced to letters and digits, matches the company's name, page name or a former name, and the batch in the title matches the company's batch. "
     "Posts without a batch in the title match only when exactly one company has that name and its batch began before the post. About 92% of posts with a batch in the title match one company. The join is in the semantic layer: Launch HN posts join YC companies, and YC batches join both.\n\n"
     "**SEC Form D raises.** Every private raise filed with the SEC on Form D since 2008, from the SEC's quarterly data sets, with investment funds left out. A raise is a company's first filing and its amendments. "
     "It is matched to a YC company when the issuer's name, with Inc., Corp. or LLC removed, is a name only that company has used, the issuer is a corporation incorporated within four years before the batch, and it filed no earlier than a year before the batch. Form D raises join YC companies in the semantic layer.\n\n"
     "**Batch start dates are approximate.** YC does not publish them, so winter batches start in January, spring in April, summer in June and fall in September.\n\n"
     "**Working on AI** means an AI tag (AI, Generative AI, Machine Learning, AI Assistant and similar) or AI words in the one-line description.\n\n" + LINKS, 8)
d.row(5, ("data-sources-and-loads", "Sources, licences and latest loads", 36))
d.save(D_ABOUT, "About the data", "Where each source comes from, its licence, how the sources join, and when each was last loaded.")
print(f"wrote {len(list((OUT / 'charts').glob('*.yml')))} charts and {len(list((OUT / 'dashboards').glob('*.yml')))} dashboards")
