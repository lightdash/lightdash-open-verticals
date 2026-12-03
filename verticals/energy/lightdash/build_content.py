import uuid, yaml, pathlib
OUT = pathlib.Path(__file__).resolve().parent
SPACE = "uk-energy-suppliers"
INK = "#1f6f8b"

def fid(seed): return str(uuid.uuid5(uuid.NAMESPACE_URL, "energy/" + seed))

def flt(slug, rules):
    """Rules are (field, operator, values), with a fourth item "metric" for a filter on a metric."""
    if not rules: return {}
    groups = {"dimensions": [], "metrics": []}
    for i, r in enumerate(rules):
        field, op, values = r[0], r[1], r[2]
        d = {"id": fid(f"{slug}/{i}"), "operator": op, "target": {"fieldId": field}, "values": values}
        groups["metrics" if len(r) > 3 and r[3] == "metric" else "dimensions"].append(d)
    return {k: {"and": v, "id": fid(slug if k == "dimensions" else f"{slug}/{k}")} for k, v in groups.items() if v}

def chart(slug, name, desc, table, dims, metrics, config, dash, rules=(), sorts=(), limit=500, space=None):
    doc = {
        "chartConfig": config, "contentType": "chart", "dashboardSlug": dash, "description": desc,
        "metricQuery": {"additionalMetrics": [], "customDimensions": [], "dimensions": dims, "exploreName": table,
                        "filters": flt(slug, rules), "limit": limit, "metricOverrides": {}, "metrics": metrics,
                        "sorts": [{"descending": d, "fieldId": f} for f, d in sorts], "tableCalculations": [],
                        "timezone": "project_timezone"},
        "name": name, "slug": slug, "spaceSlug": space or SPACE, "tableConfig": {"columnOrder": dims + metrics},
        "tableName": table, "verification": None, "version": 1}
    (OUT / "charts" / f"{slug}.yml").write_text(yaml.safe_dump(doc, sort_keys=True, allow_unicode=True, width=100))

def cart(x, m, split=None, **opts):
    fm = {"x": x}
    for i, f in enumerate(m if isinstance(m, list) else [m], start=1): fm[f"m{i}"] = f
    if split: fm["splitBy"] = split
    # A year-only label on a monthly or quarterly axis repeats each year on several ticks; name the month too.
    if opts.get("xTimeFormat") == "{yyyy}" and not x.endswith("_year"): opts["xTimeFormat"] = "{MMM} {yyyy}"
    return {"type": "data_app_viz", "config": {"dataAppVizSlug": "customizable-cartesian-chart",
                                                 "fieldMapping": fm, "optionValues": opts}}

def headline(value, time, label, cmp_label, fmt="percentage", color=INK, **extra):
    opts = {"colorSparklineByTrend": False, "comparisonFormat": fmt, "comparisonLabel": cmp_label, "comparisonSource": "previousPeriod",
            "comparisonDecimals": 1, "label": label, "labelTransform": "none", "showCardBorder": False, "showCardShadow": False,
            "sparklineColor": color, "valueAggregation": "latest"}
    opts.update(extra)
    return {"type": "data_app_viz", "config": {"dataAppVizSlug": "big-number-with-sparkline-trend",
                                                 "fieldMapping": {"value": value, "time": time}, "optionValues": opts}}

SUPPLIER_COLOURS = {
    "Octopus Energy": "#f050f8", "British Gas": "#0397d6", "E.ON": "#ea1b0a", "OVO": "#0a9828", "EDF": "#fe5716",
    "Scottish Power": "#9bd32c", "SSE": "#1d3c6e", "npower": "#7a5195", "Shell Energy": "#fbce07", "Bulb Energy": "#c2185b",
    "Utilita": "#00b5ad", "Utility Warehouse": "#5f259f", "Avro Energy": "#8d6e63", "Green Network Energy": "#2e7d32",
    "So Energy": "#26c6da", "Fuse Energy": "#1a1a1a", "Small suppliers": "#b0b0b0"}
SUPPLIER_GROUPS = "; ".join(f"{n}={n.lower()}={c}" for n, c in SUPPLIER_COLOURS.items())
GROUP_COLOURS = "Big six brands=big six=#1d3c6e; Newer suppliers=newer=#f050f8; Small suppliers=small=#b0b0b0"

MS, T = "fct_market_share", "fct_market_share_"
D1 = "the-supplier-market"

# ---------- Dashboard 1: the supplier market ----------
chart("big-six-share-headline", "Share held by the big six brands, latest quarter",
      "The combined share of British Gas, EDF, E.ON, npower, Scottish Power and SSE, the six brands that held nearly every household in 2004. Share of meter points, for the fuel chosen at the top. The comparison is with the quarter before. The line runs from 2004.",
      MS, [T + "quarter_start_quarter"], [T + "total_market_share"],
      headline(T + "total_market_share", T + "quarter_start_quarter", "Big six brands, {fct_market_share_quarter_start_quarter}", "points on the quarter before", fmt="raw", color="#1d3c6e"),
      D1, rules=[(T + "supplier_group", "equals", ["Big six brands"])], sorts=[(T + "quarter_start_quarter", True)])
chart("active-suppliers-headline", "Active household suppliers, latest count",
      "How many companies supply gas or electricity to households in Great Britain. The count peaked at 70 in 2018, before the 2021 gas price rise put dozens out of business. Counted once a year to 2015 and each quarter since. The comparison is with the count before.",
      "fct_active_suppliers", ["fct_active_suppliers_month_start_month"], ["fct_active_suppliers_active_suppliers"],
      headline("fct_active_suppliers_active_suppliers", "fct_active_suppliers_month_start_month", "Active suppliers, {fct_active_suppliers_month_start_month}", "on the count before", fmt="raw", color="#00b894", comparisonDecimals=0),
      D1, rules=[("fct_active_suppliers_supplies", "equals", ["Total"])], sorts=[("fct_active_suppliers_month_start_month", True)])
chart("switches-headline", "Customers who switched supplier, latest month",
      "Households that moved to a different supplier in the latest month Ofgem has published, for the fuel chosen at the top. The comparison is with the month before. The line runs from 2003.",
      "fct_switching", ["fct_switching_month_start_month"], ["fct_switching_total_switches"],
      headline("fct_switching_total_switches", "fct_switching_month_start_month", "Switches, {fct_switching_month_start_month}", "on the month before", color="#f47230", style="compact"),
      D1, sorts=[("fct_switching_month_start_month", True)])

chart("market-share-by-supplier", "Market share by supplier, each quarter since 2004",
      "Each supplier's share of household meter points in Great Britain, for the fuel chosen at the top. A line stops when a supplier leaves the market or is bought: npower joined E.ON in 2021, SSE's customers went to OVO in 2020, and Bulb (2022) and Shell Energy (2023) went to Octopus. The eight suppliers with the most customers over the years have their own line; every other supplier, including Bulb, Shell Energy and those below 1%, is added together as Other. The eight are fixed for the whole period, so Other always means the same suppliers. Its rise to 24% in 2020 is real: challengers such as Bulb, Shell Energy, Utilita and Avro, plus dozens of small suppliers, took customers from the big six, then most of them failed or were bought in the 2021 to 2022 price crisis. Click a name in the legend to hide or show it.",
      MS, [T + "quarter_start", T + "supplier"], [T + "total_market_share"],
      cart(T + "quarter_start", T + "total_market_share", T + "supplier", seriesType="line", lineWidth=2.5, smooth=True, showLegend=True, legendPosition="top",
           splitColorGroups=SUPPLIER_GROUPS, splitSort="total", splitTopN=8, xAxisType="time", xTimeFormat="{MMM} {yyyy}", xName="Quarter", yName="Share of households (%)", yRange="includeZero", m1Name="Market share"),
      D1, rules=[(T + "has_customers", "equals", [True])], sorts=[(T + "quarter_start", False)], limit=5000)
chart("market-share-by-supplier-group", "The big six brands against everyone else, since 2004",
      "The same shares added up into three groups. The big six brands are British Gas, EDF, E.ON, npower, Scottish Power and SSE. Newer suppliers are every other named supplier, such as Octopus, OVO, Bulb and Utility Warehouse. Small suppliers are those below 1%. For the fuel chosen at the top.",
      MS, [T + "quarter_start", T + "supplier_group"], [T + "total_market_share"],
      cart(T + "quarter_start", T + "total_market_share", T + "supplier_group", seriesType="area", stack="normal", areaOpacity=85, lineWidth=1, showLegend=True, legendPosition="top",
           splitColorGroups=GROUP_COLOURS, xAxisType="time", xTimeFormat="{yyyy}", xName="Quarter", yName="Share of households (%)", yMax="100", tooltipStackPercent=False, m1Name="Market share"),
      D1, sorts=[(T + "quarter_start", False)], limit=5000)
chart("market-share-latest-quarter", "Market share by supplier, latest quarter",
      "Every supplier with customers in the newest quarter Ofgem has published, largest first, for the fuel chosen at the top. Suppliers below 1% are counted together as Small suppliers.",
      MS, [T + "supplier"], [T + "total_market_share"],
      cart(T + "supplier", T + "total_market_share", seriesType="bar", orientation="horizontal", showDataLabels=True, showLegend=False, m1Color=INK, m1Name="Market share",
           xName="", yName="Share of households (%)", barBorderRadius=4, xAxisType="category"),
      D1, rules=[(T + "is_latest_quarter", "equals", [True]), (T + "has_customers", "equals", [True])], sorts=[(T + "total_market_share", True)], limit=50)
