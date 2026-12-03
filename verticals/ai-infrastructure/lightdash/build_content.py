"""Writes the charts, dashboards and spaces in this folder. Change this script, not the YAML files.

Run it with `uv run python lightdash/build_content.py`. The one chart it does not write is
`charts/data-sources-and-loads.yml`, the table on the About the data dashboard, which is kept by hand.
"""
import pathlib
import uuid

import yaml

OUT = pathlib.Path(__file__).resolve().parent
IMPORTS, BUILD_OUT = "ai-hardware-imports", "ai-build-out"
D_IMPORTS, D_ABOUT, D_BUILD_OUT, D_CHIPS = "ai-hardware-coming-into-the-us", "about-the-data", "the-ai-build-out", "ai-chips-and-data-centres"

GREEN, TEAL, GOLD, INK, GREY, RED, BLUE, PURPLE = "#76b900", "#1a9e8f", "#d4a017", "#2c3e50", "#9aa5b1", "#c0392b", "#3b6fb6", "#7b4fa8"
CATEGORY_COLOURS = (f"Servers and computers=servers={GREEN}; Boards and parts=boards={TEAL}; Networking=networking={BLUE}; "
                    f"Storage=storage={PURPLE}; Chips=chips={GOLD}; Chip-making machines=chip-making={GREY}")
# The eight largest countries change slowly; one whose name is not listed here gets the chart's default colour.
COUNTRY_COLOURS = ("Taiwan=taiwan=#76b900; Mexico=mexico=#1a9e8f; Vietnam=vietnam=#3b6fb6; Thailand=thailand=#7b4fa8; "
                   "South Korea=south korea=#d4a017; Malaysia=malaysia=#e07b39; China=china=#c0392b; Philippines=philippines=#8fb8de; "
                   "Other countries=other countries=#c8cdd3")
PERIOD_COLOURS = f"Latest 12 months=latest={GREEN}; The 12 months before=the 12={GREY}"

F = "fct_imports_"
EXPLORE = "fct_imports"
WHOLE = (F + "is_in_whole_twelve_months", "equals", [True])
LATEST_12 = (F + "period", "equals", ["Latest 12 months"])
SERVERS = (F + "product", "equals", ["Servers and desktop units"])
CENSUS = (" US imports for the products that make up AI hardware, by country of origin, in US dollars of the day as declared at the border."
          " From the US Census Bureau, updated monthly.")


def fid(seed): return str(uuid.uuid5(uuid.NAMESPACE_URL, "ai-infrastructure/" + seed))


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


def chart(slug, name, desc, dims, metrics, config, rules=(), sorts=(), limit=500, dash=D_IMPORTS, space=IMPORTS, table=EXPLORE, calcs=()):
    """`calcs` are table calculations as (name, display name, sql) or (name, display name, sql, format)."""
    doc = {
        "chartConfig": config, "contentType": "chart", "dashboardSlug": dash, "description": desc,
        "metricQuery": {"additionalMetrics": [], "customDimensions": [], "dimensions": dims, "exploreName": table,
                        "filters": flt(slug, rules), "limit": limit, "metricOverrides": {}, "metrics": metrics,
                        "sorts": [{"descending": d, "fieldId": f} for f, d in sorts],
                        "tableCalculations": [{"displayName": c[1], "name": c[0], "sql": c[2], **({"format": c[3]} if len(c) > 3 else {})} for c in calcs],
                        "timezone": "project_timezone"},
        "name": name, "slug": slug, "spaceSlug": space, "tableConfig": {"columnOrder": dims + metrics},
        "tableName": table, "verification": None, "version": 1}
    doc["tableConfig"]["columnOrder"] += [c[0] for c in calcs]
    (OUT / "charts" / f"{slug}.yml").write_text(yaml.safe_dump(doc, sort_keys=True, allow_unicode=True, width=100))


def cart(x, m, split=None, **opts):
    fields = {"x": x}
    for i, f in enumerate(m if isinstance(m, list) else [m], start=1): fields[f"m{i}"] = f
    if split: fields["splitBy"] = split
    return {"type": "data_app_viz", "config": {"dataAppVizSlug": "customizable-cartesian-chart",
                                                 "fieldMapping": fields, "optionValues": opts}}


def headline(value, time, label, cmp_label, fmt="percentage", color=INK, compare=None, **extra):
    opts = {"colorSparklineByTrend": False, "comparisonFormat": fmt, "comparisonLabel": cmp_label, "comparisonSource": "previousPeriod",
            "comparisonDecimals": 1, "label": label, "labelTransform": "none", "showCardBorder": False, "showCardShadow": False,
            "sparklineColor": color, "valueAggregation": "latest"}
    opts.update(extra)
    return {"type": "data_app_viz", "config": {"dataAppVizSlug": "big-number-with-sparkline-trend",
                                                 "fieldMapping": {"value": value, "time": time, **({"comparisonValue": compare} if compare else {})}, "optionValues": opts}}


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
    def save(self, slug, name, desc, space_slug, verified=False):
        doc = {"config": {"isAddFilterDisabled": False, "isDateZoomDisabled": True}, "contentType": "dashboard", "description": desc,
               "filters": {"dimensions": [], "metrics": [], "tableCalculations": []}, "name": name, "slug": slug, "spaceSlug": space_slug,
               "tabs": [], "tiles": self.tiles, "verification": None, "version": 1}
        if verified:  # the lead dashboard carries the verified badge; upload applies it
            doc["verified"] = True
        (OUT / "dashboards" / f"{slug}.yml").write_text(yaml.safe_dump(doc, sort_keys=True, allow_unicode=True, width=100))


for folder in ("charts", "dashboards", "spaces"): (OUT / folder).mkdir(exist_ok=True)
for old in (OUT / "charts").glob("*.yml"):
    if old.stem != "data-sources-and-loads": old.unlink()
space(IMPORTS, "AI hardware imports")
space(BUILD_OUT, "The AI build-out")

# ---------- Headlines: the latest twelve months against the twelve before ----------
TWELVE = F + "twelve_months_to_month"
TWELVE_NOTE = (" The figure is the twelve months to the newest month Census has published, compared with the twelve months before."
               " The line shows each twelve months back to 2014.")

chart("ai-hardware-imports-headline", "AI hardware imported into the US, latest 12 months",
      "The value of everything in this project that arrived in the US: chips, servers and other computers, boards and parts, storage, networking equipment and chip-making machines." + TWELVE_NOTE + CENSUS,
      [TWELVE], [F + "total_import_value"],
      headline(F + "total_import_value", TWELVE, "AI hardware imported, 12 months to {fct_imports_twelve_months_to_month}", "on the 12 months before", color=GREEN),
      rules=[WHOLE], sorts=[(TWELVE, True)])
chart("server-imports-headline", "Servers imported into the US, latest 12 months",
      "The value of servers and desktop computer units that arrived in the US. Census does not separate servers from desktop units, but the value of each unit has risen many times over, which points to large servers for data centres." + TWELVE_NOTE + CENSUS,
      [TWELVE], [F + "total_import_value"],
      headline(F + "total_import_value", TWELVE, "Servers imported, 12 months to {fct_imports_twelve_months_to_month}", "on the 12 months before", color=TEAL),
      rules=[WHOLE, SERVERS], sorts=[(TWELVE, True)])
chart("server-price-headline", "Average declared value of an imported server, latest 12 months",
      "The value of servers and desktop units that arrived in the US divided by how many arrived. A rising figure means a mix shifting towards bigger machines, such as servers built around AI chips." + TWELVE_NOTE + CENSUS,
      [TWELVE], [F + "price_per_unit"],
      headline(F + "price_per_unit", TWELVE, "Value of one server, 12 months to {fct_imports_twelve_months_to_month}", "on the 12 months before", color=GOLD),
      rules=[WHOLE, SERVERS], sorts=[(TWELVE, True)])
chart("duty-headline", "Import duty owed on AI hardware, latest 12 months",
      "Census's estimate of the import duty owed on the AI hardware that cleared customs for use in the US. Until 2024 all of it was owed on goods from China; in the latest twelve months China accounts for about half." + TWELVE_NOTE + CENSUS,
      [TWELVE], [F + "total_duty"],
      headline(F + "total_duty", TWELVE, "Duty owed, 12 months to {fct_imports_twelve_months_to_month}", "on the 12 months before", color=RED),
      rules=[WHOLE], sorts=[(TWELVE, True)])

# ---------- How much is coming in ----------
chart("ai-hardware-imports-by-kind-by-month", "AI hardware imported each month by kind, since 2013",
      "The value of AI hardware arriving in the US each month, stacked by kind. Servers and computers are the largest part. Imports roughly doubled in the twelve months to the newest month, as companies built data centres for AI." + CENSUS,
      [F + "month_month", F + "category"], [F + "total_import_value"],
      cart(F + "month_month", F + "total_import_value", F + "category", seriesType="bar", stack="normal", showLegend=True, legendPosition="top",
           xAxisType="time", xTimeFormat="{MMM} {yyyy}", xName="Month", yName="Import value", splitColorGroups=CATEGORY_COLOURS),
      sorts=[(F + "month_month", False)], limit=5000)
chart("imports-by-product-latest-against-before", "AI hardware imported by product, latest 12 months against the 12 before",
      "The value of each kind of AI hardware that arrived in the US in the twelve months to the newest month published, beside the twelve months before. Servers more than doubled, and memory modules and solid state storage grew fastest of all." + CENSUS,
      [F + "product", F + "period"], [F + "total_import_value"],
      cart(F + "product", F + "total_import_value", F + "period", seriesType="bar", orientation="horizontal", showLegend=True, legendPosition="top",
           xName="", yName="Import value", splitColorGroups=PERIOD_COLOURS),
      rules=[(F + "period", "notNull", [])], sorts=[(F + "total_import_value", True)], limit=100)

