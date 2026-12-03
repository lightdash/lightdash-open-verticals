"""Writes the charts, dashboards and spaces in this folder. Change this script, not the YAML files.

Run it with `uv run python lightdash/build_content.py`. The one chart it does not write is
`charts/data-sources-and-loads.yml`, the table on the About the data dashboard, which is kept by hand.
"""
import pathlib
import uuid

import yaml

OUT = pathlib.Path(__file__).resolve().parent
SHOPPER, RETAILER = "how-britain-shops-at-christmas", "inside-a-gift-retailers-peak-season"
D_SHOPPER, D_RETAILER, D_ABOUT = "how-britain-shops-at-christmas", "a-gift-retailers-peak-season", "about-the-data"
D_MOVES = "what-moves-christmas-shopping"
D_BUST = "when-shops-go-bust"
D_STREETS = "britains-high-streets"
# The one place that says which dashboards carry the verified badge: every story dashboard, not About the data.
VERIFIED = {D_SHOPPER, D_MOVES, D_STREETS, D_BUST, D_RETAILER}

RED, GREEN, GOLD, INK, GREY = "#c0392b", "#1e7b4f", "#d4a017", "#2c3e50", "#9aa5b1"
BLUE = "#5b84b1"  # bulk buyers: light enough for a dark data label to read on it
MONTHS = "January,February,March,April,May,June,July,August,September,October,November,December"
# The four years the shape-of-a-year chart compares. The last is the newest year with all twelve months published.
SHAPE_YEARS = [1990, 2005, 2015, 2025]
# The first of the years the "this year so far" chart shows.
RECENT_FROM = 2022
# One colour per year on that chart, oldest palest, the newest in red.
RECENT_COLOURS = "; ".join(f"{y}={y}={c}" for y, c in zip(range(RECENT_FROM, RECENT_FROM + 5), ["#d5dbe1", "#aab4bf", "#7f8c8d", "#2c3e50", "#c0392b"]))


def fid(seed): return str(uuid.uuid5(uuid.NAMESPACE_URL, "retail/" + seed))


def flt(slug, rules):
    if not rules: return {}
    out = []
    for i, rule in enumerate(rules):
        field, op, values = rule[0], rule[1], rule[2]
        out.append({"id": fid(f"{slug}/{i}"), "operator": op, "target": {"fieldId": field}, "values": values})
    return {"dimensions": {"and": out, "id": fid(slug)}}