chart("share-change-five-years", "Share gained or lost over five years, by supplier",
      "Each supplier's share in the newest quarter less its share in the same quarter five years earlier, in percentage points, for the fuel chosen at the top. A supplier that has left the market shows the share it gave up, and one that entered since shows all of its share as a gain.",
      MS, [T + "supplier"], [T + "total_share_change_5y"],
      cart(T + "supplier", T + "total_share_change_5y", seriesType="bar", orientation="horizontal", showDataLabels=True, showLegend=False, m1Color="#f050f8", m1Name="Change in share",
           xName="", yName="Percentage points", barBorderRadius=4, xAxisType="category", markLineType="custom", markLineValue="0", markLineStyle="solid", markLineLabel="none"),
      D1, rules=[(T + "is_latest_quarter", "equals", [True]), (T + "supplier", "notEquals", ["Small suppliers"]), (T + "has_share_change_5y", "equals", [True])], sorts=[(T + "total_share_change_5y", True)], limit=50)
chart("active-suppliers-over-time", "Active household suppliers since 2004",
      "The number of companies supplying households in Great Britain. A dozen until 2012, 70 at the peak in 2018, then a collapse when wholesale gas prices rose in 2021 and 2022. Counted once a year to 2015 and each quarter since.",
      "fct_active_suppliers", ["fct_active_suppliers_month_start"], ["fct_active_suppliers_active_suppliers"],
      cart("fct_active_suppliers_month_start", "fct_active_suppliers_active_suppliers", seriesType="area", areaOpacity=30, lineWidth=2.5, showLegend=False, m1Color="#00b894", m1Name="Active suppliers",
           xAxisType="time", xTimeFormat="{yyyy}", xName="", yName="Active suppliers", yIntegerTicks=True, markMaxMin=False),
      D1, rules=[("fct_active_suppliers_supplies", "equals", ["Total"])], sorts=[("fct_active_suppliers_month_start", False)])
EE = "fct_supplier_entries_exits_"
chart("supplier-entries-and-exits", "Suppliers entering and leaving the market, each quarter since 2016",
      "New suppliers that started serving households each quarter, and suppliers that stopped. Most exits in 2021 and 2022 were failures, with customers moved to another supplier by Ofgem.",
      "fct_supplier_entries_exits", [EE + "quarter_start"], [EE + "supplier_entries", EE + "supplier_exits"],
      cart(EE + "quarter_start", [EE + "supplier_entries", EE + "supplier_exits"], seriesType="bar", showLegend=True, legendPosition="top", m1Color="#00b894", m2Color="#ec4647",
           m1Name="Entered", m2Name="Left", xAxisType="time", xTimeFormat="{yyyy}", xName="", yName="Suppliers", yIntegerTicks=True),
      D1, sorts=[(EE + "quarter_start", False)])
SW = "fct_switching_"
chart("switching-by-month", "Customers switching supplier, each month since 2003",
      "Households that moved supplier each month, for the fuel chosen at the top. The second line is switches to suppliers outside the large established group, which Ofgem publishes from 2010 and which shows as zero before then. Switching all but stopped in late 2021 and 2022, when no tariff was cheaper than the price cap.",
      "fct_switching", [SW + "month_start"], [SW + "total_switches", SW + "total_switches_to_other_suppliers"],
      cart(SW + "month_start", [SW + "total_switches", SW + "total_switches_to_other_suppliers"], seriesType="line", lineWidth=2, showLegend=True, legendPosition="top",
           m1Color="#f47230", m2Color="#1d3c6e", m1Name="All switches", m2Name="To newer and smaller suppliers", xAxisType="time", xTimeFormat="{MMM} {yyyy}", xName="", yName="Switches a month"),
      D1, sorts=[(SW + "month_start", False)], limit=1000)

# Customer service: Citizens Advice ratings, joined to market share on supplier and quarter
SR, R = "fct_supplier_ratings", "fct_supplier_ratings_"
CA = " Source: Citizens Advice energy supplier rating."
LARGE = ["Octopus Energy", "British Gas", "E.ON", "OVO", "EDF", "Scottish Power"]
chart("best-rated-large-supplier-headline", "Best-rated large supplier, latest quarter",
      "The highest Citizens Advice star rating, out of five, among suppliers with at least 5% of household electricity meter points in the same quarter. The figure under it is that supplier's electricity market share." + CA,
      SR, [R + "supplier", R + "quarter"], [R + "average_star_rating", T + "total_market_share"],
      {"type": "data_app_viz", "config": {"dataAppVizSlug": "big-number-with-sparkline-trend",
       "fieldMapping": {"value": R + "average_star_rating", "secondary": T + "total_market_share"},
       "optionValues": {"label": "{fct_supplier_ratings_supplier}, {fct_supplier_ratings_quarter}", "labelTransform": "none", "showComparison": False,
                        "secondaryLabel": "Share of household electricity (%)", "showCardBorder": False, "showCardShadow": False, "valueAggregation": "latest"}}},
      D1, rules=[(R + "is_latest_quarter", "equals", [True]), (T + "total_market_share", "greaterThanOrEqual", [5], "metric")],
      sorts=[(R + "average_star_rating", False)], limit=50)
chart("average-star-rating-headline", "Average star rating, latest quarter",
      "The average Citizens Advice star rating, out of five, across every supplier it rated in the quarter. The comparison is with the quarter before. The line runs from Q4 2017. Citizens Advice changed its method in Q3 2020 and Q4 2025." + CA,
      SR, [R + "quarter_start_quarter"], [R + "average_star_rating"],
      headline(R + "average_star_rating", R + "quarter_start_quarter", "Average star rating, {fct_supplier_ratings_quarter_start_quarter}", "on the quarter before", fmt="raw", color="#00b894"),
      D1, sorts=[(R + "quarter_start_quarter", True)])
chart("call-wait-headline", "Average call wait, latest quarter",
      "How long a customer waited for their supplier to answer the phone, in minutes, averaged across the suppliers Citizens Advice rated. The comparison is with the quarter before. The line runs from Q4 2017 and peaks in the 2022 energy crisis." + CA,
      SR, [R + "quarter_start_quarter"], [R + "average_call_wait_minutes"],
      headline(R + "average_call_wait_minutes", R + "quarter_start_quarter", "Call wait in minutes, {fct_supplier_ratings_quarter_start_quarter}", "on the quarter before", fmt="raw", color="#f47230", flipColors=True),
      D1, sorts=[(R + "quarter_start_quarter", True)])
chart("complaints-headline", "Complaints per 10,000 customers, latest quarter",
      "Weighted complaints to the Energy Ombudsman, the Citizens Advice consumer service and the Extra Help Unit, per 10,000 customers, averaged across the suppliers Citizens Advice rated. The comparison is with the quarter before. The line runs from Q4 2018." + CA,
      SR, [R + "quarter_start_quarter"], [R + "average_complaints_per_10000"],
      headline(R + "average_complaints_per_10000", R + "quarter_start_quarter", "Complaints per 10,000, {fct_supplier_ratings_quarter_start_quarter}", "on the quarter before", fmt="raw", color="#ec4647", flipColors=True),
      D1, sorts=[(R + "quarter_start_quarter", True)])

chart("star-rating-against-market-share", "Star rating against market share, latest quarter",
      "Each supplier's Citizens Advice star rating, out of five, against its share of household electricity meter points in the same quarter. Bigger is not better: the largest suppliers sit in the middle of the field. Suppliers below 1% of the market are left out because Ofgem does not name them." + CA,
      SR, [R + "star_rating", R + "supplier"], [T + "total_market_share"],
      cart(R + "star_rating", T + "total_market_share", R + "supplier", seriesType="scatter", symbolSize=16, showLegend=True, legendPosition="top",
           splitColorGroups=SUPPLIER_GROUPS, xAxisType="value", xName="Star rating (out of 5)", yName="Share of households (%)", yRange="includeZero", m1Name="Market share"),
      D1, rules=[(R + "is_latest_quarter", "equals", [True]), (T + "total_market_share", "greaterThan", [0], "metric")], sorts=[(T + "total_market_share", True)], limit=100)
chart("star-ratings-large-suppliers", "Star ratings of the six largest suppliers, each quarter since 2017",
      "The Citizens Advice star rating, out of five, of the six suppliers that hold most households today, one panel each. Ratings fell through the 2021 and 2022 energy crisis. British Gas went from four stars in 2017 to about two and a half and has not recovered; E.ON and Octopus Energy have. Citizens Advice changed its method in Q3 2020 and Q4 2025, so compare suppliers within a period rather than across them." + CA,
      SR, [R + "quarter_start", R + "supplier"], [R + "average_star_rating"],
      cart(R + "quarter_start", R + "average_star_rating", R + "supplier", seriesType="line", lineWidth=2.5, smooth=False, showLegend=False, layout="panels", panelColumns="3", sharedY=True,
           splitColorGroups=SUPPLIER_GROUPS, xAxisType="time", xTimeFormat="{yyyy}", xName="Quarter", yName="Star rating (out of 5)", yMin="1", yMax="5", m1Name="Star rating"),
      D1, rules=[(R + "supplier", "equals", LARGE)], sorts=[(R + "quarter_start", False)], limit=1000)