# ---------- Where it comes from ----------
chart("where-ai-hardware-comes-from", "Where AI hardware comes from, latest 12 months",
      "The countries that sent the most AI hardware to the US in the twelve months to the newest month published, by value. Country means where the goods were made, not where they were shipped from. Taiwan and Mexico lead because between them they supply most of the servers." + CENSUS,
      [F + "country"], [F + "total_import_value"],
      cart(F + "country", F + "total_import_value", seriesType="bar", orientation="horizontal", showDataLabels=True, showLegend=False, m1Color=GREEN,
           m1Name="Import value", xName="", yName="Import value"),
      rules=[LATEST_12], sorts=[(F + "total_import_value", True)], limit=15)
chart("country-shares-each-year", "Each country's share of AI hardware imports, each 12 months since 2014",
      "The share of AI hardware arriving in the US from each of the eight largest countries of origin in the latest twelve months, and every other country together, for each twelve months back from the newest month published. China sent nearly half until 2018, when tariffs on Chinese goods began, and about 2% in the latest twelve months. Taiwan, Mexico and Vietnam have taken its place." + CENSUS,
      [TWELVE, F + "country_group"], [F + "total_import_value"],
      cart(TWELVE, F + "total_import_value", F + "country_group", seriesType="bar", stack="percent", splitSort="total", showLegend=True, legendPosition="top", splitColorGroups=COUNTRY_COLOURS,
           xAxisType="category", xTimeFormat="{MMM} {yyyy}", xName="Twelve months to", yName="Share of import value"),
      rules=[WHOLE], sorts=[(TWELVE, False)], limit=5000)
chart("where-servers-come-from-by-month", "Where servers come from, each month since 2013",
      "The value of servers and desktop computer units arriving in the US each month from the eight countries that sent the most AI hardware of every kind in the latest twelve months, with every other country together. Mexico has supplied most of them throughout. Taiwan's share rose from about 2% before 2019 to about 40% now, and shipments from both have climbed steeply since 2024." + CENSUS,
      [F + "month_month", F + "country_group"], [F + "total_import_value"],
      cart(F + "month_month", F + "total_import_value", F + "country_group", seriesType="bar", stack="normal", splitSort="total", showLegend=True,
           legendPosition="top", splitColorGroups=COUNTRY_COLOURS, xAxisType="time", xTimeFormat="{MMM} {yyyy}", xName="Month", yName="Import value"),
      rules=[SERVERS], sorts=[(F + "month_month", False)], limit=5000)

# ---------- What it costs ----------
chart("server-price-by-month", "Average declared value of an imported server, each month since 2013",
      "The value of servers and desktop units arriving in the US each month divided by how many arrived. It rose slowly from about $800 in 2013 to about $2,000 in 2022, then jumped to about $14,000 in 2026, as the mix shifted to large servers built around AI chips." + CENSUS,
      [F + "month_month"], [F + "price_per_unit"],
      cart(F + "month_month", F + "price_per_unit", seriesType="line", lineWidth=2.5, showLegend=False, m1Color=GOLD, m1Name="Value of one server",
           xAxisType="time", xTimeFormat="{MMM} {yyyy}", xName="Month", yName="Average value per unit"),
      rules=[SERVERS], sorts=[(F + "month_month", False)], limit=1000)
chart("gpus-and-cpus-by-month", "Graphics chips and central processors imported each month, since July 2024",
      "The value of bare graphics chips (GPUs) and central processors (CPUs) arriving in the US each month. The US product codes only separated them in July 2024, so there is nothing earlier. Bare chips are small next to servers, because most AI chips arrive already fitted to boards and inside servers." + CENSUS,
      [F + "month_month", F + "product"], [F + "total_import_value"],
      cart(F + "month_month", F + "total_import_value", F + "product", seriesType="bar", showLegend=True, legendPosition="top", xAxisType="time",
           xTimeFormat="{MMM} {yyyy}", xName="Month", yName="Import value",
           splitColorGroups=f"Graphics chips (GPUs)=graphics={GREEN}; Central processors (CPUs)=central={BLUE}"),
      rules=[(F + "product", "equals", ["Graphics chips (GPUs)", "Central processors (CPUs)"])],
      sorts=[(F + "month_month", False)], limit=500)
chart("duty-by-month", "Import duty owed on AI hardware each month, by country, since 2013",
      "Census's estimate of the import duty owed each month on AI hardware that cleared customs for use in the US, for the eight countries that sent the most AI hardware in the latest twelve months and every other country together. Duty was close to nothing before the 2018 tariffs on Chinese goods. Until 2024 all of it was owed on goods from China; in the latest twelve months China accounts for about half." + CENSUS,
      [F + "month_month", F + "country_group"], [F + "total_duty"],
      cart(F + "month_month", F + "total_duty", F + "country_group", seriesType="bar", stack="normal", splitSort="total", showLegend=True, legendPosition="top", splitColorGroups=COUNTRY_COLOURS,
           xAxisType="time", xTimeFormat="{MMM} {yyyy}", xName="Month", yName="Duty owed"),
      sorts=[(F + "month_month", False)], limit=5000)
chart("chip-making-machines-by-country", "Where chip-making machines come from, latest 12 months",
      "The value of machines for making chips, wafers and the masks used to print them that arrived in the US in the twelve months to the newest month published, by country of origin. They come mostly from Japan, the Netherlands and South Korea, and track how fast chip factories in the US are being fitted out." + CENSUS,
      [F + "country"], [F + "total_import_value"],
      cart(F + "country", F + "total_import_value", seriesType="bar", orientation="horizontal", showDataLabels=True, showLegend=False, m1Color=GREY,
           m1Name="Import value", xName="", yName="Import value"),
      rules=[LATEST_12, (F + "category", "equals", ["Chip-making machines"])], sorts=[(F + "total_import_value", True)], limit=10)


# ---------- The AI build-out: money, buildings, hardware and computing power ----------
Q, C, CO, G, DC = "dim_quarters_", "fct_construction_", "fct_company_quarters_", "fct_gpu_clusters_", "dim_companies_"
QUARTER, MONTH, CO_QUARTER, IMPORT_QUARTER = Q + "quarter_quarter", C + "month_month", CO + "quarter_quarter", F + "quarter_quarter"
REPORTED = (CO + "all_big_five_reported", "equals", [True])
JOINS = (" The sources are joined on the quarter in the semantic layer, through the AI build-out by quarter table, and Lightdash keeps each"
         " source's totals right across the joins.")
SEC = " Capital spending is cash paid for property and equipment, from each company's 10-Q and 10-K filings with the SEC; equipment taken on finance leases is not included. Fiscal quarters are placed in the calendar quarter holding their midpoint."
BUILDINGS = " US private construction spending from the US Census Bureau, seasonally adjusted and shown as a yearly rate, so each month can be compared directly. Updated monthly."
EPOCH = " From Epoch AI's GPU clusters dataset (CC BY 4.0). Computing power is in H100 equivalents, the number of Nvidia H100 chips that would match it. Epoch's public list thins out after early 2025, so the latest year is undercounted."
COMPANY_COLOURS = ("Microsoft=microsoft=#3b6fb6; Amazon=amazon=#e07b39; Alphabet=alphabet=#76b900; Meta=meta=#7b4fa8; "
                   "Oracle=oracle=#c0392b; CoreWeave=coreweave=#1a9e8f")
BUILDING_COLOURS = (f"Data centres=data centres={GREEN}; Power plants and grid=power={GOLD}; "
                    f"Chip and electronics factories=chip={BLUE}; General offices=general={GREY}")
CLUSTER_COLOURS = f"United States=united states={BLUE}; China=china={RED}; Rest of the world=rest={TEAL}; Not known=not known={GREY}"
CLOUD = (CO + "kind", "equals", ["Cloud companies"])
SINCE_2015 = (Q + "year", "greaterThanOrEqual", [2015])

chart("cloud-capital-spending-headline", "Cloud company capital spending, latest quarter",
      "What Microsoft, Amazon, Alphabet, Meta, Oracle and CoreWeave together paid for buildings, servers, chips and power equipment in the latest quarter all five largest have reported, against the quarter before. The line shows every quarter back to 2013." + SEC,
      [CO_QUARTER], [CO + "cloud_capital_spending"],
      headline(CO + "cloud_capital_spending", CO_QUARTER, "Cloud company capital spending, {fct_company_quarters_quarter_quarter}", "on the quarter before", color=BLUE),
      rules=[REPORTED], sorts=[(CO_QUARTER, True)], dash=D_BUILD_OUT, space=BUILD_OUT, table="fct_company_quarters")
chart("data-centre-construction-headline", "Data centre construction in the US, latest month at a yearly rate",
      "Money being spent building data centres in the US in the newest month Census has published, as a yearly rate, against the month before. The line goes back to January 2014, when Census first counted data centres on their own." + BUILDINGS,
      [MONTH], [C + "construction_spending_annual_rate"],
      headline(C + "construction_spending_annual_rate", MONTH, "Data centre construction, {fct_construction_month_month}, yearly rate", "on the month before", color=GREEN),
      rules=[(C + "category", "equals", ["Data center"])], sorts=[(MONTH, True)], dash=D_BUILD_OUT, space=BUILD_OUT, table="fct_construction")
chart("nvidia-revenue-headline", "Nvidia revenue, latest quarter",
      "Nvidia's revenue in its latest reported quarter, against the quarter before. Most of it now comes from chips and systems for data centres, so it tracks what the cloud companies spend on AI hardware. The line goes back to 2013." + SEC,
      [CO_QUARTER], [CO + "nvidia_revenue"],
      headline(CO + "nvidia_revenue", CO_QUARTER, "Nvidia revenue, {fct_company_quarters_quarter_quarter}", "on the quarter before", color=GOLD),
      rules=[(CO + "ticker", "equals", ["NVDA"])], sorts=[(CO_QUARTER, True)], dash=D_BUILD_OUT, space=BUILD_OUT, table="fct_company_quarters")