def chart(slug, name, desc, table, dims, metrics, config, dash, space, rules=(), sorts=(), limit=500):
    doc = {
        "chartConfig": config, "contentType": "chart", "dashboardSlug": dash, "description": desc,
        "metricQuery": {"additionalMetrics": [], "customDimensions": [], "dimensions": dims, "exploreName": table,
                        "filters": flt(slug, rules), "limit": limit, "metricOverrides": {}, "metrics": metrics,
                        "sorts": [{"descending": d, "fieldId": f} for f, d in sorts], "tableCalculations": [],
                        "timezone": "project_timezone"},
        "name": name, "slug": slug, "spaceSlug": space, "tableConfig": {"columnOrder": dims + metrics},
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


def space(slug, name):
    (OUT / "spaces" / f"{slug}.space.yml").write_text(yaml.safe_dump({
        "access": {"groups": [], "inheritParentPermissions": True, "projectMemberAccessRole": None, "users": []},
        "contentType": "space", "slug": slug, "spaceName": name, "version": 1}))


class Dash:
    def __init__(self): self.tiles, self.y = [], 0
    def md(self, title, content, h): self.tiles.append({"h": h, "properties": {"content": content, "hideFrame": False, "title": title}, "tabSlug": None, "type": "markdown", "w": 36, "x": 0, "y": self.y}); self.y += h
    def app(self, slug, title, h): self.tiles.append({"h": h, "properties": {"appSlug": slug, "hideTitle": True, "title": title}, "tabSlug": None, "type": "data_app", "w": 36, "x": 0, "y": self.y}); self.y += h
    def heading(self, text): self.tiles.append({"h": 1, "properties": {"showDivider": False, "text": text}, "tabSlug": None, "type": "heading", "w": 36, "x": 0, "y": self.y}); self.y += 1
    def row(self, h, *charts):
        x = 0
        for slug, title, w in charts:
            name = yaml.safe_load((OUT / "charts" / f"{slug}.yml").read_text())["name"]
            self.tiles.append({"h": h, "properties": {"chartName": name, "chartSlug": slug, "hideTitle": False, "title": title}, "tabSlug": None, "tileSlug": slug, "type": "saved_chart", "w": w, "x": x, "y": self.y}); x += w
        self.y += h
    def save(self, slug, name, desc, space_slug):
        doc = {"config": {"isAddFilterDisabled": False, "isDateZoomDisabled": True}, "contentType": "dashboard", "description": desc,
               "filters": {"dimensions": [], "metrics": [], "tableCalculations": []}, "name": name, "slug": slug, "spaceSlug": space_slug,
               "tabs": [], "tiles": self.tiles, "verification": None, "version": 1}
        if slug in VERIFIED: doc["verified"] = True  # every upload re-applies the badge
        (OUT / "dashboards" / f"{slug}.yml").write_text(yaml.safe_dump(doc, sort_keys=True, allow_unicode=True, width=100))


for folder in ("charts", "dashboards", "spaces"): (OUT / folder).mkdir(exist_ok=True)
space(SHOPPER, "How Britain shops at Christmas")
space(RETAILER, "Inside a gift retailer's peak season")

# ---------- Dashboard 1: how Britain shops at Christmas (ONS) ----------
RS, R = "fct_retail_sales", "fct_retail_sales_"
IS, I = "fct_internet_sales", "fct_internet_sales_"
ALL = (R + "sector", "equals", ["All retailing"])
COMPLETE = (R + "is_complete_year", "equals", [True])
LATEST_YEAR = (R + "is_latest_complete_year", "equals", [True])
ONS = " Office for National Statistics figures for Great Britain, in pounds of the day and not seasonally adjusted."

chart("december-uplift-headline", "How much busier a December week is than a typical week",
      "How much more shops in Great Britain took in an average week of December than in a typical week of the same year, for the newest complete year. Petrol stations are left out. The comparison is with the year before, in percentage points, and the line runs from 1986. Black Friday was counted in December in 2019 and 2024 and in November in other years, so a change from or to one of those years is partly the calendar." + ONS,
      RS, [R + "year"], [R + "uplift_on_the_year_points"],
      headline(R + "uplift_on_the_year_points", R + "year", "A December week against a typical week, {fct_retail_sales_year}", "points on the year before", fmt="raw", color=RED),
      D_SHOPPER, SHOPPER, rules=[ALL, COMPLETE, (R + "month_name", "equals", ["December"])], sorts=[(R + "year", True)])
chart("november-uplift-headline", "How much busier a November week is than a typical week",
      "How much more shops in Great Britain took in an average week of November than in a typical week of the same year, for the newest complete year. Black Friday was counted in November in every recent year except 2019 and 2024, when it fell on 29 November and ONS counted it in December, so a change from or to one of those years is partly the calendar. The comparison is with the year before, in percentage points, and the line runs from 1986." + ONS,
      RS, [R + "year"], [R + "uplift_on_the_year_points"],
      headline(R + "uplift_on_the_year_points", R + "year", "A November week against a typical week, {fct_retail_sales_year}", "points on the year before", fmt="raw", color=GOLD),
      D_SHOPPER, SHOPPER, rules=[ALL, COMPLETE, (R + "month_name", "equals", ["November"])], sorts=[(R + "year", True)])
chart("weekly-sales-headline", "What shops take in an average week, latest month",
      "The value of an average week's retail sales in Great Britain in the newest month published, leaving out petrol stations. The comparison is with the month before, so expect a jump every November and December and a fall every January. The line runs from 1986." + ONS,
      RS, [R + "month_start_month"], [R + "average_weekly_sales"],
      headline(R + "average_weekly_sales", R + "month_start_month", "Average weekly sales, {fct_retail_sales_month_start_month}", "on the month before", color=INK),
      D_SHOPPER, SHOPPER, rules=[ALL], sorts=[(R + "month_start_month", True)], limit=1000)
chart("online-share-headline", "Share of retail sales made online, latest month",
      "The share of all retail sales in Great Britain that were made online in the newest month published. It peaks every November, around Black Friday. The comparison is with the month before, in percentage points, and the line runs from November 2006." + ONS,
      IS, [I + "month_start_month"], [I + "average_online_share_points"],
      headline(I + "average_online_share_points", I + "month_start_month", "Bought online, {fct_internet_sales_month_start_month}", "points on the month before", fmt="raw", color=GREEN),
      D_SHOPPER, SHOPPER, rules=[(I + "sector", "equals", ["All retailing"])], sorts=[(I + "month_start_month", True)], limit=1000)

chart("shape-of-the-year", "How a week in each month compares with a typical week, four years apart",
      f"Each line is one year: {', '.join(str(y) for y in SHAPE_YEARS[:-1])} and {SHAPE_YEARS[-1]}. A value of 1.2 means a week in that month took 20% more than a typical week of the same year. December still stands above every other month, but less than it used to, and November has risen to meet it. All retailing in Great Britain, leaving out petrol stations." + ONS,
      RS, [R + "month_name", R + "year"], [R + "week_against_the_year"],
      cart(R + "month_name", R + "week_against_the_year", R + "year", seriesType="line", lineWidth=2.5, showSymbols=True, showLegend=True, legendPosition="top",
           xCustomOrder=MONTHS, xName="Month", yName="Week against the year's average", yRange="tight", markLineType="custom", markLineValue="1", markLineLabel="A typical week",
           splitColorGroups=f"1990=1990={GREY}; 2005=2005=#7f8c8d; 2015=2015={GOLD}; 2025=2025={RED}"),
      D_SHOPPER, SHOPPER, rules=[ALL, (R + "year", "equals", SHAPE_YEARS)], sorts=[(R + "year", False)], limit=500)
chart("november-and-december-since-1986", "November is catching December up, each year since 1986",
      "How much more shops took in an average week of November and of December than in a typical week of the same year. In 1990 a December week was 35% busier than typical and a November week 6% busier. Black Friday discounts, which took hold in Britain from 2014, have moved Christmas shopping earlier. Black Friday usually falls in ONS's November reporting month, but in 2019 and 2024 it fell on 29 November and was counted in December, so those two years show a weaker November and a stronger December. All retailing in Great Britain, leaving out petrol stations. Complete years only." + ONS,
      RS, [R + "month_start_year", R + "month_name"], [R + "uplift_on_the_year"],
      cart(R + "month_start_year", R + "uplift_on_the_year", R + "month_name", seriesType="line", lineWidth=2.5, showLegend=True, legendPosition="top", xName="Year", xAxisType="time", xTimeFormat="{yyyy}",
           yName="Busier than a typical week", yRange="includeZero", splitColorGroups=f"December=december={RED}; November=november={GOLD}"),
      D_SHOPPER, SHOPPER, rules=[ALL, COMPLETE, (R + "month_name", "equals", ["November", "December"])], sorts=[(R + "month_start_year", False)], limit=500)
chart("december-uplift-by-sector", "Which kinds of shop depend on December most",
      "How much more each kind of shop took in an average week of December than in a typical week of the year, for the newest complete year. Bookshops, shoe shops and chemists lean on Christmas hardest. DIY and carpet shops are quieter than in a typical week. Shops in Great Britain." + ONS,
      RS, [R + "sector"], [R + "uplift_on_the_year"],
      cart(R + "sector", R + "uplift_on_the_year", seriesType="bar", orientation="horizontal", showDataLabels=True, showLegend=False, m1Color=RED, m1Name="December week against a typical week",
           xName="", yName="Busier than a typical week"),
      D_SHOPPER, SHOPPER, rules=[LATEST_YEAR, (R + "sector_level", "equals", ["detailed"]), (R + "month_name", "equals", ["December"])], sorts=[(R + "uplift_on_the_year", True)], limit=50)
chart("november-against-december-by-sector", "Where November now beats December, by kind of shop",
      "For each kind of shop, how much busier a week of November and a week of December were than a typical week, in the newest complete year. Electrical shops, computer and phone shops, and online retailers now take more in November, the Black Friday month, than in December. Shops in Great Britain." + ONS,
      RS, [R + "sector", R + "month_name"], [R + "uplift_on_the_year"],
      cart(R + "sector", R + "uplift_on_the_year", R + "month_name", seriesType="bar", orientation="horizontal", showLegend=True, legendPosition="top", xName="",
           yName="Busier than a typical week", splitColorGroups=f"December=december={RED}; November=november={GOLD}"),
      D_SHOPPER, SHOPPER, rules=[LATEST_YEAR, (R + "sector_level", "equals", ["detailed"]), (R + "month_name", "equals", ["November", "December"])],
      sorts=[(R + "sector", False)], limit=100)
chart("electrical-shops-november-and-december", "Electrical shops: Black Friday now rivals Christmas",
      "How much busier a week of November and a week of December were than a typical week of the same year, for shops selling electrical household appliances in Great Britain. Until 2014 December stood far above November. The two drew level in 2017, and November has been ahead in most years since. Black Friday usually falls in ONS's November reporting month, but in 2019 and 2024 it fell on 29 November and was counted in December, so those two years show a weaker November and a stronger December. Complete years only." + ONS,
      RS, [R + "month_start_year", R + "month_name"], [R + "uplift_on_the_year"],
      cart(R + "month_start_year", R + "uplift_on_the_year", R + "month_name", seriesType="line", lineWidth=2.5, showLegend=True, legendPosition="top", xName="Year", xAxisType="time", xTimeFormat="{yyyy}",
           yName="Busier than a typical week", yRange="includeZero", splitColorGroups=f"December=december={RED}; November=november={GOLD}"),
      D_SHOPPER, SHOPPER, rules=[(R + "sector", "equals", ["Electrical appliance shops"]), COMPLETE, (R + "month_name", "equals", ["November", "December"])],
      sorts=[(R + "month_start_year", False)], limit=500)
chart("this-year-so-far", f"Average weekly sales by month, each year since {RECENT_FROM}",
      f"The value of an average week's retail sales in Great Britain in each month, one line per year from {RECENT_FROM}. The newest year stops at the latest month published, so you can see how this year is running against the last few before the Christmas months arrive. Leaves out petrol stations. Prices have risen over these years, so later lines sit higher for that reason alone." + ONS,
      RS, [R + "month_name", R + "year"], [R + "average_weekly_sales"],
      cart(R + "month_name", R + "average_weekly_sales", R + "year", seriesType="line", lineWidth=2.5, showSymbols=True, showLegend=True, legendPosition="top",
           xCustomOrder=MONTHS, xName="Month", yName="Average weekly sales (pounds)", yRange="tight", splitColorGroups=RECENT_COLOURS),
      D_SHOPPER, SHOPPER, rules=[ALL, (R + "year", "greaterThanOrEqual", [RECENT_FROM])], sorts=[(R + "year", False)], limit=500)
chart("online-share-by-month", "Share of retail sales made online, each month since 2006",
      "The share of all retail sales in Great Britain made online. It climbed slowly to about a fifth by 2019, jumped during the 2020 and 2021 lockdowns, and settled above where it started. The spike each year is November, when Black Friday offers are mostly taken up online." + ONS,
      IS, [I + "month_start"], [I + "average_online_share"],
      cart(I + "month_start", I + "average_online_share", seriesType="area", areaOpacity=20, lineWidth=2, showLegend=False, m1Color=GREEN, m1Name="Bought online",
           xAxisType="time", xName="Month", yName="Share of sales made online", yRange="includeZero"),
      D_SHOPPER, SHOPPER, rules=[(I + "sector", "equals", ["All retailing"])], sorts=[(I + "month_start", False)], limit=1000)
chart("online-share-by-sector", "Share of sales made online by kind of shop, latest month",
      "The share of each kind of retailer's sales made online in the newest month published, in Great Britain. Online and mail order retailers have no shops, so nearly all their sales are online. Food shops sell the least online." + ONS,
      IS, [I + "sector"], [I + "average_online_share"],
      cart(I + "sector", I + "average_online_share", seriesType="bar", orientation="horizontal", showDataLabels=True, showLegend=False, m1Color=GREEN, m1Name="Bought online",
           xName="", yName="Share of sales made online"),
      D_SHOPPER, SHOPPER, rules=[(I + "is_latest_month", "equals", [True]), (I + "sector", "notEquals", ["All retailing"])], sorts=[(I + "average_online_share", True)], limit=20)

# ---------- Card spending around Christmas (Revolut via ONS) ----------
PK, P = "fct_christmas_peaks", "fct_christmas_peaks_"
REVOLUT = " Spending per Revolut account, as an average of the seven days ending on each day, compared with an average day in the October before. Revolut customers are younger and more urban than the UK as a whole. Source: Revolut, via the Office for National Statistics."

chart("shopping-black-friday-against-christmas", "Shopping: Black Friday week against the week before Christmas, each year",
      "The busiest day for card spending on shopping in Black Friday week (the seven days from Black Friday) and in the week before Christmas (18 to 24 December), against a normal October day. Until 2023 the week before Christmas was higher every year. In 2024 and 2025 Black Friday week edged ahead." + REVOLUT,
      PK, [P + "season_label"], [P + "highest_in_black_friday_week", P + "highest_in_christmas_week"],
      cart(P + "season_label", [P + "highest_in_black_friday_week", P + "highest_in_christmas_week"], seriesType="bar", showDataLabels=True, showLegend=True, legendPosition="top",
           m1Color=GOLD, m2Color=RED, m1Name="Black Friday week", m2Name="The week before Christmas", xAxisType="category", xName="Christmas", yName="Against a normal October day", yRange="tight"),
      D_SHOPPER, SHOPPER, rules=[(P + "series", "equals", ["Shopping"])], sorts=[(P + "season_label", False)], limit=20)

# ---------- Dashboard 2: inside a gift retailer's peak season (UCI, 2009 to 2011) ----------
DS, D = "fct_daily_sales", "fct_daily_sales_"
OR, O = "fct_orders", "fct_orders_"
OL, L = "fct_order_lines", "fct_order_lines_"
CU, C = "dim_customers", "dim_customers_"
RUN_UP = (D + "is_run_up", "equals", [True])
BOTH_YEARS = (D + "year", "equals", [2010, 2011])
WHO = " A real UK online giftware retailer, most of whose customers were other businesses. Data from 2009 to 2011, published by the UCI Machine Learning Repository."
YEAR_COLOURS = f"2010=2010={GREY}; 2011=2011={RED}"

chart("run-up-revenue-headline", "Revenue in the 14 weeks before Christmas 2011",
      "The value of products the retailer sold from 3 September to 9 December 2011, the 14 weeks before Christmas that the data covers in both years. The comparison is with the same weeks of 2010. Postage, fees and sales cancelled the same day are left out." + WHO,
      DS, [D + "year"], [D + "total_revenue"],
      headline(D + "total_revenue", D + "year", "Revenue, 3 September to 9 December {fct_daily_sales_year}", "on the same weeks of 2010", color=RED),
      D_RETAILER, RETAILER, rules=[RUN_UP, BOTH_YEARS], sorts=[(D + "year", True)])
chart("run-up-orders-headline", "Orders in the 14 weeks before Christmas 2011",
      "The number of orders the retailer took from 3 September to 9 December 2011, the 14 weeks before Christmas that the data covers in both years. The comparison is with the same weeks of 2010. Cancellations are left out." + WHO,
      DS, [D + "year"], [D + "total_orders"],
      headline(D + "total_orders", D + "year", "Orders, 3 September to 9 December {fct_daily_sales_year}", "on the same weeks of 2010", color=INK),
      D_RETAILER, RETAILER, rules=[RUN_UP, BOTH_YEARS], sorts=[(D + "year", True)])
chart("run-up-order-value-headline", "Typical order value in the 14 weeks before Christmas 2011",
      "The middle order by value from 3 September to 9 December 2011: half of orders were worth more and half were worth less. The comparison is with the same weeks of 2010. Orders are large because most customers were shops and other businesses buying stock." + WHO,
      OR, [O + "year"], [O + "median_order_value"],
      headline(O + "median_order_value", O + "year", "Typical order, 3 September to 9 December {fct_orders_year}", "on the same weeks of 2010", color=GOLD),
      D_RETAILER, RETAILER, rules=[(O + "is_run_up", "equals", [True]), (O + "year", "equals", [2010, 2011]), (O + "order_type", "equals", ["Sale"])], sorts=[(O + "year", True)])
chart("christmas-share-headline", "Christmas products as a share of revenue before Christmas 2011",
      "The share of revenue from 3 September to 9 December 2011 that came from products made for Christmas, such as paper chains, baubles and advent calendars. The comparison is with the same weeks of 2010, in percentage points. Most of what a gift retailer sells before Christmas is not Christmas-themed." + WHO,
      DS, [D + "year"], [D + "christmas_product_share_points"],
      headline(D + "christmas_product_share_points", D + "year", "Christmas products, 3 September to 9 December {fct_daily_sales_year}", "points on the same weeks of 2010", fmt="raw", color=GREEN),
      D_RETAILER, RETAILER, rules=[RUN_UP, BOTH_YEARS], sorts=[(D + "year", True)])

chart("run-up-revenue-by-week", "Weekly revenue in the run-up to Christmas, 2010 against 2011",
      "Revenue in each of the 14 weeks before Christmas, with 2010 and 2011 side by side. Week 1 starts on 3 September and week 14 ends on 9 December, where the 2011 data stops. Sales build from September and peak in mid November, about six weeks before Christmas, because the retailer's customers were shops stocking up ahead of their own busy weeks." + WHO,
      DS, [D + "run_up_week", D + "year_label"], [D + "total_revenue"],
      cart(D + "run_up_week", D + "total_revenue", D + "year_label", seriesType="line", lineWidth=2.5, showSymbols=True, showLegend=True, legendPosition="top",
           xName="Week of the run-up (week 14 ends on 9 December)", yName="Revenue", yRange="includeZero", splitColorGroups=YEAR_COLOURS),
      D_RETAILER, RETAILER, rules=[RUN_UP, BOTH_YEARS], sorts=[(D + "run_up_week", False)], limit=100)
chart("revenue-by-month", "Revenue by month, 2010 against 2011",
      "Revenue in each month of 2010 and 2011. November is the biggest month in both years, about twice an ordinary month, and September and October are well above the first half of the year. December 2011 holds only nine days, because the data stops on 9 December 2011." + WHO,
      DS, [D + "month_name", D + "year_label"], [D + "total_revenue"],
      cart(D + "month_name", D + "total_revenue", D + "year_label", seriesType="bar", showLegend=True, legendPosition="top", xCustomOrder=MONTHS, xName="Month", yName="Revenue",
           splitColorGroups=YEAR_COLOURS),
      D_RETAILER, RETAILER, rules=[BOTH_YEARS], sorts=[(D + "month_name", False)], limit=100)
chart("revenue-by-kind-of-customer", "Revenue by month and kind of customer, 2009 to 2011",
      "Monthly revenue split by kind of customer. A bulk buyer is a customer whose typical order is 200 items or more, which stands in for a business buying stock, because the retailer did not record who was a business. Sales with no customer id were made without an account. Runs from December 2009 to 9 December 2011." + WHO,
      DS, [D + "invoice_date_month", D + "customer_type"], [D + "total_revenue"],
      cart(D + "invoice_date_month", D + "total_revenue", D + "customer_type", seriesType="bar", stack="normal", showLegend=True, legendPosition="top", xAxisType="time",
           xTimeFormat="{MMM} {yyyy}", xName="Month", yName="Revenue",
           splitColorGroups=f"Bulk buyer=bulk={BLUE}; Smaller buyer=smaller={GOLD}; No customer id=no={GREY}"),
      D_RETAILER, RETAILER, sorts=[(D + "invoice_date_month", False)], limit=500)
chart("top-christmas-products", "The 15 best selling Christmas products of 2011",
      "The Christmas products that earned the most in 2011, up to 9 December. A Christmas product is one whose description names Christmas, advent, Santa, reindeer, snowmen, baubles and the like. Paper chain kits lead by a long way." + WHO,
      OL, [L + "description"], [L + "revenue"],
      cart(L + "description", L + "revenue", seriesType="bar", orientation="horizontal", showDataLabels=True, showLegend=False, m1Color=RED, m1Name="Revenue", xName="", yName="Revenue"),
      D_RETAILER, RETAILER, rules=[(L + "is_christmas_product", "equals", [True]), (L + "year", "equals", [2011]), (L + "is_sale", "equals", [True])],
      sorts=[(L + "revenue", True)], limit=15)
chart("christmas-product-revenue-by-month", "When Christmas products sell, 2010 against 2011",
      "Revenue from Christmas products in each month of 2010 and 2011. They start to sell in July and August, when shops place their first Christmas orders, and peak in November. December 2011 holds only nine days, because the data stops on 9 December 2011." + WHO,
      DS, [D + "month_name", D + "year_label"], [D + "total_christmas_product_revenue"],
      cart(D + "month_name", D + "total_christmas_product_revenue", D + "year_label", seriesType="bar", showLegend=True, legendPosition="top", xCustomOrder=MONTHS, xName="Month",
           yName="Christmas product revenue", splitColorGroups=YEAR_COLOURS),
      D_RETAILER, RETAILER, rules=[BOTH_YEARS], sorts=[(D + "month_name", False)], limit=100)
chart("order-size-by-time-of-year", "Typical order value by time of year and kind of customer, 2009 to 2011",
      "The middle order by value, for orders placed from October to December against the rest of the year, split by kind of customer. A bulk buyer is a customer whose typical order is 200 items or more. Orders with no customer id are left out. Covers December 2009 to 9 December 2011." + WHO,
      OR, [O + "time_of_year", C + "customer_type"], [O + "median_order_value"],
      cart(O + "time_of_year", O + "median_order_value", C + "customer_type", seriesType="bar", showDataLabels=True, showLegend=True, legendPosition="top", xName="", yName="Typical order value",
           splitColorGroups=f"Bulk buyer=bulk={BLUE}; Smaller buyer=smaller={GOLD}"),
      D_RETAILER, RETAILER, rules=[(O + "order_type", "equals", ["Sale"]), (C + "customer_type", "notNull", [])], sorts=[(O + "time_of_year", False)], limit=20)
chart("cancelled-value-by-week", "Value cancelled each week around Christmas 2010",
      "The value of products on cancellation invoices each week from October 2010 to late March 2011, counted in the week the cancellation was raised. A sale cancelled the same day is treated as a mistake at the till and left out of both figures. It shows whether returns pile up after Christmas. For this retailer they do not: cancellations are highest in the autumn, when sales are, and fall away in the new year, which fits customers who were mostly shops, not people returning presents." + WHO,
      DS, [D + "invoice_date_week"], [D + "total_cancelled_value", D + "total_revenue"],
      cart(D + "invoice_date_week", [D + "total_cancelled_value", D + "total_revenue"], seriesType="bar", m2Type="line", m2Right=True, dualAxis=True, showLegend=True, legendPosition="top",
           m1Color=RED, m2Color=GREY, m1Name="Cancelled value", m2Name="Revenue (right axis)", xAxisType="time", xTimeFormat="{MMM} {d}", xName="Week", yName="Cancelled value",
           yRightName="Revenue"),
      D_RETAILER, RETAILER, rules=[(D + "invoice_date", "inBetween", ["2010-10-03", "2011-03-26"])], sorts=[(D + "invoice_date_week", False)], limit=100)
chart("christmas-2010-newcomers-who-came-back", "Did customers who first bought for Christmas 2010 come back in 2011?",
      "Of the customers whose first order was between October and December 2010, the share who bought again at any time in 2011 and the share who bought again between October and 9 December 2011. Split by kind of customer, where a bulk buyer is one whose typical order is 200 items or more." + WHO,
      CU, [C + "customer_type"], [C + "share_came_back_in_2011", C + "share_came_back_for_christmas_2011", C + "customer_count"],
      cart(C + "customer_type", [C + "share_came_back_in_2011", C + "share_came_back_for_christmas_2011"], seriesType="bar", showDataLabels=True, showLegend=True, legendPosition="top",
           m1Color=BLUE, m2Color=RED, m1Name="Came back at any time in 2011", m2Name="Came back for Christmas 2011", xName="", yName="Share of customers", yRange="includeZero"),
      D_RETAILER, RETAILER, rules=[(C + "was_new_for_christmas_2010", "equals", [True])], sorts=[(C + "customer_type", False)], limit=10)

# ---------- When shops go bust (Insolvency Service, joined to ONS retail sales) ----------
CI, N = "fct_company_insolvencies", "fct_company_insolvencies_"
RETAIL = (N + "is_retail", "equals", [True])
WHOLE_YEARS = (N + "is_complete_year", "equals", [True])
INSOLVENCY = (" Companies registered in England, Wales and Scotland, counted as in the Insolvency Service's official tables, so bulk liquidations are left out."
              " The month is when the insolvency was registered, which can be weeks after the shop stopped trading. Source: Insolvency Service.")
# The ONS sectors that retail industry codes map to: the detailed kinds of shop, plus the two groups ONS does not split.
MAPPED = ["Supermarkets", "Department stores", "Butchers, bakers and other specialist food shops", "Off-licences and tobacconists", "Petrol stations",
          "Computer and phone shops", "Music and video shops", "Fabric and textile shops", "DIY and hardware shops", "Carpet and flooring shops",
          "Electrical appliance shops", "Furniture and lighting shops", "Bookshops and newsagents", "Toy, jewellery, sports and other specialist shops",
          "Clothing shops", "Shoe and leather goods shops", "Chemists and cosmetics shops", "Market stalls and other non-store sellers",
          "Online and mail order retailers"]
CASE_COLOURS = (f"Creditors' voluntary liquidation=creditors={INK}; Compulsory liquidation=compulsory={RED}; Administration=administration={GOLD}; "
                f"Company voluntary arrangement=company={GREY}; Receivership=receivership={BLUE}")

chart("retail-insolvencies-year-headline", "Retail insolvencies in the latest complete year",
      "How many retail companies (industry division 47, every kind of shop and online seller) entered insolvency in the newest year with all twelve months published, against the year before. The line runs from 2016." + INSOLVENCY,
      CI, [N + "year"], [N + "retail_insolvencies"],
      headline(N + "retail_insolvencies", N + "year", "Retail insolvencies, {fct_company_insolvencies_year}", "on the year before", color=RED),
      D_BUST, SHOPPER, rules=[WHOLE_YEARS], sorts=[(N + "year", True)])
chart("retail-insolvencies-month-headline", "Retail insolvencies in the latest month",
      "How many retail companies entered insolvency in the newest month published, against the month before. Monthly counts move around a lot, so compare with the yearly figures before reading much into one month." + INSOLVENCY,
      CI, [N + "month_month"], [N + "retail_insolvencies"],
      headline(N + "retail_insolvencies", N + "month_month", "Retail insolvencies, {fct_company_insolvencies_month_month}", "on the month before", color=INK),
      D_BUST, SHOPPER, sorts=[(N + "month_month", True)], limit=1000)
chart("retail-insolvencies-by-year", "Retail insolvencies each year since 2016, by kind of insolvency",
      "Retail companies that entered insolvency each year. Numbers fell during 2020 and 2021, when government support and a pause on creditors winding companies up held them back, then more than doubled to a peak of 2,336 in 2023. Almost all of the rise was creditors' voluntary liquidations, where the owners close an insolvent company themselves. Complete years only." + INSOLVENCY,
      CI, [N + "year", N + "case_type"], [N + "retail_insolvencies"],
      cart(N + "year", N + "retail_insolvencies", N + "case_type", seriesType="bar", stack="normal", showLegend=True, legendPosition="top", xAxisType="category",
           xName="Year", yName="Retail insolvencies", splitColorGroups=CASE_COLOURS),
      D_BUST, SHOPPER, rules=[RETAIL, WHOLE_YEARS], sorts=[(N + "year", False)], limit=200)
chart("retail-share-of-insolvencies", "Retailers' share of all company insolvencies, each year since 2016",
      "Retail companies as a share of every company that entered insolvency in the year. Retailers made up about 6.5% of insolvencies in 2016 and 2021, and 8.8% at the 2023 peak, so shops have been hit harder than business as a whole since the pandemic. Complete years only." + INSOLVENCY,
      CI, [N + "year"], [N + "retail_share_of_insolvencies"],
      cart(N + "year", N + "retail_share_of_insolvencies", seriesType="line", lineWidth=2.5, showSymbols=True, showLegend=False, m1Color=RED, m1Name="Retail share",
           xAxisType="category", xName="Year", yName="Share of all company insolvencies", yRange="includeZero"),
      D_BUST, SHOPPER, rules=[WHOLE_YEARS], sorts=[(N + "year", False)], limit=50)
chart("do-shops-go-bust-after-christmas", "Do shops go bust after Christmas? Retail insolvencies by month, 2016 to 2025",
      "Retail insolvencies registered in each calendar month, with the ten years from 2016 to 2025 added together. There is no January wave: December, February and January are the three quietest months, and March is the busiest, about 17% above January. A shop that has a bad Christmas usually takes weeks or months to reach a formal insolvency, and the courts and Companies House slow down over the holidays." + INSOLVENCY,
      CI, [N + "month_name"], [N + "retail_insolvencies"],
      cart(N + "month_name", N + "retail_insolvencies", seriesType="bar", showDataLabels=True, showLegend=False, m1Color=RED, m1Name="Retail insolvencies",
           xCustomOrder=MONTHS, xName="Month registered", yName="Retail insolvencies, 2016 to 2025", yRange="tight"),
      D_BUST, SHOPPER, rules=[RETAIL, (N + "year", "inBetween", [2016, 2025])], sorts=[(N + "month_name", False)], limit=20)
chart("retail-insolvencies-by-kind-of-shop", "Which kinds of shop went bust, 2023 to 2025",
      "Retail insolvencies from 2023 to 2025 by kind of shop, using each company's industry code and the kinds of shop the ONS retail sales use. Online and mail order retailers had the most, ahead of toy, jewellery, sports and other specialist shops and clothing shops. A kind of shop with many small firms has more insolvencies than one with a few large ones." + INSOLVENCY,
      CI, [N + "retail_sector"], [N + "retail_insolvencies"],
      cart(N + "retail_sector", N + "retail_insolvencies", seriesType="bar", orientation="horizontal", showDataLabels=True, showLegend=False, m1Color=RED,
           m1Name="Retail insolvencies", xName="", yName="Retail insolvencies, 2023 to 2025"),
      D_BUST, SHOPPER, rules=[RETAIL, (N + "year", "inBetween", [2023, 2025]), (N + "retail_sector", "notEquals", ["Not known"])],
      sorts=[(N + "retail_insolvencies", True)], limit=25)
chart("insolvencies-per-billion-of-sales", "Insolvencies for every £1bn of sales, by kind of shop, latest complete year",
      "For each kind of shop, the companies that entered insolvency in the newest complete year for every billion pounds of sales that year. Insolvencies come from the Insolvency Service and sales from the ONS retail sales; the two are joined in the semantic layer on the kind of shop and the month. Fabric shops and market stalls lose the most firms for their size, supermarkets the fewest. The measure says as much about how many small firms a kind of shop has as about how hard trading is. Sales are for Great Britain in pounds of the day." + ONS,
      RS, [R + "sector"], [R + "insolvencies_per_billion_of_sales"],
      cart(R + "sector", R + "insolvencies_per_billion_of_sales", seriesType="bar", orientation="horizontal", showDataLabels=True, showLegend=False, m1Color=GOLD,
           m1Name="Insolvencies per £1bn of sales", xName="", yName="Insolvencies per £1bn of sales"),
      D_BUST, SHOPPER, rules=[LATEST_YEAR, (R + "sector", "equals", MAPPED)], sorts=[(R + "insolvencies_per_billion_of_sales", True)], limit=25)

# ---------- Dashboards ----------
LINKS = "[How Britain shops at Christmas](../how-britain-shops-at-christmas/view) · [What moves Christmas shopping](../what-moves-christmas-shopping/view) · [Inside a gift retailer's peak season](../a-gift-retailers-peak-season/view) · [When shops go bust](../when-shops-go-bust/view) · [Britain's high streets](../britains-high-streets/view) · [About the data](../about-the-data/view)"

d = Dash()
d.md("How Britain shops at Christmas",
     "December is still the biggest month in British shops, but its lead is shrinking. This page shows how much busier the Christmas weeks are than the rest of the year, which kinds of shop depend on them, how Black Friday has pulled spending into November, and how much is now bought online.\n\n"
     "Most charts use the Office for National Statistics' retail sales for Great Britain, updated each month. ONS reporting months are four or five weeks long, so those charts compare **an average week** in each month, not the month's total. The Christmas countdown uses daily card spending from Revolut, published by ONS about every two weeks.\n\n" + LINKS, 3)
d.row(5, ("december-uplift-headline", "A December week against a typical week", 9), ("november-uplift-headline", "A November week against a typical week", 9),
      ("weekly-sales-headline", "Average weekly sales", 9), ("online-share-headline", "Bought online", 9))
d.heading("How big is Christmas?")
d.row(10, ("shape-of-the-year", "How a week in each month compares with a typical week, four years apart", 36))
d.row(9, ("november-and-december-since-1986", "November is catching December up, each year since 1986", 36))
d.heading("Which shops depend on it?")
d.row(12, ("december-uplift-by-sector", "Which kinds of shop depend on December most", 18), ("november-against-december-by-sector", "Where November now beats December", 18))
d.row(9, ("electrical-shops-november-and-december", "Electrical shops: Black Friday now rivals Christmas", 36))
d.heading("Try it: how is this Christmas going?")
d.app("christmas-countdown", "The Christmas countdown", 26)
d.row(9, ("shopping-black-friday-against-christmas", "Shopping: Black Friday week has caught up with the week before Christmas", 36))
d.heading("How is this year going?")
d.row(9, ("this-year-so-far", f"Average weekly sales by month, each year since {RECENT_FROM}", 36))
d.heading("How much is bought online?")
d.row(9, ("online-share-by-month", "Share of retail sales made online, each month since 2006", 22), ("online-share-by-sector", "Share of sales made online by kind of shop", 14))
d.save(D_SHOPPER, "How Britain shops at Christmas", "How much busier the Christmas weeks are in British shops, which kinds of shop depend on them, how Black Friday has moved spending into November, and how much is bought online. ONS retail sales, updated monthly.", SHOPPER)

d = Dash()
d.md("Inside a gift retailer's peak season",
     "What the run-up to Christmas looks like from inside one business: a real UK online giftware retailer whose every invoice from December 2009 to 9 December 2011 has been published for research. Most of its customers were shops and other businesses buying stock, so its Christmas starts in September and peaks in mid November.\n\n"
     "**This is history, not today.** The data is from 2009 to 2011 and stops on 9 December 2011, so comparisons between the two years use the 14 weeks from 3 September to 9 December. Postage, fees and sales cancelled the same day are left out.\n\n" + LINKS, 3)
d.row(5, ("run-up-revenue-headline", "Revenue before Christmas 2011", 9), ("run-up-orders-headline", "Orders before Christmas 2011", 9),
      ("run-up-order-value-headline", "Typical order value", 9), ("christmas-share-headline", "Christmas products' share of revenue", 9))
d.heading("When does the season start?")
d.row(9, ("run-up-revenue-by-week", "Weekly revenue in the run-up to Christmas, 2010 against 2011", 36))
d.row(9, ("revenue-by-month", "Revenue by month, 2010 against 2011", 18), ("revenue-by-kind-of-customer", "Revenue by month and kind of customer", 18))
d.heading("What sells?")
d.row(11, ("top-christmas-products", "The 15 best selling Christmas products of 2011", 18), ("christmas-product-revenue-by-month", "When Christmas products sell, 2010 against 2011", 18))
d.heading("Try it: a look back at 2010 and 2011")
d.app("christmas-order-book", "The Christmas order book", 24)
d.heading("Who buys, and do they come back?")
d.row(9, ("order-size-by-time-of-year", "Typical order value by time of year and kind of customer", 18), ("christmas-2010-newcomers-who-came-back", "Did Christmas 2010's new customers come back in 2011?", 18))
d.heading("What gets sent back?")
d.row(9, ("cancelled-value-by-week", "Value cancelled each week around Christmas 2010", 36))
d.save(D_RETAILER, "A gift retailer's peak season, 2009 to 2011", "The run-up to Christmas inside a real UK online giftware retailer, from its published invoices for December 2009 to December 2011: when the season starts, what sells, who buys and what gets cancelled.", RETAILER)

# ---------- Dashboard 3: what moves Christmas shopping (prices, footfall, weather, bank holidays) ----------
CS, CD = "fct_card_spending", "fct_card_spending_"
FW, FT = "fct_footfall_weeks", "fct_footfall_weeks_"
MO = "dim_months_"
DD = "dim_days_"
UK_TOTAL = (FT + "series", "equals", ["UK total"])
FOOTFALL = " Shop visits come from BT Active Intelligence, via the Office for National Statistics: counts of mobile phones near shopping places, leaving out people who live there, as an index where 100 is an average week of 2023. Weeks run Monday to Sunday."
CARDS = " Card spending is per Revolut account, as an average of the seven days ending on each day, so a Sunday covers the same week as the shop visits. Revolut customers are younger and more urban than the UK as a whole. Source: Revolut, via the Office for National Statistics."
PRICES = " Prices are the Office for National Statistics consumer prices index for all items."
WEATHER = " Weather is the average of twelve cities, one in each region, from Open-Meteo.com (ERA5, Copernicus Climate Change Service)."

chart("prices-headline", "Consumer prices against a year before, newest month",
      "How much higher consumer prices were in the newest month the Office for National Statistics has published than in the same month a year before. The comparison is with the month before, in percentage points." + PRICES,
      "dim_months", [MO + "month_start_month"], [MO + "price_rise_points"],
      headline(MO + "price_rise_points", MO + "month_start_month", "Prices against a year before, {dim_months_month_start_month}", "points on the month before", fmt="raw", color=RED),
      D_MOVES, SHOPPER, rules=[(MO + "is_cpi_published", "equals", [True]), (MO + "year", "greaterThan", [2015])], sorts=[(MO + "month_start_month", True)], limit=200)
chart("footfall-headline", "Shop visits, newest week",
      "Shop visits across the UK in the newest week published, 100 being an average week of 2023. The comparison is with the week before." + FOOTFALL,
      FW, [FT + "week_ending_day"], [FT + "average_footfall"],
      headline(FT + "average_footfall", FT + "week_ending_day", "Shop visits, week ending {fct_footfall_weeks_week_ending_day}", "on the week before", color=INK),
      D_MOVES, SHOPPER, rules=[UK_TOTAL], sorts=[(FT + "week_ending_day", True)], limit=500)

chart("card-spending-cash-and-prices", "Card spending over the same days each year, in cash and after price rises",
      "All card spending over the same stretch of each year: from the first of the newest month the data reaches to its newest day, so if the data stops on 15 November, every year's 1 to 15 November. Gold is spending in pounds of the day. Red restates it in the prices of the newest month published, using consumer prices for all items, so the bars compare what the money would buy. In cash, spending rose every year. After prices, 2021 to 2023 were flat, 2025 jumped, and 2026 so far is about level with 2025." + CARDS + PRICES,
      CS, [CD + "season"], [CD + "average_index", CD + "average_index_in_latest_prices"],
      cart(CD + "season", [CD + "average_index", CD + "average_index_in_latest_prices"], seriesType="bar", showDataLabels=True, showLegend=True, legendPosition="top", xAxisType="category",
           m1Color=GOLD, m2Color=RED, m1Name="In pounds of the day", m2Name="After price rises", xName="Year", yName="Spending (2023 = 100)", yRange="includeZero"),
      D_MOVES, SHOPPER, rules=[(CD + "series", "equals", ["All spending"]), (CD + "is_same_days_as_newest_month", "equals", [True])], sorts=[(CD + "season", False)], limit=20)

chart("footfall-against-card-spending", "Shop visits and card spending, week by week",
      "Both lines are indexes where 100 is an average week of 2023, so they share a scale. The chart stops at the newest week the card spending covers. Card spending has grown faster than shop visits: in October 2026 it was about a fifth above 2023, while shop visits were close to 2023's level. Some of the gap is prices, and some is spending that never comes near a shop, such as online orders, bills and travel." + FOOTFALL + CARDS,
      FW, [FT + "week_ending_day"], [FT + "average_footfall", "card_all_average_index"],
      cart(FT + "week_ending_day", [FT + "average_footfall", "card_all_average_index"], seriesType="line", lineWidth=2.5, showLegend=True, legendPosition="top", xAxisType="time", xTimeFormat="{MMM} {yyyy}",
           m1Color=INK, m2Color=RED, m1Name="Shop visits", m2Name="Card spending", xName="Week ending", yName="2023 = 100", yRange="tight", markLineType="custom", markLineValue="100", markLineLabel="2023 average"),
      D_MOVES, SHOPPER, rules=[UK_TOTAL, (FT + "is_covered_by_card_spending", "equals", [True])], sorts=[(FT + "week_ending_day", False)], limit=500)

chart("black-friday-baskets-not-high-streets", "Black Friday week against the week before: card spending on shopping and shop visits",
      "How much higher Black Friday week (the Monday to Sunday around Black Friday) was than the week before. Card spending on shopping jumped by about 30% both years. Shop visits rose by 9% in 2024 and 3% in 2025, so most of the extra spending happened online." + FOOTFALL + CARDS,
      FW, [FT + "season_label"], ["card_shopping_average_against_seven_days_before", FT + "average_against_week_before"],
      cart(FT + "season_label", ["card_shopping_average_against_seven_days_before", FT + "average_against_week_before"], seriesType="bar", showDataLabels=True, showLegend=True, legendPosition="top", xAxisType="category",
           m1Color=GOLD, m2Color=BLUE, m1Name="Card spending on shopping", m2Name="Shop visits", xName="Black Friday", yName="Change on the week before", yRange="includeZero"),
      D_MOVES, SHOPPER, rules=[UK_TOTAL, (FT + "christmas_week", "equals", ["Black Friday week"])], sorts=[(FT + "season_label", False)], limit=20)

chart("online-share-through-christmas", "Share of card transactions made online, 1 November to 6 January",
      "Each line is one Christmas, reading left to right from 54 days before Christmas Day to 12 days after. The share made online peaks around Black Friday, then falls to its lowest of the season in the days before Christmas, when people shop in person, and climbs again with the January sales." + CARDS,
      CS, [DD + "days_to_christmas", DD + "season_label"], [CD + "average_online_share"],
      cart(DD + "days_to_christmas", CD + "average_online_share", DD + "season_label", seriesType="line", lineWidth=2, showLegend=True, legendPosition="top", xAxisType="category",
           xName="Days to Christmas", yName="Made online", yRange="tight", percentZeroBaseline=False, splitColorGroups="2021=2021=#d5dbe1; 2022=2022=#aab4bf; 2023=2023=#7f8c8d; 2024=2024=#2c3e50; 2025=2025=#d4a017; 2026=2026=#c0392b"),
      D_MOVES, SHOPPER, rules=[(CD + "series", "equals", ["Online share"]), (DD + "is_christmas_window", "equals", [True]), (DD + "season", "greaterThan", [2020])],
      sorts=[(DD + "days_to_christmas", True), (DD + "season_label", False)], limit=1000)

chart("footfall-by-kind-of-place", "Shop visits by kind of place, week by week",
      "Town and city centres have held up and through most of 2026 were busier than in 2024, while retail parks have fallen from about 105 to below 100. Local centres, the parades of shops in suburbs and villages, sit in between. Each line is an index where 100 is that kind of place's average week of 2023." + FOOTFALL,
      FW, [FT + "week_ending_day", FT + "series"], [FT + "average_footfall"],
      cart(FT + "week_ending_day", FT + "average_footfall", FT + "series", seriesType="line", lineWidth=2.5, showLegend=True, legendPosition="top", xAxisType="time", xTimeFormat="{MMM} {yyyy}",
           xName="Week ending", yName="2023 = 100", yRange="tight", splitColorGroups=f"Town and city centres=Town and city centres={RED}; Retail parks=Retail parks={GOLD}; Local centres=Local centres={INK}"),
      D_MOVES, SHOPPER, rules=[(FT + "series_group", "equals", ["Kind of place"])], sorts=[(FT + "week_ending_day", False)], limit=1000)

chart("christmas-rush-by-region", "The last full week before Christmas 2025 against a normal October week, by region",
      "How much busier shops were in the week ending 21 December 2025 than in an average October week, region by region. Northern Ireland's shops got the biggest Christmas rush. London's were barely busier than in October, because London's shops are busy all year." + FOOTFALL,
      FW, [FT + "series"], [FT + "average_against_october"],
      cart(FT + "series", FT + "average_against_october", seriesType="bar", orientation="horizontal", showDataLabels=True, m1Color=GREEN, m1Name="Against October", xName="Region", yName="Against a normal October week", yRange="tight"),
      D_MOVES, SHOPPER, rules=[(FT + "series_group", "equals", ["Region"]), (FT + "christmas_week", "equals", ["Last full week before Christmas"]), (FT + "season", "equals", [2025])],
      sorts=[(FT + "average_against_october", True)], limit=20)

chart("weather-and-shop-visits", "Shop visits against the weeks around them, by the week's weather",
      "Each bar is the average change in shop visits against the five weeks around it, which takes out the season so the week's own weather shows. Snow is the only weather with a clear effect, about 2% fewer visits, and only five weeks since July 2024 had it. Very wet weeks were down slightly; ordinary rain made no difference. Weeks from 16 December to 9 January are left out, because Christmas swamps everything else. Snow means 1 cm or more over the week, very wet 30 mm or more and wet 15 mm or more." + FOOTFALL + WEATHER,
      FW, [DD + "week_weather"], [FT + "average_against_neighbouring_weeks", FT + "weeks"],
      cart(DD + "week_weather", FT + "average_against_neighbouring_weeks", seriesType="bar", showDataLabels=True, m1Color=BLUE, m1Name="Against the weeks around it", xAxisType="category",
           xCustomOrder="Snow,Freezing,Very wet,Wet,Dry or showery", xName="The week's weather", yName="Shop visits against the weeks around them", markLineType="custom", markLineValue="0"),
      D_MOVES, SHOPPER, rules=[UK_TOTAL, (FT + "is_near_christmas", "equals", [False])], sorts=[(DD + "week_weather", False)], limit=20)

chart("footfall-and-temperature", "Shop visits and the temperature, week by week",
      "Shop visits (dark) and the average temperature over the same week (blue, right axis). Visits follow the calendar far more than the thermometer: the cold weeks of January are quiet because they come after Christmas, not because they are cold. The quietest week outside Christmas, ending 11 January 2026, was also the snowiest." + FOOTFALL + WEATHER,
      FW, [FT + "week_ending_day"], [FT + "average_footfall", DD + "average_week_temperature"],
      cart(FT + "week_ending_day", [FT + "average_footfall", DD + "average_week_temperature"], seriesType="line", lineWidth=2.5, showLegend=True, legendPosition="top", xAxisType="time", xTimeFormat="{MMM} {yyyy}",
           m1Color=INK, m2Color=BLUE, m1Name="Shop visits (2023 = 100)", m2Name="Temperature (°C)", dualAxis=True, m2Right=True, xName="Week ending", yName="Shop visits", yRightName="°C", yRange="tight"),
      D_MOVES, SHOPPER, rules=[UK_TOTAL], sorts=[(FT + "week_ending_day", False)], limit=500)

# ---------- Do people borrow for Christmas? (Bank of England consumer credit, joined to ONS sales and prices) ----------
CC, C = "fct_consumer_credit", "fct_consumer_credit_"
CARDS_ONLY = (C + "product", "equals", ["Credit cards"])
CREDIT = (" Consumer credit to UK households from the Bank of England: credit cards, and other consumer credit such as car finance, personal loans and overdrafts. Student loans are left out."
          " Source: Bank of England Database, licensed under the Open Government Licence v3.0.")

chart("card-borrowing-growth-headline", "Credit card borrowing, growth on the year, newest month",
      "How much more households owed on credit cards than a year before, in the newest month the Bank of England has published, measured the Bank's way (each month's new borrowing over what was owed before, seasonally adjusted). The comparison is with the month before, in percentage points; red when growth rose. The line runs from 2024." + CREDIT,
      CC, [C + "month_start_month"], [C + "growth_points"],
      headline(C + "growth_points", C + "month_start_month", "Credit card borrowing, growth on the year, {fct_consumer_credit_month_start_month}", "points on the month before", fmt="raw", color=RED, flipColors=True),
      D_MOVES, SHOPPER, rules=[CARDS_ONLY, (C + "year", "greaterThanOrEqual", [2024])], sorts=[(C + "month_start_month", True)], limit=100)
chart("card-balances-headline", "Owed on credit cards, newest month",
      "What households owed on credit cards at the end of the newest month the Bank of England has published, seasonally adjusted. The comparison is with the month before; red when it rose. The line runs from 2024." + CREDIT,
      CC, [C + "month_start_month"], [C + "amount_owed"],
      headline(C + "amount_owed", C + "month_start_month", "Owed on credit cards, {fct_consumer_credit_month_start_month}", "on the month before", color=RED, flipColors=True),
      D_MOVES, SHOPPER, rules=[CARDS_ONLY, (C + "year", "greaterThanOrEqual", [2024])], sorts=[(C + "month_start_month", True)], limit=100)

chart("borrowing-by-month-of-the-year", "Net new borrowing in an average month, credit cards and other consumer credit, 2016 to 2025",
      "New borrowing less repayments in each calendar month, as it happened (not seasonally adjusted), averaged over the ten years 2016 to 2025. Credit cards jump in November, about £1.4bn in an average year, as Black Friday spending lands on the cards; December adds much less, and January is when households pay their cards down most, by about £0.9bn. Other consumer credit peaks in March and September, the months new number plates bring out new cars on finance." + CREDIT,
      CC, [C + "month_name", C + "product"], [C + "average_net_borrowing_not_adjusted"],
      cart(C + "month_name", C + "average_net_borrowing_not_adjusted", C + "product", seriesType="bar", showLegend=True, legendPosition="top", xCustomOrder=MONTHS, xAxisType="category",
           xName="Month", yName="Net new borrowing in an average month", splitColorGroups=f"Credit cards=Credit cards={RED}; Other consumer credit=Other consumer credit={GREY}", markLineType="custom", markLineValue="0"),
      D_MOVES, SHOPPER, rules=[(C + "year", "inBetween", [2016, 2025])], sorts=[(C + "month_name", False), (C + "product", False)], limit=50)
chart("november-card-borrowing-by-year", "Net new credit card borrowing in November, each year since 1996",
      "New credit card borrowing less repayments in November each year, as it happened (not seasonally adjusted). November has grown from about £0.5bn in 1996 and 1997 to a record £2.3bn in 2025, as Black Friday took hold. The one year households paid down their cards in November was 2020, when shops were shut in England's second lockdown." + CREDIT,
      CC, [C + "year"], [C + "net_borrowing_not_adjusted"],
      cart(C + "year", C + "net_borrowing_not_adjusted", seriesType="bar", showLegend=False, m1Color=RED, m1Name="Net new borrowing in November", xAxisType="category", xName="Year", yName="Net new card borrowing in November"),
      D_MOVES, SHOPPER, rules=[CARDS_ONLY, (C + "month_of_year", "equals", [11]), (C + "year", "greaterThanOrEqual", [1996])], sorts=[(C + "year", False)], limit=50)
chart("card-borrowing-against-prices-and-sales", "Credit card borrowing, prices and the amount shops sold, growth on the year, since 2022",
      "Three measures of change on the same month a year before, joined on the month in the semantic layer: what households owe on credit cards (Bank of England), consumer prices (ONS, all items) and the volume of retail sales, what shops sold after taking out price rises (ONS, all retailing excluding fuel, seasonally adjusted). From mid-2022 card debt has grown about 10% to 13% a year, faster than prices, while the volume of sales fell through 2022 and 2023 and has only partly recovered since: more is going on the cards, not more into the shopping bags. The chart starts in 2022 because the 2020 and 2021 lockdowns swing every line by 20% or more." + CREDIT + " Retail sales and prices: Office for National Statistics.",
      CC, [C + "month_start_month"], [C + "growth_points", "dim_months_price_rise_points", "retail_volume_series_value"],
      cart(C + "month_start_month", [C + "growth_points", "dim_months_price_rise_points", "retail_volume_series_value"], seriesType="line", lineWidth=2.5, showLegend=True, legendPosition="top", xAxisType="time", xTimeFormat="{MMM} {yyyy}",
           m1Color=RED, m2Color=GOLD, m3Color=INK, m1Name="Owed on credit cards", m2Name="Consumer prices", m3Name="Retail sales volume", xName="Month", yName="Change on a year before (%)", markLineType="custom", markLineValue="0"),
      D_MOVES, SHOPPER, rules=[CARDS_ONLY, (C + "year", "greaterThanOrEqual", [2022])], sorts=[(C + "month_start_month", False)], limit=500)

d = Dash()
d.md("What moves Christmas shopping",
     "Five more open datasets joined to the card spending: how many people visit shops each week, what prices are doing, the weather, bank holidays and how much households borrow. Together they ask whether this Christmas is really bigger, whether Black Friday fills shops or only online baskets, whether the weather keeps anyone at home and whether people borrow to pay for it.\n\n"
     "**This Christmas's calendar:** Christmas Day 2026 is a Friday and Boxing Day a Saturday, so the Boxing Day bank holiday moves to Monday 28 December across the UK. In Scotland, 2 January falls on a Saturday and moves to Monday 4 January.\n\n"
     "Shop visits start in July 2024, so they cover two Christmases so far. Card spending is per Revolut account, whose customers are younger and more urban than the UK as a whole.\n\n" + LINKS, 4)
d.row(5, ("prices-headline", "Prices against a year before", 18), ("footfall-headline", "Shop visits, newest week", 18))
d.heading("Is this Christmas really bigger?")
d.row(9, ("card-spending-cash-and-prices", "Card spending over the same days each year, in cash and after price rises", 36))
d.heading("Spending is up; are shops busier?")
d.row(9, ("footfall-against-card-spending", "Shop visits and card spending, week by week", 22), ("black-friday-baskets-not-high-streets", "Black Friday fills baskets more than shops", 14))
d.heading("Online or in person?")
d.row(9, ("online-share-through-christmas", "Black Friday is the online peak; the days before Christmas are for shops", 36))
d.heading("Where people shop")
d.row(10, ("footfall-by-kind-of-place", "Town centres are holding up; retail parks are quieter", 22), ("christmas-rush-by-region", "Northern Ireland gets the biggest Christmas rush", 14))
d.heading("Does the weather keep people at home?")
d.row(9, ("weather-and-shop-visits", "Only snow keeps shoppers away, and not by much", 14), ("footfall-and-temperature", "Shop visits follow the calendar, not the thermometer", 22))
d.heading("Do people borrow to pay for Christmas?")
d.row(5, ("card-borrowing-growth-headline", "Credit card borrowing, growth on the year", 18), ("card-balances-headline", "Owed on credit cards", 18))
d.row(10, ("borrowing-by-month-of-the-year", "Black Friday, not Christmas, is the big month for credit cards", 22), ("november-card-borrowing-by-year", "November card borrowing hit a record in 2025", 14))
d.row(10, ("card-borrowing-against-prices-and-sales", "Card debt is growing faster than prices while shops sell no more", 36))
d.save(D_MOVES, "What moves Christmas shopping", "Shop visits, prices, weather, bank holidays and consumer credit joined to card spending: is this Christmas really bigger, does Black Friday fill shops or online baskets, does the weather keep anyone at home, and do people borrow to pay for it.", SHOPPER)

d = Dash()
d.md("When shops go bust",
     "What happens to the shops that do not make it. Every retail company that entered insolvency in Great Britain since 2016, from the Insolvency Service's monthly statistics, by year, by kind of insolvency and by kind of shop. "
     "The last chart sets insolvencies against the ONS retail sales for the same kind of shop and month, joined in the semantic layer, so you can ask the same question of both in one place.\n\n"
     "The month is when the insolvency was registered, which can be weeks after the shop stopped trading. A company is counted once, under the industry code it gave Companies House.\n\n" + LINKS, 4)
d.row(5, ("retail-insolvencies-year-headline", "Retail insolvencies, latest complete year", 18), ("retail-insolvencies-month-headline", "Retail insolvencies, latest month", 18))
d.heading("How many shops go bust?")
d.row(9, ("retail-insolvencies-by-year", "Retail insolvencies each year since 2016", 22), ("retail-share-of-insolvencies", "Retailers' share of all company insolvencies", 14))
d.row(9, ("do-shops-go-bust-after-christmas", "Do shops go bust after Christmas?", 36))
d.heading("Which shops?")
d.row(12, ("retail-insolvencies-by-kind-of-shop", "Which kinds of shop went bust, 2023 to 2025", 18), ("insolvencies-per-billion-of-sales", "Insolvencies for every £1bn of sales", 18))
d.save(D_BUST, "When shops go bust", "Retail company insolvencies in Great Britain since 2016 from the Insolvency Service, by year, kind of insolvency and kind of shop, set against ONS retail sales. Updated monthly.", SHOPPER)

# ---------- Britain's high streets (CDRC retail centres, joined to ONS footfall) ----------
RCX, RC = "dim_retail_centres", "dim_retail_centres_"
FPX, FP = "dim_footfall_places", "dim_footfall_places_"
FWJ, RCJ = "fct_footfall_weeks_", "dim_retail_centres_"
CDRC = (" Retail centres are drawn by the Consumer Data Research Centre (CDRC): its 2021 boundaries for every cluster of shops in the UK, and its 2022 indicators for the 1,245 centres with at least 50 retail units."
        " The data for this research have been provided by the Consumer Data Research Centre, an ESRC data investment, under project ID CDRC 498-01, ES/L011840/1; ES/L011891/1. Open Government Licence v3.0.")
RISK = (" Online risk is CDRC's e-resilience index, 1 to 100, which combines supply vulnerability (how much of what the centre offers is easy to buy online) and online exposure"
        " (how much the people living nearby shop online). Despite its name, a higher score means more at risk.")
KINDS = ("Regional Centre,Major Town Centre,Town Centre,Market Town Centre,District Centre,Local Centre,Small Local Centre,"
         "Large Retail Park,Small Retail Park,Large Out of Town Shopping Centre,Small Out of Town Shopping Centre")
TOWN_AND_CITY = ["Regional Centre", "Major Town Centre", "Town Centre", "Market Town Centre"]
LATEST_13 = (FWJ + "is_latest_13_weeks", "equals", [True])

chart("retail-centres-by-kind", "Britain's retail centres by kind",
      "How many retail centres of each kind CDRC counts in the UK, from the 14 regional centres, the largest in each region, down to the 4,801 small local centres of under 100 shops, which are three in every four centres." + CDRC,
      RCX, [RC + "classification"], [RC + "retail_centres"],
      cart(RC + "classification", RC + "retail_centres", seriesType="bar", orientation="horizontal", showDataLabels=True, showLegend=False, m1Color=INK, m1Name="Retail centres",
           xCustomOrder=KINDS, xName="", yName="Retail centres"),
      D_STREETS, SHOPPER, sorts=[(RC + "classification", False)], limit=20)
chart("retail-units-by-kind", "Where the shops are: retail units by kind of centre",
      "The number of retail units (shops, cafés and services) in each kind of centre. The 4,801 small local centres hold about 136,000 between them, more than any other kind, and the 270 town centres about 98,000. The 497 retail parks, for all their car parks, hold about 13,000: under 3% of the UK's retail units. Central London alone, one of the 14 regional centres, has over 9,000." + CDRC,
      RCX, [RC + "classification"], [RC + "total_retail_units"],
      cart(RC + "classification", RC + "total_retail_units", seriesType="bar", orientation="horizontal", showDataLabels=True, showLegend=False, m1Color=GOLD, m1Name="Retail units",
           xCustomOrder=KINDS, xName="", yName="Retail units"),
      D_STREETS, SHOPPER, sorts=[(RC + "classification", False)], limit=20)
chart("online-risk-by-deprivation", "The better-off the area, the more exposed its shops are to online shopping",
      "Centres split into fifths by how deprived the area within a short drive of them is. Online exposure falls steeply from the least deprived fifth to the most deprived, because better-off households do more of their shopping online, while supply vulnerability barely moves. So the centres most at risk from online shopping are in the most comfortable places, not the poorest." + RISK + CDRC,
      RCX, [RC + "deprivation_quintile_label"], [RC + "average_online_exposure", RC + "average_supply_vulnerability", RC + "average_online_risk"],
      cart(RC + "deprivation_quintile_label", [RC + "average_online_exposure", RC + "average_supply_vulnerability", RC + "average_online_risk"], seriesType="bar", m3Type="line", showDataLabels=False,
           showLegend=True, legendPosition="top", m1Color=BLUE, m2Color=GREY, m3Color=RED, m1Name="Online exposure", m2Name="Supply vulnerability", m3Name="Online risk",
           xAxisType="category", xName="Catchment deprivation, least to most deprived fifth", yName="Score, 1 to 100", yRange="includeZero"),
      D_STREETS, SHOPPER, rules=[(RC + "has_indicators", "equals", [True])], sorts=[(RC + "deprivation_quintile_label", False)], limit=10)
chart("online-risk-by-type-of-centre", "Online risk by type of centre",
      "CDRC's 2022 types of centre, by their average online risk. Big regional destinations and mass and value high streets are the most exposed; secondary retail parks and shopping centres, built round bulky goods, food and parking, are the least." + RISK + CDRC,
      RCX, [RC + "group_name"], [RC + "average_online_risk", RC + "retail_centres"],
      cart(RC + "group_name", RC + "average_online_risk", seriesType="bar", orientation="horizontal", showDataLabels=True, showLegend=False, m1Color=RED, m1Name="Average online risk",
           xName="", yName="Average online risk, 1 to 100"),
      D_STREETS, SHOPPER, rules=[(RC + "has_indicators", "equals", [True])], sorts=[(RC + "average_online_risk", True)], limit=20)
chart("most-clone-like-town-centres", "Britain's clone towns: town centres with the most chain shops",
      "The 15 town and city centres where chains hold the largest share of shops, by CDRC's clone town score. The list is led by post-war new towns, such as Bracknell, Cwmbrân, Welwyn Garden City and Stevenage, whose centres were built as planned shopping precincts and let to national chains from the start." + CDRC,
      RCX, [RC + "centre_name"], [RC + "average_clone_town_share"],
      cart(RC + "centre_name", RC + "average_clone_town_share", seriesType="bar", orientation="horizontal", showDataLabels=True, showLegend=False, m1Color=INK, m1Name="Clone town score",
           xName="", yName="Share of shops that are chains"),
      D_STREETS, SHOPPER, rules=[(RC + "classification", "equals", TOWN_AND_CITY), (RC + "clone_town_share", "notNull", [])], sorts=[(RC + "average_clone_town_share", True)], limit=15)
chart("centres-most-at-risk-online", "The 15 centres most at risk from online shopping",
      "The retail centres with the highest online risk score. Most are high streets in well-off parts of London, Bristol and other cities, such as Brompton, Hampstead and Putney, where the people who live nearby already do much of their shopping online." + RISK + CDRC,
      RCX, [RC + "centre_name"], [RC + "average_online_risk"],
      cart(RC + "centre_name", RC + "average_online_risk", seriesType="bar", orientation="horizontal", showDataLabels=True, showLegend=False, m1Color=RED, m1Name="Online risk",
           xName="", yName="Online risk, 1 to 100"),
      D_STREETS, SHOPPER, rules=[(RC + "has_indicators", "equals", [True])], sorts=[(RC + "average_online_risk", True)], limit=15)
chart("visits-against-online-risk-by-kind-of-place", "Retail parks are losing visitors, though they are the least exposed to online shopping",
      "For each kind of place: the change in shop visits on the same weeks a year before, over the latest 13 weeks (bars), and the average online risk of CDRC's centres of that kind (line, right axis). Retail parks have the lowest online risk, yet they are the kind of place losing visitors fastest; town and city centres are holding level. The two sources are joined in the semantic layer on the kind of place." + FOOTFALL + RISK + CDRC,
      FPX, [FP + "place"], [FWJ + "average_against_last_year", RCJ + "average_online_risk"],
      cart(FP + "place", [FWJ + "average_against_last_year", RCJ + "average_online_risk"], seriesType="bar", m2Type="line", m2Right=True, dualAxis=True, showDataLabels=True,
           showLegend=True, legendPosition="top", m1Color=BLUE, m2Color=RED, m1Name="Shop visits, change on the year", m2Name="Online risk (right axis)",
           xAxisType="category", xName="", yName="Change on the year", yRightName="Online risk, 1 to 100"),
      D_STREETS, SHOPPER, rules=[(FP + "place_group", "equals", ["Kind of place"]), LATEST_13], sorts=[(FP + "place", False)], limit=10)
chart("visits-against-online-risk-by-region", "London's shops are the most exposed to online shopping, and the only ones getting busier",
      "For each region and nation: the change in shop visits on the same weeks a year before, over the latest 13 weeks (bars), and the average online risk of its retail centres (line, right axis). London has the highest online risk and is the only region with more visitors than a year ago. Northern Ireland is left out because CDRC publishes no indicators for its centres. Joined in the semantic layer on the region." + FOOTFALL + RISK + CDRC,
      FPX, [FP + "place"], [FWJ + "average_against_last_year", RCJ + "average_online_risk"],
      cart(FP + "place", [FWJ + "average_against_last_year", RCJ + "average_online_risk"], seriesType="bar", m2Type="line", m2Right=True, dualAxis=True, showDataLabels=False,
           showLegend=True, legendPosition="top", m1Color=BLUE, m2Color=RED, m1Name="Shop visits, change on the year", m2Name="Online risk (right axis)",
           xAxisType="category", xName="", yName="Change on the year", yRightName="Online risk, 1 to 100"),
      D_STREETS, SHOPPER, rules=[(FP + "place_group", "equals", ["Region"]), (FP + "place", "notEquals", ["UK total", "England", "Northern Ireland"]), LATEST_13],
      sorts=[(RCJ + "average_online_risk", True)], limit=20)


d = Dash()
d.md("Britain's high streets",
     "Every cluster of shops in the UK, from a parade of a dozen units to central London, as the Consumer Data Research Centre maps them: **6,423 retail centres** holding **473,000 retail units**. "
     "Three in four are small local centres of under 100 shops. For the 1,245 centres with at least 50 units, CDRC also scores how many of the shops are chains and how exposed the centre is to online shopping.\n\n"
     "**The surprise:** the centres most at risk from online shopping are in the better-off places, because their customers already shop online most, and the retail parks CDRC rates safest are the ones losing visitors. "
     "The last two charts join CDRC's centres to the weekly ONS shop visits in the semantic layer, by kind of place and by region.\n\n"
     "CDRC's boundaries are from 2021 and its indicators from 2022: a fixed snapshot, not updated weekly.\n\n" + LINKS, 4)
d.heading("What is a retail centre?")
d.row(10, ("retail-centres-by-kind", "Britain's retail centres by kind", 18), ("retail-units-by-kind", "Where the shops are", 18))
d.heading("Who is most at risk from online shopping?")
d.row(10, ("online-risk-by-deprivation", "The better-off the area, the more exposed its shops are", 22), ("online-risk-by-type-of-centre", "Online risk by type of centre", 14))
d.row(11, ("centres-most-at-risk-online", "The 15 centres most at risk from online shopping", 18), ("most-clone-like-town-centres", "Britain's clone towns", 18))
d.heading("Are they getting busier?")
d.row(10, ("visits-against-online-risk-by-kind-of-place", "Retail parks are losing visitors, though the least exposed online", 14), ("visits-against-online-risk-by-region", "London is the most exposed, and the only region getting busier", 22))
d.save(D_STREETS, "Britain's high streets", "Every UK retail centre from the Consumer Data Research Centre: what kind it is, how many chain shops it has and how exposed it is to online shopping, joined to the weekly ONS shop visits by kind of place and region.", SHOPPER)

d = Dash()
d.md("About this project",
     "Ten sources, all free to reuse.\n\n"
     "**Office for National Statistics, Retail Sales Index.** Monthly retail sales for Great Britain by kind of shop, and the share sold online. A weekly job checks for a new release and reloads it. Source: Office for National Statistics, Retail Sales Index. Contains public sector information licensed under the Open Government Licence v3.0.\n\n"
     "**Office for National Statistics, UK spending on Revolut debit cards.** Daily card spending per Revolut account since January 2020, by category and by age, as 7-day averages. ONS publishes it about every two weeks and the weekly job reloads it. Revolut customers are younger and more urban than the UK as a whole. Source: Revolut, via Office for National Statistics, UK spending on Revolut debit cards. Contains public sector information licensed under the Open Government Licence v3.0.\n\n"
     "**UCI Online Retail II.** Every invoice line of one UK online giftware retailer from 1 December 2009 to 9 December 2011. It is loaded once and never changes. Source: Chen, D. (2012). Online Retail II. UCI Machine Learning Repository. https://doi.org/10.24432/C5CG6D. Licensed under CC BY 4.0.\n\n"
     "**Office for National Statistics, UK retail footfall.** Weekly shop visits by region and by kind of place since July 2024, from BT Active Intelligence. Source: BT Active Intelligence, via Office for National Statistics, UK retail footfall. Contains public sector information licensed under the Open Government Licence v3.0.\n\n"
     "**Office for National Statistics, consumer price inflation.** Monthly consumer prices (CPI) for all items, food, clothing and household goods, used to state spending after price rises. Source: Office for National Statistics, consumer price inflation. Contains public sector information licensed under the Open Government Licence v3.0.\n\n"
     "**Open-Meteo historical weather.** Daily temperature, rain, snow and sunshine since 2020 for twelve cities, one in each region, from the ERA5 reanalysis. Reloaded weekly. Weather data by Open-Meteo.com (https://open-meteo.com/), licensed under CC BY 4.0. Contains modified Copernicus Climate Change Service information.\n\n"
     "**GOV.UK bank holidays.** Bank holidays for England and Wales, Scotland and Northern Ireland. gov.uk lists them from 2021. Source: GOV.UK. Contains public sector information licensed under the Open Government Licence v3.0.\n\n"
     "**Insolvency Service, company insolvency statistics.** Every company that entered insolvency in England, Wales and Scotland since January 2016, from the record-level file that comes with each monthly release, counted by month, kind of insolvency and industry code. No company names are stored. The weekly job reloads it when a new month is out. Source: Insolvency Service, Company Insolvency Statistics. Contains public sector information licensed under the Open Government Licence v3.0.\n\n"
     "**Consumer Data Research Centre, retail centre boundaries, typology and open indicators.** Every retail centre in the UK (2021 boundaries) and, for the 1,245 with at least 50 retail units, the 2022 typology, clone town score, e-resilience and catchment deprivation. The files sit behind a free login, so they were downloaded once and are kept in this repository; they do not change. Source: Consumer Data Research Centre (DOI 10.20390/retailcentres2022). The data for this research have been provided by the Consumer Data Research Centre, an ESRC data investment, under project ID CDRC 498-01, ES/L011840/1; ES/L011891/1. Contains public sector information licensed under the Open Government Licence v3.0.\n\n"
     "**Bank of England, consumer credit.** Monthly credit card and other consumer credit to UK households since 1993: what is owed, and new borrowing less repayments, seasonally adjusted and not. Student loans are left out. The weekly job reloads it when the Bank publishes a new month. Source: Bank of England Database, consumer credit to individuals. Contains public sector information licensed under the Open Government Licence v3.0.\n\n"
     "The newer sources are joined to the Revolut card spending by day, week and month. Retail insolvencies join the ONS retail sales in the semantic layer, on the kind of shop and the month, and CDRC's retail centres join the weekly shop visits on the kind of place and the region, and the Bank of England's consumer credit joins prices and the ONS retail sales on the month. The gift retailer's figures are never combined with anything: they are over a decade old and describe one business, not British retail.\n\n" + LINKS, 7)
d.row(4, ("data-sources-and-loads", "Sources, licences and latest loads", 36))
d.save(D_ABOUT, "About the data", "Where the data comes from, its licence, which edition is loaded and when it was last loaded.", SHOPPER)
print(f"wrote {len(list((OUT / 'charts').glob('*.yml')))} charts and {len(list((OUT / 'dashboards').glob('*.yml')))} dashboards")