chart("call-waits-through-the-crisis", "Call waits and complaints through the energy crisis, each quarter since 2018",
      "How long customers waited for their supplier to answer the phone (minutes) and how many complained (per 10,000 customers), averaged across the suppliers Citizens Advice rated each quarter. Waits quadrupled, from under two minutes in mid-2020 to seven and a half at the end of 2022, and complaints peaked in early 2023 as bills reached their highest. Starts in Q4 2018, when Citizens Advice began publishing complaints." + CA,
      SR, [R + "quarter_start"], [R + "average_call_wait_minutes", R + "average_complaints_per_10000"],
      cart(R + "quarter_start", [R + "average_call_wait_minutes", R + "average_complaints_per_10000"], seriesType="line", lineWidth=2.5, smooth=True, showLegend=True, legendPosition="top",
           dualAxis=True, m2Right=True, m1Color="#f47230", m2Color="#ec4647", m1Name="Call wait (minutes)", m2Name="Complaints per 10,000 customers",
           xAxisType="time", xTimeFormat="{yyyy}", xName="", yName="Minutes", yRightName="Complaints per 10,000"),
      D1, rules=[(R + "quarter_start", "greaterThanOrEqual", ["2018-10-01"])], sorts=[(R + "quarter_start", False)], limit=1000)
chart("supplier-ratings-latest-quarter", "Every supplier's star rating, latest quarter",
      "The Citizens Advice star rating, out of five, of every supplier it rated in the newest quarter, best first. It rates every supplier with more than 25,000 customers on complaints, ease of contact, and billing and metering." + CA,
      SR, [R + "supplier"], [R + "average_star_rating"],
      cart(R + "supplier", R + "average_star_rating", seriesType="bar", orientation="horizontal", showDataLabels=True, showLegend=False, m1Color="#00b894", m1Name="Star rating",
           xName="", yName="Star rating (out of 5)", yMax="5", barBorderRadius=4, xAxisType="category"),
      D1, rules=[(R + "is_latest_quarter", "equals", [True])], sorts=[(R + "average_star_rating", True)], limit=50)

# ---------- Dashboard 2: prices and the price cap ----------
D2 = "prices-and-the-price-cap"
PC, TP = "fct_price_cap_costs_", "fct_tariff_prices_"
chart("price-cap-headline", "Price cap level, newest period",
      "The yearly bill for a typical household on a default tariff, for the payment method chosen at the top, in the newest cap period Ofgem has set. That period can be one that has been announced and not yet started. The comparison is with the period before.",
      "fct_price_cap_costs", [PC + "period_start_quarter"], [PC + "total_amount"],
      headline(PC + "total_amount", PC + "period_start_quarter", "Price cap from {fct_price_cap_costs_period_start_quarter}", "on the period before", color="#6a4ce2"),
      D2, rules=[(PC + "is_total", "equals", [True])], sorts=[(PC + "period_start_quarter", True)])
def price_headline(slug, name, tariff, label, desc, color):
    chart(slug, name, desc, "fct_tariff_prices", [TP + "month_start_month"], [TP + "average_annual_bill"],
          headline(TP + "average_annual_bill", TP + "month_start_month", label + ", {fct_tariff_prices_month_start_month}", "on the month before", color=color),
          D2, rules=[(TP + "price_group", "equals", ["All payment methods"]), (TP + "tariff", "equals", [tariff])], sorts=[(TP + "month_start_month", True)])
price_headline("standard-variable-tariff-headline", "Average standard variable tariff, latest month", "Average standard variable tariff (Large legacy suppliers)", "Average standard variable tariff",
               "The average yearly bill on the large established suppliers' standard variable tariffs, for a typical household taking gas and electricity. Not changed by the payment method filter.", "#1d3c6e")
price_headline("fixed-tariff-headline", "Average fixed tariff, latest month", "Average fixed tariff", "Average fixed tariff",
               "The average yearly bill on fixed tariffs on sale, for a typical household taking gas and electricity. Not changed by the payment method filter.", "#f47230")
price_headline("cheapest-tariff-headline", "Cheapest tariff on the market, latest month", "Cheapest tariff (All suppliers)", "Cheapest tariff, any supplier",
               "The yearly bill on the cheapest tariff from any supplier, for a typical household taking gas and electricity. Not changed by the payment method filter.", "#00b894")
COMPONENT_COLOURS = ("Wholesale costs=wholesale=#1d3c6e; Network costs=network=#f2a600; Policy costs=policy=#00b894; Operating costs=operating=#6a4ce2; "
                     "Debt related costs=debt=#c2185b; EBIT=ebit=#f47230; VAT=vat=#9c9c9c; Allowances=adjustment|headroom|payment method=#26c6da; Levelisation=levelisation=#8d6e63")
chart("price-cap-costs-by-period", "What the price cap is made of, each cap period",
      "The costs Ofgem adds up to set the cap, in pounds a year for a typical household, for the payment method chosen at the top. Wholesale costs are what suppliers pay for gas and electricity. Network costs pay for pipes and wires, policy costs for government schemes. EBIT is the profit suppliers are allowed. The cap was set twice a year until October 2022 and every three months since. These are the figures on Ofgem's own chart, which can differ from the cap levels quoted in the news at the time.",
      "fct_price_cap_costs", [PC + "period_start", PC + "component"], [PC + "total_amount"],
      cart(PC + "period_start", PC + "total_amount", PC + "component", seriesType="bar", stack="normal", stackTotalLabels=True, showLegend=True, legendPosition="top", legendMode="groups",
           splitColorGroups=COMPONENT_COLOURS, xAxisType="time", xTimeFormat="{MMM} {yyyy}", xName="Start of the cap period", yName="Pounds a year", m1Name="Amount"),
      D2, rules=[(PC + "is_total", "equals", [False])], sorts=[(PC + "period_start", False)], limit=2000)
chart("tariff-prices-by-month", "Tariff prices against the price cap, each month since 2012",
      "The yearly bill for a typical household taking gas and electricity: the large established suppliers' average standard variable tariff, the average fixed deal on sale, the cheapest tariff from any supplier, and the price cap. The gap between the standard variable tariffs and the cheapest tariff is what a household could save by switching. It closed in 2022, when the cheapest deals rose to meet the cap. Since 2019 the standard variable tariff has matched the cap, so its line sits under the cap line. No fixed deals were on sale for part of 2022 and 2023.",
      "fct_tariff_prices", [TP + "month_start", TP + "tariff"], [TP + "average_annual_bill"],
      cart(TP + "month_start", TP + "average_annual_bill", TP + "tariff", seriesType="line", lineWidth=2.5, showLegend=True, legendPosition="top", xAxisType="time", xTimeFormat="{MMM} {yyyy}",
           splitColorGroups="Average standard variable tariff (Large legacy suppliers)=average standard=#1d3c6e; Average fixed tariff=average fixed=#f47230; Cheapest tariff (All suppliers)=cheapest=#00b894; Default tariff cap level=default=#ec4647",
           xName="", yName="Pounds a year", m1Name="Annual bill"),
      D2, rules=[(TP + "price_group", "equals", ["All payment methods"]), (TP + "tariff", "equals", ["Average standard variable tariff (Large legacy suppliers)", "Average fixed tariff", "Cheapest tariff (All suppliers)", "Default tariff cap level"])], sorts=[(TP + "month_start", False)], limit=5000)
chart("prepayment-prices-by-month", "Prepayment prices against the prepayment cap, each month since 2016",
      "The yearly bill for a typical household that pays by prepayment meter: the market's average standard variable tariff, the cheapest prepayment tariff and the prepayment cap.",
      "fct_tariff_prices", [TP + "month_start", TP + "tariff"], [TP + "average_annual_bill"],
      cart(TP + "month_start", TP + "average_annual_bill", TP + "tariff", seriesType="line", lineWidth=2.5, showLegend=True, legendPosition="bottom", xAxisType="time", xTimeFormat="{MMM} {yyyy}",
           splitColorGroups="SVT - prepayment (market average)=svt=#1d3c6e; Cheapest tariff - prepayment (all suppliers)=cheapest=#00b894; Prepayment price cap=prepayment=#ec4647",
           xName="", yName="Pounds a year", m1Name="Annual bill"),
      D2, rules=[(TP + "price_group", "equals", ["Prepayment"])], sorts=[(TP + "month_start", False)], limit=5000)
ST = "fct_supplier_tariff_prices_"
chart("supplier-tariff-prices", "Each large supplier's standard tariff against its cheapest, Ofgem's latest snapshot",
      "For each large supplier: the average yearly bill on its standard variable tariff and on its cheapest tariff, with the cheapest tariff in the whole market as a line. A typical household taking gas and electricity. Ofgem publishes this as a snapshot with no date, and it can be a few months older than the monthly tiles above, so its figures can differ from them.",
      "fct_supplier_tariff_prices", [ST + "supplier"], [ST + "average_standard_variable_tariff", ST + "average_cheapest_tariff", ST + "average_market_cheapest_tariff"],
      cart(ST + "supplier", [ST + "average_standard_variable_tariff", ST + "average_cheapest_tariff", ST + "average_market_cheapest_tariff"], seriesType="bar", m3Type="line", m3LineStyle="dashed",
           showLegend=True, legendPosition="top", m1Color="#1d3c6e", m2Color="#00b894", m3Color="#ec4647", m1Name="Standard variable tariff", m2Name="Supplier's cheapest tariff",
           m3Name="Cheapest in the market", xAxisType="category", xName="", yName="Pounds a year", yRange="includeZero", showDataLabels=True),
      D2, sorts=[(ST + "average_standard_variable_tariff", True)])
SA = "fct_supplier_accounts_"
TARIFF_COLOURS = ("Default tariffs (3 years or more)=default tariffs (3=#1d3c6e; Default tariffs (less than 3 years)=default tariffs (l=#0397d6; "
                  "Fixed tariff - active choice=fixed=#00b894; Other non-standard variable tariffs=other=#f2a600")