chart("server-imports-quarter-headline", "Servers imported into the US, latest quarter",
      "The value of servers and desktop computer units that arrived in the US in the latest whole quarter Census has published, against the quarter before. Most AI chips arrive inside these servers." + CENSUS,
      [IMPORT_QUARTER], [F + "server_imports"],
      headline(F + "server_imports", IMPORT_QUARTER, "Servers imported, {fct_imports_quarter_quarter}", "on the quarter before", color=TEAL),
      rules=[(F + "is_in_whole_quarter", "equals", [True])], sorts=[(IMPORT_QUARTER, True)], dash=D_BUILD_OUT, space=BUILD_OUT, table="fct_imports")

chart("four-measures-of-the-ai-build-out", "Money, buildings and hardware for AI, each quarter since 2015",
      "Four sources joined on the calendar quarter. What the six cloud companies paid for property and equipment (SEC filings), Nvidia's revenue (SEC filings), the value of servers arriving in the US (Census trade figures) and the money spent building US data centres (Census construction spending). All four climbed together from 2023. Cloud company capital spending passed $200bn a quarter in 2026. The chart ends at the latest quarter all four sources have published." + JOINS,
      [QUARTER], [CO + "cloud_capital_spending", CO + "nvidia_revenue", F + "server_imports", C + "data_centre_construction"],
      cart(QUARTER, [CO + "cloud_capital_spending", CO + "nvidia_revenue", F + "server_imports", C + "data_centre_construction"], seriesType="line", lineWidth=2.5,
           showLegend=True, legendPosition="top", xAxisType="time", xTimeFormat="auto", xName="Quarter", yName="US dollars a quarter",
           m1Name="Cloud company capital spending", m2Name="Nvidia revenue", m3Name="Servers imported into the US", m4Name="US data centre construction",
           m1Color=BLUE, m2Color=GOLD, m3Color=TEAL, m4Color=GREEN),
      rules=[SINCE_2015, REPORTED, (F + "is_in_whole_quarter", "equals", [True]), (C + "is_in_whole_quarter", "equals", [True]),
             (CO + "nvidia_revenue", "notNull", [], "metric")],
      sorts=[(QUARTER, False)], dash=D_BUILD_OUT, space=BUILD_OUT, table="dim_quarters")
chart("cloud-capital-spending-by-company", "Capital spending of the cloud companies each quarter, since 2015",
      "What each of the six cloud companies paid for property and equipment each quarter, stacked. Amazon spends the most. Oracle and CoreWeave, small until 2024, now each spend more in a quarter than they did in the whole of 2024." + SEC,
      [CO + "quarter_quarter", CO + "company"], [CO + "total_capital_spending"],
      cart(CO + "quarter_quarter", CO + "total_capital_spending", CO + "company", seriesType="bar", stack="normal", splitSort="total", showLegend=True, legendPosition="top",
           splitColorGroups=COMPANY_COLOURS, xAxisType="time", xTimeFormat="auto", xName="Quarter", yName="Capital spending"),
      rules=[CLOUD, (CO + "year", "greaterThanOrEqual", [2015])], sorts=[(CO + "quarter_quarter", False)], limit=1000, dash=D_BUILD_OUT, space=BUILD_OUT, table="fct_company_quarters")
chart("capital-spending-share-of-revenue", "Capital spending as a share of revenue, each quarter since 2015",
      "Each cloud company's capital spending divided by its revenue in the same quarter. Before 2023 most spent between 5% and 20% of revenue, and Meta a little more. In the latest quarter Amazon, Alphabet and Microsoft spent about 40% and Meta about half, and Oracle spent more than its whole revenue. CoreWeave, which spends more than twice its revenue, is left out so the others stay readable." + SEC,
      [CO + "quarter_quarter", CO + "company"], [CO + "capital_spending_share_of_revenue"],
      cart(CO + "quarter_quarter", CO + "capital_spending_share_of_revenue", CO + "company", seriesType="line", lineWidth=2, showLegend=True, legendPosition="top",
           splitColorGroups=COMPANY_COLOURS, xAxisType="time", xTimeFormat="auto", xName="Quarter", yName="Share of revenue"),
      rules=[CLOUD, (CO + "ticker", "notEquals", ["CRWV"]), (CO + "year", "greaterThanOrEqual", [2015])], sorts=[(CO + "quarter_quarter", False)], limit=1000,
      dash=D_BUILD_OUT, space=BUILD_OUT, table="fct_company_quarters")
chart("construction-for-ai-by-month", "Building data centres, power, chip factories and offices, each month since 2014",
      "Money being spent each month building US data centres, power plants and the grid, and factories for chips and electronics, against general offices for scale. Data centre building passed general offices in 2025 and is now more than twice as much. Chip factory building peaked in mid 2024, as plants funded by the CHIPS Act were built, and has fallen since." + BUILDINGS,
      [MONTH, C + "building"], [C + "construction_spending_annual_rate"],
      cart(MONTH, C + "construction_spending_annual_rate", C + "building", seriesType="line", lineWidth=2, showLegend=True, legendPosition="top",
           splitColorGroups=BUILDING_COLOURS, xAxisType="time", xTimeFormat="{MMM} {yyyy}", xName="Month", yName="Spending, yearly rate"),
      rules=[(C + "building", "equals", ["Data centres", "Power plants and grid", "Chip and electronics factories", "General offices"]), (C + "year", "greaterThanOrEqual", [2014])],
      sorts=[(MONTH, False)], limit=1000, dash=D_BUILD_OUT, space=BUILD_OUT, table="fct_construction")
chart("capital-spending-and-computing-power-by-company", "Capital spending and AI computing power brought online, 2023 to 2025",
      "For each cloud company, what it paid for property and equipment from 2023 to 2025 (SEC filings, bars) against the computing power of the large AI clusters it owns that came online in the same years (Epoch AI, line). "
      "The two sources are joined on the company in the semantic layer, through the Companies table. Meta, Microsoft and Oracle brought the most computing power online, Oracle on less than a third of Microsoft's spending. Amazon and Alphabet spent the most but run much of their AI on their own chips and in clusters Epoch's public list does not cover, so their computing power is undercounted." + EPOCH,
      [DC + "company"], [CO + "total_capital_spending", G + "total_added_h100_equivalents"],
      cart(DC + "company", [CO + "total_capital_spending", G + "total_added_h100_equivalents"], seriesType="bar", m2Type="line", dualAxis=True, m2Right=True,
           showLegend=True, legendPosition="top", m1Name="Capital spending, 2023 to 2025", m2Name="H100 equivalents brought online, 2023 to 2025",
           m1Color=BLUE, m2Color=GOLD, xName="", yName="Capital spending", yRightName="H100 equivalents"),
      rules=[(DC + "kind", "equals", ["Cloud companies"]), (CO + "year", "inBetween", [2023, 2025]), (G + "first_operational_year", "inBetween", [2023, 2025])],
      sorts=[(CO + "total_capital_spending", True)], limit=20, dash=D_BUILD_OUT, space=BUILD_OUT, table="dim_companies")
chart("largest-ai-cluster-owners", "Who owns the most AI computing power, in large clusters",
      "The computing power of the large AI clusters each owner runs, counting each cluster once at its latest phase. xAI's Colossus in Memphis is the largest single cluster. Meta, Microsoft and Oracle follow. Clusters with no known owner, most of them in China, are left out." + EPOCH,
      [G + "owner_company"], [G + "total_h100_equivalents"],
      cart(G + "owner_company", G + "total_h100_equivalents", seriesType="bar", orientation="horizontal", showDataLabels=True, showLegend=False, m1Color=BLUE,
           m1Name="H100 equivalents", xName="", yName="H100 equivalents"),
      rules=[(G + "is_latest_phase", "equals", [True]), (G + "owner_company", "notEquals", ["Not known"])], sorts=[(G + "total_h100_equivalents", True)], limit=15,
      dash=D_BUILD_OUT, space=BUILD_OUT, table="fct_gpu_clusters")
chart("ai-computing-power-coming-online-by-country", "AI computing power coming online each year, by country",
      "The computing power of large AI clusters that started running each year, by where they are. A cluster built in phases counts only what each phase added. Most of it has been in the United States since 2022. Clusters in China are anonymised and rounded in Epoch's public data." + EPOCH,
      [G + "first_operational_year", G + "country_group"], [G + "total_added_h100_equivalents"],
      cart(G + "first_operational_year", G + "total_added_h100_equivalents", G + "country_group", seriesType="bar", stack="normal", showLegend=True, legendPosition="top",
           splitColorGroups=CLUSTER_COLOURS, xAxisType="category", xName="Year first running", yName="H100 equivalents added"),
      rules=[(G + "first_operational_year", "greaterThanOrEqual", [2017])], sorts=[(G + "first_operational_year", False)], limit=500,
      dash=D_BUILD_OUT, space=BUILD_OUT, table="fct_gpu_clusters")
cluster_columns = [G + "cluster", G + "owner_company", G + "country", G + "first_operational_date_day", G + "primary_chip"]
cluster_metrics = [G + "total_ai_chips", G + "total_h100_equivalents", G + "total_power_capacity_mw", G + "total_hardware_cost", CO + "total_capital_spending"]
names = {G + "cluster": "Cluster", G + "owner_company": "Owner", G + "country": "Country", G + "first_operational_date_day": "First running",
         G + "primary_chip": "Main chip", G + "total_ai_chips": "AI chips", G + "total_h100_equivalents": "H100 equivalents",
         G + "total_power_capacity_mw": "Power (MW)", G + "total_hardware_cost": "Hardware cost",
         CO + "total_capital_spending": "Owner's capital spending that quarter"}