def accounts(slug, name, desc, stack):
    chart(slug, name, desc, "fct_supplier_accounts", [SA + "supplier", SA + "tariff_type"], [SA + "total_accounts"],
          cart(SA + "supplier", SA + "total_accounts", SA + "tariff_type", seriesType="bar", orientation="horizontal", stack=stack, showLegend=True, legendPosition="top",
               splitColorGroups=TARIFF_COLOURS, xAxisType="category", xName="", yName="Electricity accounts" if stack == "normal" else "Share of the supplier's electricity accounts (%)",
               m1Name="Accounts", tooltipStackPercent=True, xCustomOrder="Octopus Energy,British Gas,E.ON,OVO,EDF,Scottish Power,Utility Warehouse,So Energy,Utilita"),
          D2, rules=[(SA + "fuel", "equals", ["Electricity"])], sorts=[(SA + "total_accounts", False)], limit=200)
accounts("accounts-by-tariff-type", "Electricity accounts by supplier and tariff type, latest quarter",
         "Household electricity accounts at each supplier, split by the kind of tariff they are on. Default tariffs are the ones the price cap applies to: a customer who has never chosen a deal, or whose fixed deal has ended, is on one. Prepayment customers are not counted.", "normal")
accounts("share-on-default-tariffs", "Share of each supplier's customers on each tariff type, latest quarter",
         "The same accounts as a share of each supplier's own total, so suppliers of different sizes can be compared. The dark blue share is customers who have been on a default tariff for three years or more. Prepayment customers are not counted.", "percent")


# ---------- Wholesale prices and bills ----------
D5 = "wholesale-prices-and-bills"
WP, CP, MO = "fct_wholesale_prices_", "fct_consumer_prices_", "dim_months_"
WHOLESALE = " Wholesale prices are monthly averages of day-ahead contracts, from Ofgem's wholesale market indicators."
JOINED = " The sources are joined on the month in the semantic layer, through the Energy by month table."
chart("wholesale-gas-headline", "Wholesale gas price, latest month",
      "The average price of gas bought a day ahead at Britain's National Balancing Point, in pence per therm, in the latest month Ofgem has published. The comparison is with the month before. The line runs from 2009." + WHOLESALE,
      "fct_wholesale_prices", [WP + "month_start_month"], [WP + "gas_day_ahead_price"],
      headline(WP + "gas_day_ahead_price", WP + "month_start_month", "Wholesale gas, {fct_wholesale_prices_month_start_month}", "on the month before", color="#f47230"),
      D5, rules=[(WP + "fuel", "equals", ["Gas"])], sorts=[(WP + "month_start_month", True)], space=SPACE)
chart("wholesale-electricity-headline", "Wholesale electricity price, latest month",
      "The average price of electricity bought a day ahead in Great Britain, in pounds per megawatt hour, in the latest month Ofgem has published. The comparison is with the month before. The line runs from 2010." + WHOLESALE,
      "fct_wholesale_prices", [WP + "month_start_month"], [WP + "electricity_day_ahead_price"],
      headline(WP + "electricity_day_ahead_price", WP + "month_start_month", "Wholesale electricity, {fct_wholesale_prices_month_start_month}", "on the month before", color="#1d3c6e"),
      D5, rules=[(WP + "fuel", "equals", ["Electricity"])], sorts=[(WP + "month_start_month", True)], space=SPACE)
def cpi_headline(slug, series, colour):
    chart(slug, f"Household {series.lower()} prices against 2015, latest month",
          f"The consumer price index for household {series.lower()}, where 2015 is 100, so 190 means prices nearly twice what they were in 2015. From the ONS. The comparison is with the month before. The line runs from 1988.",
          "fct_consumer_prices", [CP + "month_start_month"], [CP + "average_index_2015"],
          headline(CP + "average_index_2015", CP + "month_start_month", f"Household {series.lower()}, {{fct_consumer_prices_month_start_month}}", "on the month before", color=colour),
          D5, rules=[(CP + "series", "equals", [series])], sorts=[(CP + "month_start_month", True)], space=SPACE)
cpi_headline("household-electricity-prices-headline", "Electricity", "#6a4ce2")
cpi_headline("household-gas-prices-headline", "Gas", "#ec4647")
chart("wholesale-prices-by-month", "Wholesale gas and electricity prices, each month since 2010",
      "What suppliers pay for energy on the wholesale market, in pence per kilowatt hour so the two fuels share one scale. Electricity follows gas because gas power stations usually set Britain's electricity price. Both rose more than tenfold from 2020 to the peak in August 2022." + WHOLESALE,
      "fct_wholesale_prices", [WP + "month_start", WP + "fuel"], [WP + "average_price_p_per_kwh"],
      cart(WP + "month_start", WP + "average_price_p_per_kwh", WP + "fuel", seriesType="line", lineWidth=2.5, showLegend=True, legendPosition="top",
           splitColorGroups="Electricity=electricity=#1d3c6e; Gas=gas=#f47230", xAxisType="time", xTimeFormat="{yyyy}", xName="", yName="Pence per kWh", m1Name="Wholesale price"),
      D5, sorts=[(WP + "month_start", False)], limit=1000, space=SPACE)
chart("wholesale-gas-and-the-price-cap", "The wholesale gas price against the price cap, each month since 2019",
      "Bars are the price cap for a typical household taking gas and electricity, in pounds a year (Ofgem's retail indicators). The line is the wholesale gas price in pence per therm. The cap follows wholesale prices months later, because Ofgem sets it from prices over an earlier window: gas peaked in August 2022, the cap in October 2022. Wholesale gas has more than doubled since the end of 2025, while the cap stayed under £1,700 through September 2026. The chart ends at the latest month with both figures."
      + WHOLESALE + JOINED,
      "dim_months", [MO + "month_start"], ["fct_tariff_prices_price_cap_level", WP + "gas_day_ahead_price"],
      cart(MO + "month_start", ["fct_tariff_prices_price_cap_level", WP + "gas_day_ahead_price"], seriesType="bar", m2Type="line", dualAxis=True, m2Right=True,
           showLegend=True, legendPosition="top", m1Name="Price cap (£ a year)", m2Name="Wholesale gas (p/therm)", m1Color="#6a4ce2", m2Color="#f47230",
           xAxisType="time", xTimeFormat="{MMM} {yyyy}", xName="", yName="Pounds a year", yRightName="Pence per therm"),
      D5, rules=[(MO + "year", "greaterThanOrEqual", [2019]), ("fct_tariff_prices_price_cap_level", "notNull", [], "metric"), (WP + "gas_day_ahead_price", "notNull", [], "metric")], sorts=[(MO + "month_start", False)], limit=1000, space=SPACE)
chart("switching-and-wholesale-gas", "Customers switching supplier against the wholesale gas price, each month since 2015",
      "Bars are households that moved electricity supplier each month (Ofgem). The line is the wholesale gas price. When gas prices took off in autumn 2021, suppliers pulled their cheap deals and switching all but stopped, because no deal beat the price cap. It has come back as wholesale prices fell, to about 275,000 a month in 2026, still well below the nearly 500,000 a month of 2019."
      + WHOLESALE + JOINED,
      "dim_months", [MO + "month_start"], ["fct_switching_total_switches", WP + "gas_day_ahead_price"],
      cart(MO + "month_start", ["fct_switching_total_switches", WP + "gas_day_ahead_price"], seriesType="bar", m2Type="line", dualAxis=True, m2Right=True,
           showLegend=True, legendPosition="top", m1Name="Electricity switches", m2Name="Wholesale gas (p/therm)", m1Color="#00b894", m2Color="#f47230",
           xAxisType="time", xTimeFormat="{yyyy}", xName="", yName="Switches a month", yRightName="Pence per therm"),
      D5, rules=[(MO + "year", "greaterThanOrEqual", [2015]), ("fct_switching_fuel", "equals", ["Electricity"]), (WP + "gas_day_ahead_price", "notNull", [], "metric")],
      sorts=[(MO + "month_start", False)], limit=1000, space=SPACE)
chart("household-energy-against-all-prices", "Household energy prices against all prices, each month since 2015",
      "The consumer price index for household electricity, household gas and everything people buy, where 2015 is 100. Between January 2021 and January 2023 household electricity prices doubled and gas prices tripled, while prices in general rose about a sixth. Energy prices have fallen back since but are still far above where general prices have gone. From the ONS.",
      "fct_consumer_prices", [CP + "month_start", CP + "series"], [CP + "average_index_2015"],
      cart(CP + "month_start", CP + "average_index_2015", CP + "series", seriesType="line", lineWidth=2.5, showLegend=True, legendPosition="top",
           splitColorGroups="Electricity=electricity=#6a4ce2; Gas=gas=#ec4647; All items=all=#9c9c9c", xAxisType="time", xTimeFormat="{yyyy}", xName="", yName="Price index (2015 = 100)",
           m1Name="Price index", markLineType="custom", markLineValue="100", markLineStyle="dashed", markLineLabel="none"),
      D5, rules=[(CP + "month_start_year", "greaterThanOrEqual", ["2015-01-01"])], sorts=[(CP + "month_start", False)], limit=2000, space=SPACE)

# ---------- Britain's grid ----------
D6 = "britains-grid"
GB, GS, FD = "fct_gb_grid_daily_", "fct_gb_generation_by_source_", "fct_fr_grid_daily_"
NESO = " From NESO's historic generation mix, which counts everything supplied to Britain's grid, imports included. Supported by National Energy SO Open Data."
def gb_headline(slug, name, metric, label, cmp_label, desc, colour, fmt="percentage", **extra):
    chart(slug, name, desc + NESO, "fct_gb_grid_daily", [GB + "day_day"], [GB + metric],
          headline(GB + metric, GB + "day_day", label + ", {fct_gb_grid_daily_day_day}", cmp_label, fmt=fmt, color=colour, **extra),
          D6, rules=[(GB + "is_complete_day", "equals", [True]), (GB + "day_year", "greaterThanOrEqual", ["2026-01-01"])], sorts=[(GB + "day_day", True)], limit=400, space=SPACE)
gb_headline("gb-co2-headline", "CO2 per kWh on Britain's grid, latest day", "gb_co2_g_per_kwh", "Grams of CO2 per kWh", "g on the day before",
            "Grams of CO2 for each kilowatt hour supplied to Britain's grid on the newest complete day. The comparison is with the day before, green when CO2 fell. The line is this year.", "#ec4647", fmt="raw", flipColors=True)
gb_headline("gb-low-carbon-headline", "Low carbon share of Britain's electricity, latest day", "low_carbon_share", "Low carbon share", "on the day before",
            "The share of the newest complete day's electricity from nuclear, wind, solar, hydro and biomass. The comparison is with the day before. The line is this year.", "#00b894")
gb_headline("gb-wind-headline", "Wind share of Britain's electricity, latest day", "wind_share", "Wind share", "on the day before",
            "The share of the newest complete day's electricity from wind farms, large and small. The comparison is with the day before. The line is this year.", "#0397d6")
gb_headline("gb-gas-headline", "Gas share of Britain's electricity, latest day", "fossil_share", "Gas and coal share", "on the day before",
            "The share of the newest complete day's electricity from gas and coal. Britain has burned no coal for power since its last coal station closed in September 2024, so this is gas. The comparison is with the day before, green when the share fell. The line is this year.", "#f47230", flipColors=True)
SOURCE_COLOURS = ("Gas=gas=#f47230; Coal=coal=#4a4a4a; Nuclear=nuclear=#8f7cf7; Wind=wind=#7fd6f5; Solar=solar=#ffc24a; Hydro=hydro=#3f8cff; "
                  "Biomass=biomass=#6fd08c; Imports=imports=#c2185b; Storage=storage=#26c6da; Other=other=#b0b0b0")
chart("gb-mix-by-year", "Where Britain's electricity came from, each year since 2009",
      "Each source's share of the electricity supplied to Britain's grid in the year, with 2026 so far. Coal went from 42% of supply in 2012 to nothing after September 2024. Wind went from about 1% in 2009 to about 30%, and low carbon sources together from about a fifth to well over half. Hover a bar for the figures." + NESO,
      "fct_gb_generation_by_source", [GS + "day_year", GS + "source", GS + "source_order"], [GS + "total_gwh"],
      cart(GS + "day_year", GS + "total_gwh", GS + "source", seriesType="bar", stack="percent", showLegend=True, legendPosition="top", splitColorGroups=SOURCE_COLOURS,
           xAxisType="time", xTimeFormat="{yyyy}", xName="", yName="Share of supply (%)", m1Name="Electricity supplied (GWh)", tooltipStackPercent=True,
           xCustomOrder="Gas,Coal,Nuclear,Wind,Solar,Hydro,Biomass,Imports,Storage,Other"),
      D6, sorts=[(GS + "day_year", False), (GS + "source_order", False)], limit=1000, space=SPACE)
chart("gb-co2-by-month", "CO2 per kWh on Britain's grid, each month since 2009",
      "Grams of CO2 for each kilowatt hour supplied to Britain's grid, each month. It fell from about 460 in 2009 to about 130 in 2024 and 2025 as coal closed and wind grew, and it is higher in winter, when more gas is burned. The newest month is still filling in." + NESO,
      "fct_gb_grid_daily", [GB + "day_month"], [GB + "gb_co2_g_per_kwh"],
      cart(GB + "day_month", GB + "gb_co2_g_per_kwh", seriesType="area", areaOpacity=25, lineWidth=2, showLegend=False, m1Color="#ec4647", m1Name="g CO2 per kWh",
           xAxisType="time", xTimeFormat="{yyyy}", xName="", yName="Grams of CO2 per kWh", yRange="includeZero"),
      D6, rules=[(GB + "is_complete_day", "equals", [True])], sorts=[(GB + "day_month", False)], limit=1000, space=SPACE)
chart("gb-against-france-co2", "Britain against France: CO2 per kWh, each week since 2023",
      "Grams of CO2 for each kilowatt hour on Britain's grid (NESO) and France's (RTE's éCO2mix), a weekly average of daily figures. France's nuclear and hydro make its power about seven times cleaner: around 20 grams a kWh against 130 to 150 in Britain. Britain has not had a single day cleaner than France since 2023. Britain's days are in UK time and France's in French time."
      " The two countries are joined on the day in the semantic layer." + NESO,
      "fct_gb_grid_daily", [GB + "day_week"], [GB + "gb_co2_g_per_kwh", FD + "avg_co2_g_per_kwh"],
      cart(GB + "day_week", [GB + "gb_co2_g_per_kwh", FD + "avg_co2_g_per_kwh"], seriesType="line", lineWidth=2.5, smooth=True, showLegend=True, legendPosition="top",
           m1Name="Britain", m2Name="France", m1Color="#1d3c6e", m2Color="#f050f8", xAxisType="time", xTimeFormat="{MMM} {yyyy}", xName="", yName="Grams of CO2 per kWh", yRange="includeZero"),
      D6, rules=[(GB + "is_complete_day", "equals", [True]), (GB + "day_year", "greaterThanOrEqual", ["2023-01-01"]), (FD + "avg_co2_g_per_kwh", "notNull", [], "metric")],
      sorts=[(GB + "day_week", False)], limit=1000, space=SPACE)
chart("gb-wind-against-co2", "Windy days are clean days: wind share against CO2, each day this year",
      "Each dot is a day in 2026 on Britain's grid: how much of its electricity came from wind across, and its grams of CO2 per kWh up. The windier the day, the less gas is burned and the cleaner the power." + NESO,
      "fct_gb_grid_daily", [GB + "day_day", GB + "day_wind_share"], [GB + "gb_co2_g_per_kwh"],
      cart(GB + "day_wind_share", GB + "gb_co2_g_per_kwh", seriesType="scatter", showLegend=False, m1Color="#0397d6", m1Name="g CO2 per kWh",
           xAxisType="value", xName="Wind share of the day's electricity", yName="Grams of CO2 per kWh", yRange="includeZero"),
      D6, rules=[(GB + "is_complete_day", "equals", [True]), (GB + "day_year", "greaterThanOrEqual", ["2026-01-01"])], sorts=[(GB + "day_wind_share", False)], limit=400, space=SPACE)

# ---------- Europe's power ----------
D7 = "europes-power"
EP, ES, EW, DC = "fct_power_by_country_month_", "fct_power_by_source_", "fct_europe_wholesale_prices_", "dim_countries_"
EMBER = " From Ember's monthly electricity data, CC BY 4.0. Ember counts greenhouse gases over the whole life of the fuel, so its CO2 figures run higher than NESO's and RTE's, which count the chimney only."
EMBER_PRICES = " From Ember's European wholesale electricity prices (sourced from ENTSO-E, EMR and SEMOpx), CC BY 4.0."
LATEST_12 = " The latest 12 months are the 12 months to the newest month Ember has for the UK."
def big_number(field, label):
    return {"type": "big_number", "config": {"label": label, "selectedField": field, "showBigNumberLabel": True, "showComparison": False}}
EUROPE_FULL_YEAR = [(DC + "is_in_europe", "equals", [True]), (DC + "has_latest_12_months", "equals", [True])]
chart("europe-cleanest-grid-headline", "Europe's cleanest grid, latest 12 months",
      "The European country whose electricity released the least CO2 per kWh over the latest 12 months, among countries with all 12 months." + LATEST_12 + EMBER,
      "dim_countries", [DC + "country"], [], big_number(DC + "country", "Cleanest grid in Europe"),
      D7, rules=[(DC + "is_cleanest_in_europe", "equals", [True])], limit=1)
chart("uk-place-in-europe-headline", "The UK's place among Europe's grids, cleanest first",
      "Where the UK comes among European countries by CO2 per kWh over the latest 12 months, cleanest first, among countries with all 12 months." + LATEST_12 + EMBER,
      "dim_countries", [DC + "co2_place_in_europe"], [], big_number(DC + "co2_place_in_europe", "The UK's place, cleanest first"),
      D7, rules=[(DC + "is_uk", "equals", [True])], limit=1)
chart("europe-dirtiest-grid-headline", "Europe's dirtiest grid, latest 12 months",
      "The European country whose electricity released the most CO2 per kWh over the latest 12 months, among countries with all 12 months." + LATEST_12 + EMBER,
      "dim_countries", [DC + "country"], [], big_number(DC + "country", "Dirtiest grid in Europe"),
      D7, rules=[(DC + "is_dirtiest_in_europe", "equals", [True])], limit=1)
chart("eu-wind-solar-headline", "EU wind and solar share, latest month",
      "The share of the EU's electricity that came from wind and solar in the newest month Ember has published. The comparison is with the month before, and solar makes it swing with the seasons. The line runs from 2015." + EMBER,
      "fct_power_by_country_month", [EP + "month_start_month"], [EP + "wind_and_solar_share"],
      headline(EP + "wind_and_solar_share", EP + "month_start_month", "EU wind and solar, {fct_power_by_country_month_month_start_month}", "points on the month before", fmt="raw", color="#0397d6"),
      D7, rules=[(DC + "country_code", "equals", ["EU"]), (EP + "year", "greaterThanOrEqual", [2015])], sorts=[(EP + "month_start_month", True)], limit=200)