chart("largest-ai-clusters", "The 20 largest AI clusters",
      "The largest AI computing clusters in Epoch AI's public list, by computing power, at their latest phase, with owner, country, when they started running, their main chip, how many chips, the power they draw (including cooling) and Epoch's estimate of what the hardware cost. For clusters owned by a company whose SEC filings are loaded, the last column is what the owner paid for property and equipment in the quarter the cluster started running, joined in the semantic layer on owner and quarter." + EPOCH,
      cluster_columns, cluster_metrics,
      {"type": "table", "config": {"columns": {f: {"name": n, "visible": True} for f, n in names.items()}, "hideRowNumbers": True,
                                   "showColumnCalculation": False, "showResultsTotal": False, "showTableNames": False}},
      rules=[(G + "is_latest_phase", "equals", [True])], sorts=[(G + "total_h100_equivalents", True)], limit=20,
      dash=D_BUILD_OUT, space=BUILD_OUT, table="fct_gpu_clusters")


# ---------- AI chips and data centres: Epoch AI's chip sales, chip owners and data centres ----------
S, P, DQ = "fct_chip_sales_", "fct_chip_purchases_", "fct_data_centre_quarters_"
S_QUARTER, P_QUARTER, DQ_QUARTER = S + "quarter_quarter", P + "quarter_quarter", DQ + "quarter_quarter"
SALES_REPORTED, BOUGHT_REPORTED = (S + "is_reported_quarter", "equals", [True]), (P + "is_reported_quarter", "equals", [True])
CHIPS = (" From Epoch AI's AI chip sales and AI chip owners datasets (CC BY 4.0), estimated from company reports and analyst estimates. Computing power is in H100 equivalents,"
         " the number of Nvidia H100 chips that would match it, so newer chips count for more than one. The newest quarter, which Epoch is still counting, is left out.")
CENTRES = (" From Epoch AI's AI data centers dataset (CC BY 4.0), which tracks about a hundred of the world's largest AI data centres from satellite images, permits and company statements."
           " Figures after today are announced or expected plans. Power includes cooling.")
DESIGNER_COLOURS = (f"Nvidia=nvidia={GREEN}; Cloud companies' own chips=cloud={BLUE}; AMD=amd={RED}; Chinese chips=chinese={GOLD}")
USD = {"type": "currency", "currency": "USD", "round": 0}
OWNER_COLOURS = (COMPANY_COLOURS + "; xAI=xai=#2c3e50; SpaceXAI=spacexai=#2c3e50; Owners in China=china=#d4a017; "
                 "Everyone else=everyone=#c8cdd3; Not known=not known=#c8cdd3")

chart("computing-power-sold-headline", "AI computing power sold, latest quarter",
      "The computing power of all the AI chips sold in the latest quarter Epoch AI has counted in full, from Nvidia, AMD, Google, Amazon, Huawei and Cambricon, against the quarter before. The line goes back to 2022." + CHIPS,
      [S_QUARTER], [S + "computing_power_sold"],
      headline(S + "computing_power_sold", S_QUARTER, "H100 equivalents sold, {fct_chip_sales_quarter_quarter}", "on the quarter before", color=GREEN),
      rules=[SALES_REPORTED], sorts=[(S_QUARTER, True)], dash=D_CHIPS, space=BUILD_OUT, table="fct_chip_sales")
chart("data-centre-power-headline", "Power of the largest AI data centres, this quarter",
      "The power drawn by the largest AI data centres Epoch AI tracks, as at the end of this quarter, against the quarter before. The line goes back to 2019. A gigawatt (1,000 MW) is about the average power use of 800,000 US homes." + CENTRES,
      [DQ_QUARTER], [DQ + "total_data_centre_power_mw"],
      headline(DQ + "total_data_centre_power_mw", DQ_QUARTER, "MW in the largest AI data centres, {fct_data_centre_quarters_quarter_quarter}", "on the quarter before", color=GOLD),
      rules=[(DQ + "is_plan", "equals", [False])], sorts=[(DQ_QUARTER, True)], dash=D_CHIPS, space=BUILD_OUT, table="fct_data_centre_quarters")

chart("ai-computing-power-sold-by-kind", "AI computing power sold each quarter, by kind of chip, since 2022",
      "The computing power of the AI chips sold each quarter, stacked by who designed them. It rose from under 100,000 H100 equivalents a quarter in 2022 to over 6 million in the second quarter of 2026. Nvidia's share fell from about 85% in 2023 to about two thirds since 2024, as Google's TPUs and Amazon's Trainium chips took a growing part." + CHIPS,
      [S_QUARTER, S + "designer_group"], [S + "computing_power_sold"],
      cart(S_QUARTER, S + "computing_power_sold", S + "designer_group", seriesType="bar", stack="normal", splitSort="total", showLegend=True, legendPosition="top",
           splitColorGroups=DESIGNER_COLOURS, xAxisType="time", xTimeFormat="auto", xName="Quarter", yName="H100 equivalents sold"),
      rules=[SALES_REPORTED], sorts=[(S_QUARTER, False)], limit=1000, dash=D_CHIPS, space=BUILD_OUT, table="fct_chip_sales")
chart("nvidia-revenue-per-unit-of-computing-power", "Nvidia revenue for each H100 equivalent of computing power it sold, since 2023",
      "Nvidia's revenue each quarter (its SEC filings) divided by the computing power of the Nvidia chips sold that quarter (Epoch AI). It fell from about $64,000 per H100 equivalent in mid 2023 to about $24,000 since 2025: newer chips such as Blackwell pack much more computing power for each dollar. "
      "Revenue includes gaming, networking and software, so the figure is higher than the price of AI computing power alone. The two sources are joined on the quarter in the semantic layer, through the AI build-out by quarter table." + SEC + CHIPS,
      [QUARTER], [CO + "nvidia_revenue", S + "nvidia_computing_power_sold"],
      cart(QUARTER, "revenue_per_h100e", seriesType="line", lineWidth=2.5, showLegend=False, m1Color=GOLD, m1Name="Revenue per H100 equivalent sold",
           xAxisType="time", xTimeFormat="auto", xName="Quarter", yName="US dollars per H100 equivalent"),
      rules=[SALES_REPORTED, (Q + "year", "greaterThanOrEqual", [2023])], sorts=[(QUARTER, False)], dash=D_CHIPS, space=BUILD_OUT, table="dim_quarters",
      calcs=[("revenue_per_h100e", "Revenue per H100 equivalent sold", "round(${fct_company_quarters.nvidia_revenue} / nullif(${fct_chip_sales.nvidia_computing_power_sold}, 0))", USD)])
chart("ai-computing-power-bought-by-owner", "AI computing power bought each quarter, by owner, since 2022",
      "The computing power of the AI chips each company bought each quarter, stacked. Alphabet bought the most, mainly its own TPUs, followed by Microsoft. \"Everyone else\" is every owner Epoch does not name, such as smaller cloud companies, AI labs and governments; owners in China are counted together." + CHIPS,
      [P_QUARTER, P + "owner"], [P + "computing_power_bought"],
      cart(P_QUARTER, P + "computing_power_bought", P + "owner", seriesType="bar", stack="normal", splitSort="total", showLegend=True, legendPosition="top",
           splitColorGroups=OWNER_COLOURS, xAxisType="time", xTimeFormat="auto", xName="Quarter", yName="H100 equivalents bought"),
      rules=[BOUGHT_REPORTED], sorts=[(P_QUARTER, False)], limit=1000, dash=D_CHIPS, space=BUILD_OUT, table="fct_chip_purchases")
chart("capital-spending-per-unit-of-computing-power", "Capital spending for each H100 equivalent of AI chips bought, 2022 to 2025",
      "Each cloud company's capital spending from 2022 to 2025 (SEC filings) divided by the computing power of the AI chips it bought in the same years (Epoch AI). Alphabet got about one H100 equivalent for every $41,000 it spent, partly because it designs its own TPUs. Amazon's figure, about $136,000, is highest because its capital spending also pays for warehouses and delivery. "
      "CoreWeave's is lowest because it leases much of its equipment, which does not count as capital spending. The two sources are joined in the semantic layer: each quarter's chip purchases join the owner's spending that quarter." + SEC + CHIPS,
      [P + "owner"], [CO + "total_capital_spending", P + "computing_power_bought"],
      cart(P + "owner", "capital_spending_per_h100e", seriesType="bar", orientation="horizontal", showDataLabels=True, showLegend=False, m1Color=BLUE,
           m1Name="Capital spending per H100 equivalent bought", xName="", yName="US dollars per H100 equivalent"),
      rules=[(P + "is_cloud_company", "equals", [True]), (P + "year", "inBetween", [2022, 2025])], sorts=[("capital_spending_per_h100e", False)], limit=20,
      dash=D_CHIPS, space=BUILD_OUT, table="fct_chip_purchases",
      calcs=[("capital_spending_per_h100e", "Capital spending per H100 equivalent bought", "round(${fct_company_quarters.total_capital_spending} / nullif(${fct_chip_purchases.computing_power_bought}, 0))", USD)])
chart("data-centre-power-built-and-planned", "Power of the largest AI data centres, built and planned, 2023 to 2028",
      "The power drawn by the largest AI data centres at the end of each quarter, stacked by owner, with the plans Epoch AI has found to the end of 2028. It rose from under 1 GW at the start of 2024 to about 23 GW now, and the plans add up to about 50 GW by the end of 2028, led by Oracle (which builds OpenAI's Stargate sites), Meta and Alphabet. The seven owners with the most power are shown on their own and the rest are grouped as \"Everyone else\"." + CENTRES,
      [DQ_QUARTER, DQ + "owner_group"], [DQ + "total_data_centre_power_mw"],
      cart(DQ_QUARTER, DQ + "total_data_centre_power_mw", DQ + "owner_group", seriesType="bar", stack="normal", splitSort="total", showLegend=True, legendPosition="top",
           splitColorGroups=OWNER_COLOURS, xAxisType="time", xTimeFormat="auto", xName="Quarter", yName="Power (MW)"),
      rules=[(DQ + "year", "inBetween", [2023, 2028])], sorts=[(DQ_QUARTER, False)], limit=5000, dash=D_CHIPS, space=BUILD_OUT, table="fct_data_centre_quarters")