HIGHLIGHT = "United Kingdom=united kingdom=#1d3c6e; France=france=#f050f8; Other countries=other=#b0b0b0"
chart("europe-co2-by-country", "CO2 per kWh by European country, latest 12 months",
      "Grams of CO2 for each kilowatt hour generated over the latest 12 months, cleanest first. Iceland and Norway run on hydro, Sweden and France on nuclear and hydro, and the cleanest grids release less than a twentieth of the CO2 of the dirtiest, which still burn coal (Poland, Serbia, Bosnia). The UK, in dark blue, sits mid-table: wind and nuclear pull it down, gas pushes it up. Countries without all 12 months are left out." + LATEST_12 + EMBER,
      "fct_power_by_country_month", [DC + "country", DC + "highlight"], [EP + "co2_g_per_kwh"],
      cart(DC + "country", EP + "co2_g_per_kwh", DC + "highlight", seriesType="bar", stack="normal", orientation="horizontal", showLegend=False, showDataLabels=True,
           splitColorGroups=HIGHLIGHT, xAxisType="category", xName="", yName="Grams of CO2 per kWh", barBorderRadius=4, m1Name="g CO2 per kWh"),
      D7, rules=EUROPE_FULL_YEAR + [(EP + "is_in_latest_12_months", "equals", [True])], sorts=[(EP + "co2_g_per_kwh", False)], limit=100)
EMBER_SOURCES = ("Coal=coal=#4a4a4a; Gas=gas=#f47230; Other fossil=other fossil=#a1887f; Nuclear=nuclear=#8f7cf7; Hydro=hydro=#3f8cff; "
                 "Wind=wind=#7fd6f5; Solar=solar=#ffc24a; Bioenergy=bioenergy=#6fd08c; Other renewables=other renewables=#26c6da")
chart("europe-mix-by-country", "Where each European country's electricity came from, latest 12 months",
      "Each source's share of the electricity each country generated over the latest 12 months, in the same order as the chart above, cleanest first. Grey and orange are coal and gas. Hover a bar for the figures. Countries without all 12 months are left out." + LATEST_12 + EMBER,
      "fct_power_by_source", [DC + "country", DC + "co2_rank_in_europe", ES + "source", ES + "source_order"], [ES + "total_generation_twh"],
      cart(DC + "country", ES + "total_generation_twh", ES + "source", seriesType="bar", stack="percent", orientation="horizontal", showLegend=True, legendPosition="top",
           splitColorGroups=EMBER_SOURCES, xAxisType="category", xName="", yName="Share of generation (%)", m1Name="Electricity generated (TWh)", tooltipStackPercent=True),
      D7, rules=EUROPE_FULL_YEAR + [(ES + "is_in_latest_12_months", "equals", [True])], sorts=[(DC + "co2_rank_in_europe", False), (ES + "source_order", False)], limit=1000)
BIG_MARKETS = ["Germany", "United Kingdom", "France", "Spain", "Italy", "Poland", "Netherlands"]
MARKET_COLOURS = ("Germany=germany=#1a1a1a; United Kingdom=united kingdom=#1d3c6e; France=france=#f050f8; Spain=spain=#f2a600; Italy=italy=#00b894; "
                  "Poland=poland=#ec4647; Netherlands=netherlands=#f47230; EU=eu=#9c9c9c")
chart("europe-wind-solar-share-by-year", "Wind and solar share of electricity, Europe's biggest markets, each year since 2015",
      "The share of each country's electricity from wind and solar, each year, with 2026 so far, and the EU as a whole in grey. The Netherlands went from 8% in 2015 to nearly half, Germany from a fifth to nearly half, and the UK from 14% to about 40%, mostly wind. France stays near a sixth because nuclear already makes its power clean. Ember's EU and Italy figures start in 2016." + EMBER,
      "fct_power_by_country_month", [EP + "month_start_year", DC + "country"], [EP + "wind_and_solar_share"],
      cart(EP + "month_start_year", EP + "wind_and_solar_share", DC + "country", seriesType="line", lineWidth=2.5, showLegend=True, legendPosition="top", splitColorGroups=MARKET_COLOURS,
           xAxisType="time", xTimeFormat="{yyyy}", xName="", yName="Wind and solar share", yRange="includeZero", m1Name="Wind and solar share"),
      D7, rules=[(DC + "country", "equals", BIG_MARKETS + ["EU"]), (EP + "year", "greaterThanOrEqual", [2015])], sorts=[(EP + "month_start_year", False)], limit=1000)
chart("europe-coal-share-by-year", "Coal's share of electricity, Europe's biggest markets, each year since 2015",
      "The share of each country's electricity from coal, each year, with 2026 so far, and the EU as a whole in grey (from 2016). The UK went from nearly a quarter in 2015 to none after its last coal station closed in September 2024, and Spain from a fifth to almost none. Germany has halved its coal share to about a fifth; Poland's fell from 87% to about half." + EMBER,
      "fct_power_by_country_month", [EP + "month_start_year", DC + "country"], [EP + "coal_share"],
      cart(EP + "month_start_year", EP + "coal_share", DC + "country", seriesType="line", lineWidth=2.5, showLegend=True, legendPosition="top", splitColorGroups=MARKET_COLOURS,
           xAxisType="time", xTimeFormat="{yyyy}", xName="", yName="Coal share", yRange="includeZero", m1Name="Coal share"),
      D7, rules=[(DC + "country", "equals", BIG_MARKETS + ["EU"]), (EP + "year", "greaterThanOrEqual", [2015])], sorts=[(EP + "month_start_year", False)], limit=1000)
PRICE_MARKETS = ["Germany", "United Kingdom", "France", "Spain", "Italy", "Poland", "Norway"]
chart("europe-wholesale-prices-by-month", "Wholesale electricity prices across Europe, each month since 2015",
      "The average day-ahead wholesale price in euros per megawatt hour, each complete month. Prices mostly sat between €30 and €60 until 2021, then gas shortages after Russia invaded Ukraine sent them to between €438 and €544 in August 2022 in the UK, Germany, France and Italy. Spain and Portugal capped the gas price, and Norway's hydro kept it lower. Prices are climbing again: Germany's went from about €100 in spring 2026 to €236 in November. The UK's series starts in June 2016." + EMBER_PRICES,
      "fct_europe_wholesale_prices", [EW + "month_start", DC + "country"], [EW + "average_price_eur_per_mwh"],
      cart(EW + "month_start", EW + "average_price_eur_per_mwh", DC + "country", seriesType="line", lineWidth=2, showLegend=True, legendPosition="top",
           splitColorGroups=MARKET_COLOURS.replace("Netherlands=netherlands=#f47230", "Norway=norway=#3f8cff"), xAxisType="time", xTimeFormat="{yyyy}", xName="", yName="Euros per MWh", m1Name="Wholesale price"),
      D7, rules=[(DC + "country", "equals", PRICE_MARKETS), (EW + "is_complete_month", "equals", [True])], sorts=[(EW + "month_start", False)], limit=2000)
chart("europe-price-against-co2", "Do cleaner grids pay less? Wholesale price against CO2 per kWh, latest 12 months",
      "Bars are each country's average wholesale electricity price over the latest 12 months, cheapest first; the line is its CO2 per kWh over the same months. The cheapest markets are mostly the clean Nordic and Iberian ones, rich in hydro, wind and solar, and France, clean thanks to nuclear, is among the cheaper too. Italy, which burns a lot of gas, and the Balkans pay most. The fit is loose, because wholesale prices also follow gas prices and links to neighbours: coal-heavy Serbia and Poland sit mid-table, and Estonia is cheap but burns oil shale. Only countries with all 12 months of generation and a wholesale price."
      + LATEST_12 + " The price and the generation are joined on the country and month in the semantic layer." + EMBER_PRICES + EMBER,
      "fct_power_by_country_month", [DC + "country"], [EW + "average_price_eur_per_mwh", EP + "co2_g_per_kwh"],
      cart(DC + "country", [EW + "average_price_eur_per_mwh", EP + "co2_g_per_kwh"], seriesType="bar", m2Type="line", dualAxis=True, m2Right=True, showLegend=True, legendPosition="top",
           m1Name="Wholesale price (€/MWh)", m2Name="CO2 per kWh (g)", m1Color="#6a4ce2", m2Color="#ec4647", xAxisType="category", xName="", yName="Euros per MWh", yRightName="Grams of CO2 per kWh", xLabelRotate=45),
      D7, rules=EUROPE_FULL_YEAR + [(DC + "has_wholesale_prices", "equals", [True]), (EP + "is_in_latest_12_months", "equals", [True])], sorts=[(EW + "average_price_eur_per_mwh", False)], limit=100)
chart("uk-co2-two-ways", "Two ways to count the UK's CO2: Ember against NESO, each month since 2015",
      "Grams of CO2 per kWh on the UK's grid each month by Ember (whole UK, greenhouse gases over the whole life of the fuel) and NESO (Great Britain, the chimney only, imports included). Both fall as coal goes and wind grows, but the gap has widened, from about a sixth in 2015 to two-thirds in 2025. That is largely because Ember counts the CO2 from burning wood pellets (biomass), which NESO counts as zero, and the methane and CO2 from producing and shipping gas. Ember's UK months are joined to NESO's days in the semantic layer."
      + EMBER + NESO,
      "fct_power_by_country_month", [EP + "month_start"], [EP + "co2_g_per_kwh", GB + "gb_co2_g_per_kwh"],
      cart(EP + "month_start", [EP + "co2_g_per_kwh", GB + "gb_co2_g_per_kwh"], seriesType="line", lineWidth=2.5, showLegend=True, legendPosition="top",
           m1Name="Ember (whole life, UK)", m2Name="NESO (chimney, Great Britain)", m1Color="#1d3c6e", m2Color="#ec4647", xAxisType="time", xTimeFormat="{yyyy}", xName="", yName="Grams of CO2 per kWh", yRange="includeZero"),
      D7, rules=[(DC + "is_uk", "equals", [True]), (EP + "year", "greaterThanOrEqual", [2015])], sorts=[(EP + "month_start", False)], limit=500)

# ---------- Space ----------
(OUT / "spaces" / f"{SPACE}.space.yml").write_text(yaml.safe_dump({
    "access": {"groups": [], "inheritParentPermissions": True, "projectMemberAccessRole": None, "users": [{"email": "josh@lightdash.com", "role": "admin"}]},
    "contentType": "space", "slug": SPACE, "spaceName": "Energy", "version": 1}))

# ---------- Dashboards ----------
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
    def app(self, slug, title, h): self.tiles.append({"h": h, "properties": {"appSlug": slug, "hideTitle": False, "title": title}, "tabSlug": None, "type": "data_app", "w": 36, "x": 0, "y": self.y}); self.y += h
    def save(self, slug, name, desc, filters, space=None):
        doc = {"config": {"isAddFilterDisabled": False, "isDateZoomDisabled": True}, "contentType": "dashboard", "description": desc,
               "filters": {"dimensions": filters, "metrics": [], "tableCalculations": []}, "name": name, "ownerEmail": "josh@lightdash.com", "slug": slug, "spaceSlug": space or SPACE,
               "tabs": [], "tiles": self.tiles, "verification": None, "version": 1}
        # Always written, so upload also takes the badge off a dashboard that drops out of the story (undefined is a no-op).
        doc["verified"] = slug in VERIFIED
        (OUT / "dashboards" / f"{slug}.yml").write_text(yaml.safe_dump(doc, sort_keys=True, allow_unicode=True, width=100))

# The one place that says which dashboards carry the verified badge: every story dashboard, not About the data.
VERIFIED = {"the-supplier-market", "prices-and-the-price-cap", "wholesale-prices-and-bills", "britains-grid", "europes-power", "french-grid"}

LINKS = ("[The supplier market](../the-supplier-market/view) · [Prices and the price cap](../prices-and-the-price-cap/view) · "
         "[Wholesale prices and bills](../wholesale-prices-and-bills/view) · [Britain's grid](../britains-grid/view) · [Europe's power](../europes-power/view) · [About the data](../about-the-data/view)")
d = Dash()
d.md("Who supplies Britain's homes", "In 2004 six companies supplied nearly every home in Great Britain. This page follows what happened next: who took customers from them, how many suppliers came and went, how often households switch, and which suppliers serve their customers best. Market figures are Ofgem's, published each quarter; customer service ratings are Citizens Advice's.\n\n"
     "**Choose Electricity or Gas at the top.** Shares are of household meter points, so a home with both fuels counts once in each.\n\n" + LINKS, 4)
d.row(5, ("big-six-share-headline", "Share held by the big six brands", 12),
      ("active-suppliers-headline", "Active household suppliers", 12), ("switches-headline", "Customers who switched supplier", 12))
d.heading("Who has the customers?")
d.row(11, ("market-share-by-supplier", "Market share by supplier, each quarter since 2004", 36))
d.row(9, ("market-share-latest-quarter", "Market share by supplier, latest quarter", 18), ("share-change-five-years", "Share gained or lost over five years", 18))
d.row(8, ("market-share-by-supplier-group", "The big six brands against everyone else, since 2004", 36))
d.heading("How many suppliers are there?")
d.row(8, ("active-suppliers-over-time", "Active household suppliers since 2004", 18), ("supplier-entries-and-exits", "Suppliers entering and leaving, each quarter since 2016", 18))
d.heading("Are households switching?")
d.row(8, ("switching-by-month", "Customers switching supplier, each month since 2003", 36))
d.heading("Who serves customers best?")
d.md("About the ratings", "Citizens Advice rates every household energy supplier with more than 25,000 customers each quarter, out of five stars, on complaints, how easy it is to get in touch, and (since Q4 2025) billing and metering. "
     "The ratings are joined to Ofgem's market share on the supplier and quarter, using electricity shares whichever fuel is chosen at the top. Citizens Advice changed its method in Q3 2020 and Q4 2025 and warns against comparing overall ratings across methods. Source: Citizens Advice energy supplier rating.", 2)
d.row(5, ("best-rated-large-supplier-headline", "Best-rated large supplier", 9), ("average-star-rating-headline", "Average star rating", 9),
      ("call-wait-headline", "Average call wait", 9), ("complaints-headline", "Complaints per 10,000 customers", 9))
d.row(9, ("star-rating-against-market-share", "Star rating against market share, latest quarter", 18), ("supplier-ratings-latest-quarter", "Every supplier's star rating, latest quarter", 18))
d.row(9, ("star-ratings-large-suppliers", "Star ratings of the six largest suppliers since 2017", 18), ("call-waits-through-the-crisis", "Call waits and complaints through the energy crisis", 18))
fuel_targets = {s: False for s in ["active-suppliers-headline", "active-suppliers-over-time", "supplier-entries-and-exits",
                                   "best-rated-large-supplier-headline", "average-star-rating-headline", "call-wait-headline", "complaints-headline",
                                   "star-rating-against-market-share", "supplier-ratings-latest-quarter", "star-ratings-large-suppliers", "call-waits-through-the-crisis"]}
fuel_targets.update({s: {"fieldId": "fct_switching_fuel", "tableName": "fct_switching"} for s in ["switches-headline", "switching-by-month"]})
d.save(D1, "The supplier market", "Who supplies gas and electricity to homes in Great Britain, how that has changed since 2004, how often households switch, and how well each supplier serves its customers.",
       [{"label": "Fuel", "operator": "equals", "target": {"fieldId": T + "fuel", "tableName": MS}, "tileTargets": fuel_targets, "values": ["Electricity"], "singleValue": True, "required": True}])

d = Dash()
d.md("What households pay", "The price cap limits what a supplier can charge a household on a default tariff. This page shows the cap, what it is made of, how it compares with the deals on sale, and which suppliers' customers are still on default tariffs. Bills are for a typical household taking gas and electricity, in pounds a year.\n\n"
     "**Choose a payment method at the top** to change the price cap tiles. The tariff price tiles are not split by payment method.\n\n" + LINKS, 4)
d.row(5, ("price-cap-headline", "Price cap level", 9), ("standard-variable-tariff-headline", "Average standard variable tariff", 9),
      ("fixed-tariff-headline", "Average fixed tariff", 9), ("cheapest-tariff-headline", "Cheapest tariff on the market", 9))
d.heading("What is the price cap made of?")
d.row(11, ("price-cap-costs-by-period", "What the price cap is made of, each cap period", 36))
d.heading("How do the deals on sale compare?")
d.row(10, ("tariff-prices-by-month", "Tariff prices against the price cap, each month since 2012", 36))
d.row(8, ("supplier-tariff-prices", "Each large supplier's standard tariff against its cheapest", 18), ("prepayment-prices-by-month", "Prepayment prices against the prepayment cap", 18))
d.heading("Who is still on a default tariff?")
d.row(9, ("accounts-by-tariff-type", "Electricity accounts by supplier and tariff type", 18), ("share-on-default-tariffs", "Share of each supplier's customers on each tariff type", 18))
others = [t["tileSlug"] for t in d.tiles if t["type"] == "saved_chart" and not t["tileSlug"].startswith("price-cap")]
d.save(D2, "Prices and the price cap", "The energy price cap, what it is made of, how it compares with the tariffs on sale, and who is still on a default tariff.",
       [{"label": "Payment method", "operator": "equals", "target": {"fieldId": PC + "payment_method", "tableName": "fct_price_cap_costs"}, "tileTargets": {s: False for s in others},
         "values": ["Direct Debit"], "singleValue": True, "required": True}])

d = Dash()
d.md("About this project", "The supplier market and the price cap come from Ofgem's [retail market indicators](https://www.ofgem.gov.uk/retail-market-indicators), updated each quarter. "
     "Wholesale prices come from Ofgem's [wholesale market indicators](https://www.ofgem.gov.uk/wholesale-market-indicators), household price indices from the [ONS](https://www.ons.gov.uk/economy/inflationandpriceindices), "
     "and Britain's generation mix and carbon intensity from [NESO](https://www.neso.energy/data-portal/historic-generation-mix), every half hour since 2009. France's grid comes from RTE's éCO2mix. Europe's generation, emissions and wholesale prices come from [Ember](https://ember-energy.org/data/monthly-electricity-data). Supplier star ratings, call waits and complaints come from the [Citizens Advice energy supplier rating](https://www.citizensadvice.org.uk/policy/publications/historic-star-rating-data/). A weekly job checks each source for a new edition and reloads it.\n\n"
     "**How the sources join.** The joins are in the semantic layer. Energy by month joins tariff prices, switching, wholesale prices, consumer prices and Britain's grid on the month. Britain's grid by day joins France's grid on the day. Supplier ratings join electricity market share on the supplier and quarter. Electricity by country (Ember) joins the Countries hub, European wholesale prices on the country and month, and Britain's and France's grids on the month. Lightdash keeps each source's totals right across the joins.\n\n"
     "Sources: Ofgem retail and wholesale market indicators, and the Office for National Statistics, licensed under the Open Government Licence v3.0 (Ofgem says some indicators reproduce other organisations' data with permission). "
     "Supported by National Energy SO Open Data. RTE éCO2mix, via ODRÉ, Licence Ouverte v2.0. Ember monthly electricity data and European wholesale electricity prices, CC BY 4.0. Citizens Advice energy supplier rating, © Citizens Advice: not openly licensed; its website terms reserve copyright, and Lightdash shows the ratings with credit to Citizens Advice.\n\n" + LINKS, 9)