chart("data-centre-power-by-us-state", "Power of the largest AI data centres in the US, by state, this quarter",
      "The power drawn by the largest AI data centres in each US state at the end of this quarter. Texas leads, with OpenAI's Stargate site in Abilene among others. Tennessee is second because of xAI's two Colossus data centres in Memphis. A few addresses do not give a state." + CENTRES,
      [DQ + "us_state"], [DQ + "total_data_centre_power_mw"],
      cart(DQ + "us_state", DQ + "total_data_centre_power_mw", seriesType="bar", orientation="horizontal", showDataLabels=True, showLegend=False, m1Color=GOLD,
           m1Name="Power (MW)", xName="", yName="Power (MW)"),
      rules=[(DQ + "is_current_quarter", "equals", [True]), (DQ + "country", "equals", ["United States"])], sorts=[(DQ + "total_data_centre_power_mw", True)], limit=20,
      dash=D_CHIPS, space=BUILD_OUT, table="fct_data_centre_quarters")
centre_columns = [DQ + "data_centre", DQ + "owner", DQ + "users", DQ + "us_state", DQ + "country", DQ + "construction_status"]
centre_metrics = [DQ + "total_data_centre_power_mw", DQ + "data_centre_computing_power", DQ + "data_centre_capital_cost"]
centre_names = {DQ + "data_centre": "Data centre", DQ + "owner": "Owner", DQ + "users": "Used by", DQ + "us_state": "US state", DQ + "country": "Country",
                DQ + "construction_status": "Latest building work", DQ + "total_data_centre_power_mw": "Power (MW)",
                DQ + "data_centre_computing_power": "H100 equivalents", DQ + "data_centre_capital_cost": "Capital cost so far"}
chart("largest-ai-data-centres", "The 20 largest AI data centres this quarter",
      "The largest AI data centres by the power they draw at the end of this quarter, with owner, the companies using them, where they are, Epoch AI's latest note on building work, computing power and Epoch's estimate of what each has cost so far in 2025 dollars. xAI's Colossus 2 in Memphis is the largest." + CENTRES,
      centre_columns, centre_metrics,
      {"type": "table", "config": {"columns": {f: {"name": n, "visible": True} for f, n in centre_names.items()}, "hideRowNumbers": True,
                                   "showColumnCalculation": False, "showResultsTotal": False, "showTableNames": False}},
      rules=[(DQ + "is_current_quarter", "equals", [True])], sorts=[(DQ + "total_data_centre_power_mw", True)], limit=20,
      dash=D_CHIPS, space=BUILD_OUT, table="fct_data_centre_quarters")

# ---------- Electricity: EIA sales by state, joined to Epoch AI's data centres on the state ----------
E = "fct_electricity_sales_"
E_YEAR = E + "month_year"
BUSINESS, WHOLE_YEARS = (E + "sector", "equals", ["commercial"]), (E + "is_in_whole_year", "equals", [True])
LATEST_YEAR = (E + "is_in_latest_whole_year", "equals", [True])
EIA = (" From the US Energy Information Administration's monthly survey of electricity sales (form EIA-861M), public domain. Data centres buy electricity as businesses (EIA's commercial sector), together with offices and shops,"
       " so growth there well beyond the rest of the US is mostly data centres. Some large data centres buy as industrial customers or straight from a power plant and do not show here. Whole calendar years only; the newest months are preliminary.")
STATE_COLOURS = f"Virginia=virginia={GREEN}; Oregon=oregon={TEAL}; Texas=texas={GOLD}; Ohio=ohio={BLUE}; Rest of the US=rest={GREY}"

chart("virginia-business-electricity-headline", "Electricity sold to Virginia's businesses, latest whole year",
      "Electricity sold to businesses in Virginia in the latest whole year, against 2019. Northern Virginia has the largest cluster of data centres in the world, and business electricity there grew about six times as fast as in the US as a whole. The line goes back to 2010." + EIA,
      [E_YEAR], [E + "total_electricity_sold", E + "electricity_sold_2019_baseline"],
      headline(E + "total_electricity_sold", E_YEAR, "Electricity sold to Virginia's businesses, {fct_electricity_sales_month_year}", "on 2019", color=GREEN,
               compare=E + "electricity_sold_2019_baseline", comparisonSource="field", comparisonDecimals=0),
      rules=[BUSINESS, WHOLE_YEARS, (E + "us_state", "equals", ["Virginia"])], sorts=[(E_YEAR, False)], dash=D_CHIPS, space=BUILD_OUT, table="fct_electricity_sales")
chart("us-business-electricity-headline", "Electricity sold to US businesses, latest whole year",
      "Electricity sold to businesses in all 50 states and DC in the latest whole year, against 2019. The line goes back to 2010." + EIA,
      [E_YEAR], [E + "total_electricity_sold", E + "electricity_sold_2019_baseline"],
      headline(E + "total_electricity_sold", E_YEAR, "Electricity sold to US businesses, {fct_electricity_sales_month_year}", "on 2019", color=GREY,
               compare=E + "electricity_sold_2019_baseline", comparisonSource="field", comparisonDecimals=0),
      rules=[BUSINESS, WHOLE_YEARS], sorts=[(E_YEAR, False)], dash=D_CHIPS, space=BUILD_OUT, table="fct_electricity_sales")
chart("business-electricity-data-centre-states-indexed", "Electricity sold to businesses in the data centre states against the rest of the US, since 2015 (2019 = 100)",
      "Electricity sold to businesses each year, with each state's 2019 figure as 100, so states of different sizes can be compared. Business use in the rest of the US was flat from 2015 to 2022 and is about 5% above 2019 now. "
      "In Oregon, where Google, Amazon and Meta run large data centres, it grew by about 80% and in Virginia by about 60%, most of it since 2021, while Texas and Ohio grew by about a quarter. Each state's index is built in the semantic layer from its 2019 sales, so any group of states can be compared the same way." + EIA,
      [E_YEAR, E + "state_group"], [E + "electricity_index_2019"],
      cart(E_YEAR, E + "electricity_index_2019", E + "state_group", seriesType="line", lineWidth=2.5, showLegend=True, legendPosition="top",
           splitColorGroups=STATE_COLOURS, xAxisType="time", xTimeFormat="auto", xName="Year", yName="Electricity sold to businesses (2019 = 100)", yMin="80"),
      rules=[BUSINESS, WHOLE_YEARS, (E + "year", "greaterThanOrEqual", [2015])], sorts=[(E_YEAR, False)], limit=1000, dash=D_CHIPS, space=BUILD_OUT, table="fct_electricity_sales")
chart("business-electricity-added-by-state", "Where business electricity grew most, 2019 to the latest whole year",
      "Electricity sold to businesses in the latest whole year minus 2019, by state, for the 12 states that added the most. Texas and Virginia each added about 33 terawatt hours, together almost half of the growth in the whole country, "
      "and a terawatt hour is about what 90,000 US homes use in a year. Oregon, Ohio, Georgia, Arizona and Oklahoma follow, all states where large data centres have opened." + EIA,
      [E + "us_state"], [E + "electricity_added_since_2019"],
      cart(E + "us_state", "twh_added", seriesType="bar", orientation="horizontal", showDataLabels=True, showLegend=False, m1Color=GREEN,
           m1Name="Terawatt hours added since 2019", xName="", yName="Terawatt hours added since 2019"),
      rules=[BUSINESS, LATEST_YEAR], sorts=[(E + "electricity_added_since_2019", True)], limit=12, dash=D_CHIPS, space=BUILD_OUT, table="fct_electricity_sales",
      calcs=[("twh_added", "Terawatt hours added since 2019", "round(${fct_electricity_sales.electricity_added_since_2019} / 1000000, 1)", {"type": "number", "round": 1})])
state_columns = {"dim_us_states_us_state": "US state", DQ + "total_data_centre_power_mw": "Power in the largest AI data centres now (MW)",
                 E + "electricity_added_since_2019": "Business electricity added since 2019", E + "electricity_growth_since_2019": "Growth since 2019"}
chart("ai-data-centres-and-business-electricity-by-state", "Largest AI data centres and the growth in business electricity, by state",
      "For each US state with one of the largest AI data centres Epoch AI tracks: the power those data centres draw now, beside the electricity sold to businesses in the latest whole year against 2019. "
      "Texas, Ohio and Virginia have both. Tennessee and Mississippi do not, so their data centres' electricity is counted elsewhere: xAI's Colossus sites near Memphis have run partly on their own gas turbines, and some large data centres buy as industrial customers. "
      "The two sources are joined on the state in the semantic layer, through the US states table." + CENTRES + EIA,
      list(state_columns)[:1], list(state_columns)[1:],
      {"type": "table", "config": {"columns": {f: {"name": n, "visible": True} for f, n in state_columns.items()}, "hideRowNumbers": True,
                                   "showColumnCalculation": False, "showResultsTotal": False, "showTableNames": False}},
      rules=[(DQ + "is_current_quarter", "equals", [True]), BUSINESS, LATEST_YEAR], sorts=[(DQ + "total_data_centre_power_mw", True)], limit=20,
      dash=D_CHIPS, space=BUILD_OUT, table="dim_us_states")

# ---------- Who earns from the AI build-out: AI labs (Epoch AI), TSMC and Taiwan's server makers, TOP500 ----------
D_MONEY = "who-earns-from-the-ai-build-out"
LR, LF, TW, T5 = "fct_ai_lab_revenue_", "fct_ai_lab_funding_", "fct_taiwan_monthly_revenue_", "fct_top500_systems_"
LABS = (" From Epoch AI's Data on AI companies (CC BY 4.0). Most figures are annualised run rates (a month's revenue times twelve) reported by the press, not audited accounts;"
        " Epoch gives each a confidence level (Confident, Likely or Uncertain), shown in the table.")
TAIWAN = (" From the Taiwan Stock Exchange's monthly revenue summary of listed companies (Open Government Data License, version 1.0). Taiwanese companies report revenue every month,"
          " so they are the earliest hard figures on AI demand. US dollars use each month's average Federal Reserve H.10 rate.")
TOP = (" From the TOP500 lists of the world's fastest public supercomputers (TOP500.org, no open licence stated, cited on every chart), June and November since 2012."
       " Computing power is the LINPACK benchmark speed in petaflops. Accelerators are the GPUs or other co-processors next to the CPUs. The big AI companies' clusters are mostly not on the list.")
LAB_COLOURS = f"OpenAI=openai={INK}; Anthropic=anthropic=#d97757; xAI=xai={GREY}; Mistral AI=mistral={GOLD}; Moonshot AI=moonshot={PURPLE}; Z.ai (Zhipu)=z.ai={BLUE}; DeepSeek=deepseek={TEAL}; Cohere=cohere={GREEN}; MiniMax=minimax={RED}"
TAIWAN_COLOURS = f"TSMC=tsmc={GREEN}; Foxconn (Hon Hai)=foxconn={BLUE}; Quanta=quanta={GOLD}; Wistron=wistron={PURPLE}; Wiwynn=wiwynn={TEAL}; ASE=ase={GREY}"
ACCELERATOR_COLOURS = f"Nvidia=nvidia={GREEN}; AMD=amd={RED}; Intel=intel={BLUE}; Other accelerators=other={GOLD}; No accelerator=no accelerator=#c8cdd3"
TOP_COUNTRY_COLOURS = f"United States=united states={BLUE}; China=china={RED}; Japan=japan={GOLD}; Germany=germany={INK}; France=france={PURPLE}; Italy=italy={TEAL}; Rest of the world=rest=#c8cdd3"
RUN_RATE = (LR + "is_whole_company_run_rate", "equals", [True])

for lab, colour in (("Anthropic", "#d97757"), ("OpenAI", INK)):
    chart(f"{lab.lower()}-run-rate-headline", f"{lab}'s annualised revenue, latest report",
          f"{lab}'s latest annualised revenue (a month's revenue times twelve) that Epoch AI has recorded, against the report before it. The line shows every report since 2023." + LABS,
          [LR + "observed_on_day"], [LR + "highest_run_rate"],
          headline(LR + "highest_run_rate", LR + "observed_on_day", f"{lab}, annualised revenue at {{fct_ai_lab_revenue_observed_on_day}}", "on the report before", color=colour),
          rules=[RUN_RATE, (LR + "company", "equals", [lab]), (LR + "year", "greaterThanOrEqual", [2023])], sorts=[(LR + "observed_on_day", False)],
          dash=D_MONEY, space=BUILD_OUT, table="fct_ai_lab_revenue")
chart("ai-lab-run-rates", "Annualised revenue of the AI labs, as reported, since 2023",
      "Each dot is one annualised revenue figure reported for a lab, on the date it describes. Reports come at irregular dates, so they are shown as dots, not a line. Anthropic went from about $1bn at the end of 2024 to $81bn in October 2026, a figure from its own filing to list its shares. OpenAI went from $5.5bn to a reported $50bn in September 2026. Every other lab is still below $2bn." + LABS,
      [LR + "observed_on_day", LR + "company"], [LR + "highest_run_rate"],
      cart(LR + "observed_on_day", LR + "highest_run_rate", LR + "company", seriesType="scatter", showLegend=True, legendPosition="top",
           splitColorGroups=LAB_COLOURS, xAxisType="time", xTimeFormat="{MMM} {yyyy}", xName="Date of the figure", yName="Annualised revenue (US dollars)"),
      rules=[RUN_RATE, (LR + "year", "greaterThanOrEqual", [2023])], sorts=[(LR + "observed_on_day", False)], limit=1000,
      dash=D_MONEY, space=BUILD_OUT, table="fct_ai_lab_revenue")
lab_columns = {LR + "company": "AI lab", LR + "observed_on_day": "Date of the figure", LR + "revenue_kind": "Kind of figure", LR + "confidence": "Epoch's confidence",
               LR + "source_type": "Source", LR + "highest_run_rate": "Annualised revenue"}
chart("ai-lab-latest-revenue", "The latest reported revenue of each AI lab, with Epoch AI's confidence",
      "Each lab's newest annualised revenue figure, what kind of figure it is, how confident Epoch AI is in it and whether it came from the company or the press. Anthropic's $81bn comes from the company itself and Epoch is confident in it; OpenAI's $50bn is a media report Epoch rates as likely." + LABS,
      [LR + "company", LR + "observed_on_day", LR + "revenue_kind", LR + "confidence", LR + "source_type"], [LR + "highest_run_rate"],
      {"type": "table", "config": {"columns": {f: {"name": n, "visible": True} for f, n in lab_columns.items()}, "hideRowNumbers": True,
                                   "showColumnCalculation": False, "showResultsTotal": False, "showTableNames": False}},
      rules=[(LR + "is_latest_run_rate", "equals", [True])], sorts=[(LR + "highest_run_rate", True)], limit=20,
      dash=D_MONEY, space=BUILD_OUT, table="fct_ai_lab_revenue")
chart("ai-lab-equity-raised-by-year", "Equity the AI labs raised each year, since 2019",
      "The equity raised in closed funding rounds each year, stacked by lab. The labs raised more in 2026 than in every earlier year together: about $200bn for Anthropic, including about $92bn when it listed its shares in November, and $137bn for OpenAI. From Epoch AI's Data on AI companies (CC BY 4.0), from company announcements and press reports, each with Epoch's confidence level.",
      [LF + "closed_on_year", LF + "company"], [LF + "total_equity_raised"],
      cart(LF + "closed_on_year", LF + "total_equity_raised", LF + "company", seriesType="bar", stack="normal", splitSort="total", showLegend=True, legendPosition="top",
           splitColorGroups=LAB_COLOURS, xAxisType="category", xName="Year", yName="Equity raised (US dollars)"),
      rules=[(LF + "is_closed", "equals", [True]), (LF + "year", "greaterThanOrEqual", [2019])], sorts=[(LF + "closed_on_year", False)], limit=1000,
      dash=D_MONEY, space=BUILD_OUT, table="fct_ai_lab_funding")

chart("tsmc-revenue-headline", "TSMC's revenue, latest month",
      "TSMC's revenue in the newest month it has reported, in US dollars, against the same month a year before. TSMC makes almost every advanced AI chip, including Nvidia's, AMD's, Google's TPUs and Amazon's Trainium. The line goes back to 2019." + TAIWAN,
      [TW + "month_month"], [TW + "tsmc_revenue_usd", TW + "total_revenue_usd_year_before"],
      headline(TW + "tsmc_revenue_usd", TW + "month_month", "TSMC revenue, {fct_taiwan_monthly_revenue_month_month}", "on a year before", color=GREEN,
               compare=TW + "total_revenue_usd_year_before", comparisonSource="field"),
      rules=[(TW + "company", "equals", ["TSMC"]), (TW + "year", "greaterThanOrEqual", [2019])], sorts=[(TW + "month_month", False)],
      dash=D_MONEY, space=BUILD_OUT, table="fct_taiwan_monthly_revenue")
chart("tsmc-against-nvidia-and-cloud-spending", "TSMC's revenue against Nvidia's revenue and the cloud companies' capital spending, each quarter since 2019",
      "Three steps of the AI supply chain joined on the calendar quarter: what the six cloud companies paid for buildings and equipment (SEC filings), what Nvidia sold (SEC filings) and what TSMC, which makes Nvidia's chips, earned (Taiwan Stock Exchange). TSMC earned $46.7bn in the third quarter of 2026, up from $33.0bn a year before. Nvidia's revenue was more than twice TSMC's by 2026, and the cloud companies' spending more than four times."
      " The chart ends at the latest quarter all three have published." + JOINS + SEC + TAIWAN,
      [QUARTER], [CO + "cloud_capital_spending", CO + "nvidia_revenue", TW + "tsmc_revenue_usd"],
      cart(QUARTER, [CO + "cloud_capital_spending", CO + "nvidia_revenue", TW + "tsmc_revenue_usd"], seriesType="line", lineWidth=2.5, showLegend=True, legendPosition="top",
           xAxisType="time", xTimeFormat="{MMM} {yyyy}", xName="Quarter", yName="US dollars a quarter",
           m1Name="Cloud company capital spending", m2Name="Nvidia revenue", m3Name="TSMC revenue", m1Color=BLUE, m2Color=GOLD, m3Color=GREEN),
      rules=[(Q + "year", "greaterThanOrEqual", [2019]), REPORTED, (TW + "is_in_whole_quarter", "equals", [True]), (CO + "nvidia_revenue", "notNull", [], "metric")],
      sorts=[(QUARTER, False)], dash=D_MONEY, space=BUILD_OUT, table="dim_quarters")