d.row(8, ("data-sources-and-loads", "Sources, licences and latest loads", 36))
d.save("about-the-data", "About the data", "Where the data comes from, its licence, which edition is loaded and when it was last loaded.", [])

d = Dash()
d.md("From the wholesale market to the bill", "What suppliers pay for gas and electricity on the wholesale market, how that reaches the price cap months later, what it did to switching, and how household energy prices have moved against prices in general. "
     "Wholesale prices are Ofgem's, household price indices the ONS's.\n\n" + LINKS, 4)
d.row(5, ("wholesale-gas-headline", "Wholesale gas price", 9), ("wholesale-electricity-headline", "Wholesale electricity price", 9),
      ("household-electricity-prices-headline", "Household electricity prices", 9), ("household-gas-prices-headline", "Household gas prices", 9))
d.heading("What does energy cost on the wholesale market?")
d.row(9, ("wholesale-prices-by-month", "Wholesale gas and electricity prices, each month since 2010", 36))
d.heading("How do wholesale prices reach households?")
d.row(10, ("wholesale-gas-and-the-price-cap", "The wholesale gas price against the price cap", 36))
d.row(9, ("switching-and-wholesale-gas", "Switching against the wholesale gas price", 18), ("household-energy-against-all-prices", "Household energy prices against all prices", 18))
d.save(D5, "Wholesale prices and bills", "Wholesale gas and electricity prices, how they reach the price cap, what they did to switching, and household energy prices against prices in general.", [])

d = Dash()
d.md("Britain's grid", "Where Britain's electricity comes from and how clean it is, every half hour since 2009, from the National Energy System Operator, and how it compares with France next door. "
     "Figures are for everything supplied to the national grid, imports included.\n\n" + LINKS, 4)
d.row(5, ("gb-co2-headline", "CO2 per kWh", 9), ("gb-low-carbon-headline", "Low carbon share", 9), ("gb-wind-headline", "Wind share", 9), ("gb-gas-headline", "Gas and coal share", 9))
d.heading("How has Britain's electricity changed?")
d.row(10, ("gb-mix-by-year", "Where Britain's electricity came from, each year since 2009", 36))
d.row(9, ("gb-co2-by-month", "CO2 per kWh, each month since 2009", 18), ("gb-wind-against-co2", "Windy days are clean days", 18))
d.heading("How does Britain compare with France?")
d.row(9, ("gb-against-france-co2", "Britain against France: CO2 per kWh, each week since 2023", 36))
d.save(D6, "Britain's grid", "Where Britain's electricity comes from, how clean it is since 2009, and how it compares with France.", [])

d = Dash()
d.md("Europe's power", "How Europe makes its electricity, how clean it is and what it costs, country by country, from the energy think tank Ember. "
     "Britain and France, which have their own grid pages here, are picked out in each chart. Ember's figures are monthly: most European countries from 2015, wholesale prices from 2015 (the UK from June 2016).\n\n"
     "Ember counts greenhouse gases over the whole life of the fuel, so its CO2 per kWh is higher than the figures on Britain's grid page. Source: Ember, CC BY 4.0.\n\n" + LINKS, 5)
d.row(5, ("europe-cleanest-grid-headline", "Cleanest grid in Europe", 9), ("uk-place-in-europe-headline", "The UK's place, cleanest first", 9),
      ("europe-dirtiest-grid-headline", "Dirtiest grid in Europe", 9), ("eu-wind-solar-headline", "EU wind and solar share", 9))
d.heading("Whose electricity is cleanest?")
d.row(14, ("europe-co2-by-country", "CO2 per kWh by country, latest 12 months", 14), ("europe-mix-by-country", "Where each country's electricity came from, latest 12 months", 22))
d.heading("How fast is coal going, and wind and solar coming?")
d.row(9, ("europe-wind-solar-share-by-year", "Wind and solar share, biggest markets, each year since 2015", 18), ("europe-coal-share-by-year", "Coal's share, biggest markets, each year since 2015", 18))
d.heading("What does power cost across Europe?")
d.row(9, ("europe-wholesale-prices-by-month", "Wholesale electricity prices, each month since 2015", 36))
d.row(10, ("europe-price-against-co2", "Do cleaner grids pay less?", 36))
d.heading("Counting Britain's CO2")
d.row(8, ("uk-co2-two-ways", "Two ways to count the UK's CO2: Ember against NESO", 36))
d.save(D7, "Europe's power", "How Europe makes its electricity, how clean it is and what it costs, country by country, from Ember, with Britain and France picked out.", [])

# ---------- French grid (its own space) ----------
FR_SPACE, D4 = "french-grid", "french-grid"
(OUT / "spaces" / f"{FR_SPACE}.space.yml").write_text(yaml.safe_dump({
    "access": {"groups": [], "inheritParentPermissions": True, "projectMemberAccessRole": None, "users": [{"email": "josh@lightdash.com", "role": "admin"}]},
    "contentType": "space", "slug": FR_SPACE, "spaceName": "French grid", "version": 1}))
FG = "fct_fr_grid_"
chart("fr-co2-by-half-hour", "CO2 per kWh through the latest day, France",
      "Grams of CO2 released for each kilowatt hour generated in France, every half hour of the newest complete day, in French time. The lower the line, the cleaner the power. From RTE's éCO2mix.",
      "fct_fr_grid", [FG + "local_time"], [FG + "avg_co2_g_per_kwh"],
      cart(FG + "local_time", FG + "avg_co2_g_per_kwh", seriesType="area", areaOpacity=25, lineWidth=2.5, smooth=True, showLegend=False, m1Color="#f050f8",
           m1Name="CO2 per kWh", xName="Time of day in France", yName="Grams of CO2 per kWh", yRange="includeZero", xAxisType="category"),
      D4, rules=[(FG + "is_latest_day", "equals", [True])], sorts=[(FG + "local_time", False)], limit=60, space=FR_SPACE)
chart("fr-mix-by-half-hour", "Where France's power came from through the latest day",
      "Average output from nuclear, hydro, wind and solar in France for each half hour of the newest complete day, in megawatts and French time. From RTE's éCO2mix.",
      "fct_fr_grid", [FG + "local_time"], [FG + "avg_nuclear_mw", FG + "avg_hydro_mw", FG + "avg_wind_mw", FG + "avg_solar_mw"],
      cart(FG + "local_time", [FG + "avg_nuclear_mw", FG + "avg_hydro_mw", FG + "avg_wind_mw", FG + "avg_solar_mw"], seriesType="area", stack="normal", areaOpacity=85, lineWidth=1,
           showLegend=True, legendPosition="top", m1Name="Nuclear", m2Name="Hydro", m3Name="Wind", m4Name="Solar", m1Color="#8f7cf7", m2Color="#3f8cff", m3Color="#7fd6f5", m4Color="#ffc24a",
           xName="Time of day in France", yName="Megawatts", xAxisType="category"),
      D4, rules=[(FG + "is_latest_day", "equals", [True])], sorts=[(FG + "local_time", False)], limit=60, space=FR_SPACE)
CLOCK = [FG + "avg_nuclear_mw", FG + "avg_hydro_mw", FG + "avg_wind_mw", FG + "avg_solar_mw", FG + "avg_bioenergy_mw", FG + "avg_gas_mw"]
chart("fr-day-mix-clock", "The latest day as a clock: France's power by source",
      "The newest complete day drawn as a 24-hour clock, midnight at the top. Each slice is a half hour in French time, stacked outwards by source, so the width of the band shows how much power France was making. The figure in the middle is the day's average CO2 per kWh. Hover a slice for that half hour. From RTE's éCO2mix.",
      "fct_fr_grid", [FG + "local_time"], CLOCK + [FG + "avg_co2_g_per_kwh"],
      {"type": "data_app_viz", "config": {"dataAppVizSlug": "day-mix-clock",
                                           "fieldMapping": {"time": FG + "local_time", "values": CLOCK, "centre": FG + "avg_co2_g_per_kwh"},
                                           "optionValues": {"showLegend": True, "centreSummary": "average", "centreCaption": "g CO2 per kWh", "holeSize": 42,
                                                            "seriesColours": "#8f7cf7, #3f8cff, #7fd6f5, #ffc24a, #6fd08c, #ff7a59"}}},
      D4, rules=[(FG + "is_latest_day", "equals", [True])], sorts=[(FG + "local_time", False)], limit=60, space=FR_SPACE)
d = Dash()
d.md("France's grid, half hour by half hour", "France's electricity system from RTE's éCO2mix: what the country is using, where the power comes from and how clean it is, for the newest complete day. "
     "The data apps in this space let you replay any day since 2023 and find the cleanest time to plug in.\n\nSource: RTE éCO2mix, via ODRÉ. Licence Ouverte v2.0.", 3)
d.row(11, ("fr-day-mix-clock", "The latest day as a clock", 14), ("fr-co2-by-half-hour", "CO2 per kWh through the latest day", 22))
d.row(8, ("fr-mix-by-half-hour", "Where the power came from", 36))
d.row(9, ("gb-against-france-co2", "France against Britain: CO2 per kWh, each week since 2023", 36))
d.heading("Try it: when is the cleanest time to plug in?")
d.app("when-to-plug-in", "When to plug in", 22)
d.save(D4, "French grid", "France's electricity through the newest complete day: how clean it is and where it comes from.", [], space=FR_SPACE)
print(len(list((OUT / "charts").glob("*.yml"))), "charts")