chart("taiwan-ai-suppliers-by-month", "Monthly revenue of TSMC and Taiwan's AI server makers, since 2019",
      "Revenue each month in US dollars for TSMC, the contract manufacturers that build most AI servers (Foxconn, Quanta, Wistron and Wiwynn) and the chip packager ASE. The server makers grew fastest: Wiwynn's revenue in 2025 was nearly six times its 2019 level, Quanta's doubled and Wistron's grew two and a half times between 2023 and 2025. The scale is logarithmic, so equal steps up mean equal growth."
      " Foxconn, Quanta and Wistron also make iPhones, laptops and other electronics, so not all of their revenue is AI; Wiwynn makes almost nothing but data centre servers." + TAIWAN,
      [TW + "month_month", TW + "company"], [TW + "total_revenue_usd"],
      cart(TW + "month_month", TW + "total_revenue_usd", TW + "company", seriesType="line", lineWidth=2, showLegend=True, legendPosition="top",
           splitColorGroups=TAIWAN_COLOURS, xAxisType="time", xTimeFormat="{MMM} {yyyy}", xName="Month", yName="Revenue (US dollars)", yAxisType="log"),
      rules=[(TW + "year", "greaterThanOrEqual", [2019])], sorts=[(TW + "month_month", False)], limit=2000,
      dash=D_MONEY, space=BUILD_OUT, table="fct_taiwan_monthly_revenue")

chart("top500-accelerated-share-headline", "Share of TOP500 computing power with accelerators, latest list",
      "The computing power of the supercomputers that have GPUs or other accelerators, as a share of the whole TOP500 list, against the list before. The line goes back to June 2012." + TOP,
      [T5 + "list_date_month"], [T5 + "accelerated_share_points"],
      headline(T5 + "accelerated_share_points", T5 + "list_date_month", "Share with accelerators, {fct_top500_systems_list_date_month}", "points on the list before", fmt="raw", color=GREEN,
               valueSuffix="%"),
      sorts=[(T5 + "list_date_month", False)], dash=D_MONEY, space=BUILD_OUT, table="fct_top500_systems")
chart("top500-computing-power-by-accelerator", "TOP500 computing power by accelerator maker, each list since 2012",
      "The combined speed of the 500 fastest public supercomputers on each list, stacked by the maker of their accelerators. Accelerators ran about a quarter of the list's computing power in 2012 and about four fifths by 2024. AMD caught up with Nvidia from 2022 as its chips went into the largest US systems; on the November 2026 list Nvidia has 44% and AMD 29%." + TOP,
      [T5 + "list_date_month", T5 + "accelerator_maker"], [T5 + "total_computing_power"],
      cart(T5 + "list_date_month", T5 + "total_computing_power", T5 + "accelerator_maker", seriesType="bar", stack="normal", splitSort="total", showLegend=True, legendPosition="top",
           splitColorGroups=ACCELERATOR_COLOURS, xAxisType="time", xTimeFormat="{MMM} {yyyy}", xName="List", yName="Computing power (petaflops)"),
      sorts=[(T5 + "list_date_month", False)], limit=1000, dash=D_MONEY, space=BUILD_OUT, table="fct_top500_systems")
chart("top500-computing-power-by-country", "TOP500 computing power by country, each list since 2012",
      "The combined speed of the 500 fastest public supercomputers on each list, stacked by country. The United States holds the most computing power, about 7,400 petaflops of nearly 20,000 in November 2026. China has the number one system, LineShine, but lists only 18 systems, down from 173 in 2021, since Chinese sites stopped submitting most of their systems." + TOP,
      [T5 + "list_date_month", T5 + "country_group"], [T5 + "total_computing_power"],
      cart(T5 + "list_date_month", T5 + "total_computing_power", T5 + "country_group", seriesType="bar", stack="normal", splitSort="total", showLegend=True, legendPosition="top",
           splitColorGroups=TOP_COUNTRY_COLOURS, xAxisType="time", xTimeFormat="{MMM} {yyyy}", xName="List", yName="Computing power (petaflops)"),
      sorts=[(T5 + "list_date_month", False)], limit=1000, dash=D_MONEY, space=BUILD_OUT, table="fct_top500_systems")
top_columns = {T5 + "rank": "Rank", T5 + "name": "System", T5 + "site": "Site", T5 + "country": "Country", T5 + "manufacturer": "Built by",
               T5 + "accelerator": "Accelerator", T5 + "total_computing_power": "Computing power (petaflops)", T5 + "total_power_mw": "Power (MW)"}
chart("top500-top-ten", "The ten fastest public supercomputers, latest list",
      "The top ten of the newest TOP500 list, with where they are, who built them, their accelerators, their speed on the LINPACK benchmark and the power they drew running it. Eight of the ten use GPU accelerators from AMD, Nvidia or Intel. LineShine, the new number one in China, and Japan's Fugaku list none." + TOP,
      [T5 + "rank", T5 + "name", T5 + "site", T5 + "country", T5 + "manufacturer", T5 + "accelerator"], [T5 + "total_computing_power", T5 + "total_power_mw"],
      {"type": "table", "config": {"columns": {f: {"name": n, "visible": True} for f, n in top_columns.items()}, "hideRowNumbers": True,
                                   "showColumnCalculation": False, "showResultsTotal": False, "showTableNames": False}},
      rules=[(T5 + "is_latest_list", "equals", [True]), (T5 + "is_top_ten", "equals", [True])], sorts=[(T5 + "rank", False)], limit=10,
      dash=D_MONEY, space=BUILD_OUT, table="fct_top500_systems")

# ---------- Dashboards ----------
LINKS = "[The AI build-out](../the-ai-build-out/view) · [AI chips and data centres](../ai-chips-and-data-centres/view) · [Who earns from the AI build-out](../who-earns-from-the-ai-build-out/view) · [AI hardware coming into the US](../ai-hardware-coming-into-the-us/view) · [About the data](../about-the-data/view)"

d = Dash()
d.md("AI hardware coming into the US",
     "The servers, chips, memory, storage and networking gear that fill AI data centres are mostly made abroad, so US import records show how fast the build-out is going and where the hardware comes from. "
     "This page uses the US Census Bureau's monthly trade figures from January 2013 for the products that make up AI hardware, by country of origin.\n\n"
     "Values are what importers declared at the border, in US dollars of the day. **Most AI chips arrive already inside servers or fitted to boards**, so look at servers and boards, not bare chips, to see AI spending.\n\n" + LINKS, 3)
d.row(5, ("ai-hardware-imports-headline", "AI hardware imported", 9), ("server-imports-headline", "Servers imported", 9),
      ("server-price-headline", "Value of one imported server", 9), ("duty-headline", "Duty owed", 9))
d.heading("How much is coming in?")
d.row(10, ("ai-hardware-imports-by-kind-by-month", "AI hardware imported each month by kind, since 2013", 36))
d.row(11, ("imports-by-product-latest-against-before", "By product, latest 12 months against the 12 before", 36))
d.heading("Where does it come from?")
d.row(11, ("where-ai-hardware-comes-from", "Where AI hardware comes from, latest 12 months", 14), ("country-shares-each-year", "Each country's share, each 12 months since 2014", 22))
d.row(9, ("where-servers-come-from-by-month", "Where servers come from, each month since 2013", 36))
d.heading("What does it cost?")
d.row(9, ("server-price-by-month", "Average value of an imported server, each month", 18), ("gpus-and-cpus-by-month", "Graphics chips and central processors, since July 2024", 18))
d.row(9, ("duty-by-month", "Import duty owed each month, by country", 22), ("chip-making-machines-by-country", "Where chip-making machines come from", 14))
d.save(D_IMPORTS, "AI hardware coming into the US",
       "How much AI hardware the US imports, what kind and from where: servers, chips, memory, storage, networking and chip-making machines, monthly from 2013. US Census Bureau trade figures, updated monthly.",
       IMPORTS, verified=True)


d = Dash()
d.md("The AI build-out",
     "Building AI takes money, buildings, power and hardware. This page joins four public sources on the calendar quarter to show each step: "
     "what the cloud companies spend (their SEC filings), what Nvidia sells (its SEC filings), what is being built in the US (Census construction spending), "
     "what hardware arrives (Census trade figures) and where the large AI clusters are (Epoch AI).\n\n"
     "**Capital spending covers more than AI.** It is everything the companies pay for buildings and equipment. But since 2023 most of the growth has been data centres.\n\n" + LINKS, 3)
d.row(5, ("cloud-capital-spending-headline", "Cloud company capital spending", 9), ("data-centre-construction-headline", "Data centre construction, yearly rate", 9),
      ("nvidia-revenue-headline", "Nvidia revenue", 9), ("server-imports-quarter-headline", "Servers imported", 9))
d.row(10, ("four-measures-of-the-ai-build-out", "Money, buildings and hardware for AI, each quarter", 36))
d.heading("Who is spending?")
d.row(10, ("cloud-capital-spending-by-company", "Capital spending by company, each quarter", 20), ("capital-spending-share-of-revenue", "Capital spending as a share of revenue", 16))
d.heading("What is being built?")
d.row(10, ("construction-for-ai-by-month", "Data centres, power, chip factories and offices, each month", 36))
d.heading("Where is the computing power?")
d.row(10, ("capital-spending-and-computing-power-by-company", "Capital spending and AI computing power brought online, by company", 36))
d.row(10, ("largest-ai-cluster-owners", "Who owns the most AI computing power", 16), ("ai-computing-power-coming-online-by-country", "AI computing power coming online each year", 20))
d.row(10, ("largest-ai-clusters", "The 20 largest AI clusters", 36))
d.save(D_BUILD_OUT, "The AI build-out",
       "Money, buildings, hardware and computing power for AI, joined by quarter: cloud company capital spending and Nvidia revenue (SEC), US data centre, power and chip factory construction (Census), server imports (Census) and the world's large AI clusters (Epoch AI).",
       BUILD_OUT, verified=True)

d = Dash()
d.md("AI chips and data centres",
     "How much AI computing power is being made, who buys it and where it goes. Epoch AI estimates the AI chips sold each quarter by designer and who bought them, and tracks the world's largest AI data centres from satellite images, permits and company statements, with their plans to 2030. "
     "This page joins those estimates to the companies' SEC filings in the semantic layer, on the quarter and the company, and to the electricity sold in each US state (EIA), on the state.\n\n"
     "**Computing power is in H100 equivalents**, the number of Nvidia H100 chips that would match it, so chips of different kinds and ages can be added up. **These are estimates**: Epoch gives a range for each, and the newest quarter is still being counted.\n\n" + LINKS, 3)
d.row(5, ("computing-power-sold-headline", "AI computing power sold", 18), ("data-centre-power-headline", "Power of the largest AI data centres", 18))
d.heading("How much AI computing power is being made?")
d.row(10, ("ai-computing-power-sold-by-kind", "AI computing power sold each quarter, by kind of chip", 22), ("nvidia-revenue-per-unit-of-computing-power", "Nvidia revenue per H100 equivalent sold", 14))
d.heading("Who is buying it?")
d.row(10, ("ai-computing-power-bought-by-owner", "AI computing power bought each quarter, by owner", 22), ("capital-spending-per-unit-of-computing-power", "Capital spending per H100 equivalent bought", 14))
d.heading("Where does it go?")
d.app("data-centre-timelapse", "Data centre timelapse", 18)
d.row(10, ("data-centre-power-built-and-planned", "Power of the largest AI data centres, built and planned", 36))
d.row(10, ("data-centre-power-by-us-state", "By US state, this quarter", 12), ("largest-ai-data-centres", "The 20 largest AI data centres", 24))
d.heading("Are they using more electricity?")
d.row(5, ("virginia-business-electricity-headline", "Electricity sold to Virginia's businesses", 18), ("us-business-electricity-headline", "Electricity sold to US businesses", 18))
d.row(10, ("business-electricity-data-centre-states-indexed", "Business electricity in the data centre states, 2019 = 100", 22), ("business-electricity-added-by-state", "Where business electricity grew most since 2019", 14))
d.row(9, ("ai-data-centres-and-business-electricity-by-state", "Largest AI data centres and business electricity, by state", 36))
d.save(D_CHIPS, "AI chips and data centres",
       "How much AI computing power is sold each quarter, by whom and to whom, the world's largest AI data centres with their plans to 2030, and the electricity sold to businesses in the states where they are: Epoch AI, joined to company SEC filings on the quarter and the company and to EIA electricity sales on the state.",
       BUILD_OUT, verified=True)

d = Dash()
d.md("Who earns from the AI build-out?",
     "The cloud companies are spending hundreds of billions of dollars a year on AI data centres. This page follows the money: to the AI labs that rent the computing power and sell AI to everyone else, "
     "to TSMC, which makes almost every AI chip, and to the Taiwanese companies that put the chips into servers. It ends with the world's fastest public supercomputers, where AI chips have taken over.\n\n"
     "**The AI labs' figures are mostly press reports.** Most of the labs are private, so their revenue comes from Epoch AI's record of what the companies and the press have said, each with Epoch's confidence level. "
     "**Taiwan's figures are hard numbers**: every listed company reports its revenue each month. TSMC and the cloud companies are joined to Nvidia on the calendar quarter in the semantic layer.\n\n" + LINKS, 3)
d.row(5, ("anthropic-run-rate-headline", "Anthropic, annualised revenue", 9), ("openai-run-rate-headline", "OpenAI, annualised revenue", 9),
      ("tsmc-revenue-headline", "TSMC revenue, latest month", 9), ("top500-accelerated-share-headline", "Supercomputer power with accelerators", 9))
d.heading("Follow the money, quarter by quarter")
d.app("follow-the-money", "Follow the money", 18)
d.heading("Are the AI labs earning it back?")
d.row(10, ("ai-lab-run-rates", "Annualised revenue of the AI labs, as reported", 22), ("ai-lab-latest-revenue", "Latest reported revenue, with Epoch's confidence", 14))
d.row(9, ("ai-lab-equity-raised-by-year", "Equity the AI labs raised each year", 36))
d.heading("Is TSMC keeping up?")
d.row(10, ("tsmc-against-nvidia-and-cloud-spending", "TSMC against Nvidia and cloud company spending, each quarter", 36))
d.row(10, ("taiwan-ai-suppliers-by-month", "TSMC and Taiwan's AI server makers, each month", 36))
d.heading("What do supercomputers run on?")
d.row(10, ("top500-computing-power-by-accelerator", "TOP500 computing power by accelerator maker", 18), ("top500-computing-power-by-country", "TOP500 computing power by country", 18))
d.row(8, ("top500-top-ten", "The ten fastest public supercomputers", 36))
d.save(D_MONEY, "Who earns from the AI build-out",
       "Where the AI money goes: the AI labs' reported revenue and funding (Epoch AI), TSMC and Taiwan's AI server makers month by month (Taiwan Stock Exchange) joined to Nvidia and the cloud companies on the quarter, and what the TOP500 supercomputers run on.",
       BUILD_OUT, verified=True)

d = Dash()
d.md("About this project",
     "**US Census Bureau, international trade.** US imports by month, ten digit product code and country of origin, from January 2013. A weekly job checks for a new month and reloads every month, because Census revises recent months. "
     "Source: US Census Bureau, USA Trade Online and the International Trade API. This product uses the Census Bureau Data API but is not endorsed or certified by the Census Bureau.\n\n"
     "**Which products count as AI hardware.** Chips (integrated circuits), servers and other computers, computer boards and parts, memory modules, disk drives and solid state storage, network switches and routers, and machines for making chips. "
     "Keyboards, scanners and parts for typewriters and cash registers, which share some of the same product headings, are left out. These products also go into phones, laptops and cars, so not every dollar is AI.\n\n"
     "**US Census Bureau, construction spending.** Money spent on private construction each month by kind of building, from January 1993, with data centres counted on their own from January 2014. Census revises recent months with each release, so the whole series is reloaded. "
     "Source: US Census Bureau, Construction Spending.\n\n"
     "**SEC filings.** Capital spending (cash paid for property and equipment) and revenue for Microsoft, Amazon, Alphabet, Meta, Oracle, CoreWeave, Nvidia, Broadcom and AMD, from their 10-Q and 10-K filings, through the SEC's EDGAR company facts API. "
     "Year-to-date figures are turned into quarters, and fiscal quarters are placed in the calendar quarter holding their midpoint.\n\n"
     "**Epoch AI, GPU clusters.** The world's large AI computing clusters, with owner, country, chips, computing power, power draw and estimated cost. Clusters in China are anonymised and rounded. "
     "Source: Epoch AI, GPU clusters dataset, licensed CC BY 4.0.\n\n"
     "**Epoch AI, AI chip sales and AI chip owners.** Estimates of the AI chips sold each calendar quarter from 2022 by designer and chip, and of who bought them, with a range for each. "
     "Source: Epoch AI, Data on AI chip sales and Data on AI chip owners, licensed CC BY 4.0.\n\n"
     "**Epoch AI, AI data centers.** About a hundred of the world's largest AI data centres, with owner, users, address and a dated timeline of power, computing power and cost, including plans to 2030. Each quarter carries the latest figures dated by its end. "
     "Source: Epoch AI, AI data centers, licensed CC BY 4.0.\n\n"
     "**US Energy Information Administration, electricity sales.** Electricity sold each month in every US state and DC, by sector (homes, businesses, industry and transport), with revenue, customers and average price, from January 2010, from form EIA-861M. EIA revises recent months, so the whole file is reloaded each month. "
     "Source: US Energy Information Administration, Form EIA-861M. Public domain.\n\n"
     "**Epoch AI, AI companies.** Revenue reports and funding rounds of the leading AI labs (OpenAI, Anthropic, xAI, Mistral AI, DeepSeek and others). Most revenue figures are annualised run rates from press reports, each with Epoch's confidence level and the kind of source. "
     "Source: Epoch AI, Data on AI companies, licensed CC BY 4.0.\n\n"
     "**Taiwan Stock Exchange, monthly revenue.** Revenue each month from January 2015 for TSMC, Foxconn (Hon Hai), Quanta, Wistron, Wiwynn and ASE, from the exchange's monthly revenue summary of listed companies. "
     "Source: Taiwan Stock Exchange, under Taiwan's Open Government Data License, version 1.0.\n\n"
     "**Federal Reserve, H.10 exchange rates.** New Taiwan dollars per US dollar each working day, averaged by month to put Taiwanese revenue in US dollars. Source: Board of Governors of the Federal Reserve System. Public domain.\n\n"
     "**TOP500.** The 500 fastest public supercomputers on each list from June 2012, with country, maker, accelerator, LINPACK speed and power. TOP500 states no open licence (Copyright TOP500.org) and gives the lists as free downloads; no open source covers the same systems. "
     "Source: TOP500.org.\n\n"
     "**How the sources join.** The joins are in the semantic layer. AI build-out by quarter joins company figures, construction, imports and clusters on the calendar quarter. Companies joins each company's quarters and the clusters it owns. AI computing clusters joins each cluster to its owner and the owner's spending that quarter, and AI chips bought joins each owner's purchases to its spending that quarter. AI build-out by quarter and Companies also join chip sales, chip purchases and data centres, and AI build-out by quarter joins electricity sales. US states joins electricity sales and the largest AI data centres on the state. AI build-out by quarter also joins Taiwan's monthly revenue, the AI labs' revenue reports and funding rounds, and the TOP500 lists on the quarter, and AI labs joins each lab's revenue reports and funding rounds. Lightdash keeps each source's totals right across the joins.\n\n" + LINKS, 9)
d.row(6, ("data-sources-and-loads", "Sources, licences and latest loads", 36))
d.save(D_ABOUT, "About the data", "Where each source comes from, its licence, how the sources join, which products count as AI hardware, which edition is loaded and when each was last loaded.", IMPORTS)
print(f"wrote {len(list((OUT / 'charts').glob('*.yml')))} charts and {len(list((OUT / 'dashboards').glob('*.yml')))} dashboards")
