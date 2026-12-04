"""Writes the charts, dashboards and spaces in this folder. Change this script, not the YAML files.

Run it with `make content`. `charts/data-sources-and-loads.yml` is kept by hand. Helpers are in content_kit.py.
"""
from content_kit import Dash, about_dashboard, cart, chart, headline, space, start, table_config

SPACE = "consultancy-about"
D_MARKET, D_GOV, D_FIRMS = "the-consulting-market", "consulting-for-the-us-government", "the-listed-consultancies"

BLUE, TEAL, GOLD, PURPLE, ORANGE, RED, GREY, INK = "#3b6fb6", "#1a9e8f", "#d4a017", "#7b4fa8", "#e07b39", "#c0392b", "#9aa5b1", "#2c3e50"
INDUSTRY_COLOURS = (f"Management=management={BLUE}; IT=it={TEAL}; "
                    f"Engineering=engineering={GOLD}; Accounting=accounting={PURPLE}")

IQ, IM = "fct_industry_quarters", "fct_industry_months"
Q, M = IQ + "_", IM + "_"
IND = "dim_industries_short_name"
FOUR = (IQ + "_naics", "notEquals", ["54"])
FOUR_M = (IM + "_naics", "notEquals", ["54"])
MGMT_Q = (IQ + "_naics", "equals", ["5416"])
MGMT_M = (IM + "_naics", "equals", ["5416"])
HAS_REVENUE = (Q + "has_revenue", "equals", [True])
SINCE_2010_Q = (Q + "quarter_quarter", "inBetween", ["2010-01-01", "2100-01-01"])
SINCE_2010_M = (M + "month_month", "inBetween", ["2010-01-01", "2100-01-01"])

CENSUS = " Revenue from the US Census Bureau's Quarterly Services Survey, in dollars of the day, not seasonally adjusted."
BLS = " From the US Bureau of Labor Statistics, not seasonally adjusted; the newest two months are preliminary."
SPEND = " From USAspending.gov: money federal agencies committed to contracts, by the industry code on the contract."
SEC = " From the firms' 10-Q and 10-K filings with the SEC; fiscal quarters are placed in the calendar quarter holding their midpoint."

start()
space(SPACE, "Consultancy")

# ---------- The consulting market ----------
chart("management-consulting-revenue-headline", "Management consulting revenue, latest quarter",
      "Revenue of US management, scientific and technical consulting firms (NAICS 5416) in the newest quarter Census has published, against the quarter before, with every quarter since 2010 as the line." + CENSUS,
      [Q + "quarter_quarter"], [Q + "total_revenue"],
      headline(Q + "total_revenue", Q + "quarter_quarter", "Revenue, {fct_industry_quarters_quarter_quarter}", "vs last quarter", color=BLUE),
      table=IQ, dash=D_MARKET, space=SPACE, rules=[MGMT_Q, HAS_REVENUE, SINCE_2010_Q], sorts=[(Q + "quarter_quarter", True)])
chart("management-consulting-jobs-headline", "People employed in management consulting, latest month",
      "People employed by US management, scientific and technical consulting firms (NAICS 5416) in the newest month, against the month before." + BLS,
      [M + "month_month"], [M + "total_employees"],
      headline(M + "total_employees", M + "month_month", "Jobs, {fct_industry_months_month_month}", "vs last month", color=TEAL),
      table=IM, dash=D_MARKET, space=SPACE, rules=[MGMT_M, SINCE_2010_M, (M + "employees", "notNull", [])], sorts=[(M + "month_month", True)])
chart("management-consulting-pay-headline", "Average hourly pay in management consulting, latest month",
      "Average hourly earnings of all employees of US management consulting firms (NAICS 5416) in the newest month, against the month before." + BLS,
      [M + "month_month"], [M + "hourly_pay"],
      headline(M + "hourly_pay", M + "month_month", "Hourly pay, {fct_industry_months_month_month}", "vs last month", color=GOLD),
      table=IM, dash=D_MARKET, space=SPACE, rules=[MGMT_M, SINCE_2010_M, (M + "average_hourly_earnings", "notNull", [])], sorts=[(M + "month_month", True)])
chart("management-consulting-prices-headline", "What management consultants charge, latest month",
      "The BLS producer price index for management consulting services (NAICS 541610), which tracks what firms charge for the same work over time, in the newest month against the month before. The line starts in January 2021, after a break in the BLS series." + BLS,
      [M + "month_month"], [M + "price_index"],
      headline(M + "price_index", M + "month_month", "Price index, {fct_industry_months_month_month}", "vs last month", color=PURPLE, comparisonFormat="percentage"),
      table=IM, dash=D_MARKET, space=SPACE, rules=[MGMT_M, (M + "month_month", "inBetween", ["2021-01-01", "2100-01-01"]), (M + "producer_price_index", "notNull", [])], sorts=[(M + "month_month", True)])

chart("revenue-by-industry-by-quarter", "Revenue of US consulting industries each quarter, since 2010",
      "Quarterly revenue of the four consulting industries. IT consulting (computer systems design) is the largest; accounting peaks every first quarter with tax season." + CENSUS,
      [Q + "quarter_quarter", IND], [Q + "total_revenue"],
      cart(Q + "quarter_quarter", Q + "total_revenue", IND, seriesType="line", showLegend=True, legendPosition="top", xAxisType="time",
           xTimeFormat="{yyyy}", xName="Quarter", yName="Revenue", splitColorGroups=INDUSTRY_COLOURS),
      table=IQ, dash=D_MARKET, space=SPACE, rules=[FOUR, HAS_REVENUE, SINCE_2010_Q], sorts=[(Q + "quarter_quarter", False)], limit=1000)
chart("revenue-growth-by-industry", "Revenue growth on the same quarter a year before, by industry",
      "How much each consulting industry's revenue grew against the same quarter a year before, which removes the seasonal pattern. Growth peaked after the pandemic and has slowed since." + CENSUS,
      [Q + "quarter_quarter", IND], [Q + "revenue_growth"],
      cart(Q + "quarter_quarter", Q + "revenue_growth", IND, seriesType="line", showLegend=True, legendPosition="top", xAxisType="time",
           xTimeFormat="{yyyy}", xName="Quarter", yName="Growth", splitColorGroups=INDUSTRY_COLOURS),
      table=IQ, dash=D_MARKET, space=SPACE, rules=[FOUR, HAS_REVENUE, (Q + "quarter_quarter", "inBetween", ["2011-01-01", "2100-01-01"])],
      sorts=[(Q + "quarter_quarter", False)], limit=1000)
chart("government-share-of-revenue-by-industry", "Share of revenue paid by government, by industry",
      "Revenue from federal, state and local government as a share of each industry's revenue in the same quarter. IT consulting leans most on government (about three tenths of revenue), then engineering, then management consulting; accounting barely at all. Gaps are quarters Census withheld. Census publishes who pays a quarter after total revenue." + CENSUS,
      [Q + "quarter_quarter", IND], [Q + "government_share_of_revenue"],
      cart(Q + "quarter_quarter", Q + "government_share_of_revenue", IND, seriesType="line", showLegend=True, legendPosition="top", xAxisType="time",
           xTimeFormat="{yyyy}", xName="Quarter", yName="Share paid by government", splitColorGroups=INDUSTRY_COLOURS),
      table=IQ, dash=D_MARKET, space=SPACE, rules=[FOUR, (Q + "revenue_from_governments_usd", "notNull", []), SINCE_2010_Q],
      sorts=[(Q + "quarter_quarter", False)], limit=1000)
chart("jobs-by-industry-by-month", "People employed in US consulting industries each month, since 2010",
      "People employed by firms in each consulting industry, each month." + BLS,
      [M + "month_month", IND], [M + "total_employees"],
      cart(M + "month_month", M + "total_employees", IND, seriesType="line", showLegend=True, legendPosition="top", xAxisType="time",
           xTimeFormat="{yyyy}", xName="Month", yName="Employees", splitColorGroups=INDUSTRY_COLOURS),
      table=IM, dash=D_MARKET, space=SPACE, rules=[FOUR_M, SINCE_2010_M, (M + "employees", "notNull", [])], sorts=[(M + "month_month", False)], limit=2000)
chart("revenue-per-employee-by-industry", "Revenue per employee, yearly rate, by industry",
      "Each quarter's revenue divided by the average number of people employed, multiplied by four, so it reads as a year. A rough productivity measure: it rises with prices as well as with output." + CENSUS + " Employees from BLS.",
      [Q + "quarter_quarter", IND], [Q + "revenue_per_employee"],
      cart(Q + "quarter_quarter", Q + "revenue_per_employee", IND, seriesType="line", showLegend=True, legendPosition="top", xAxisType="time",
           xTimeFormat="{yyyy}", xName="Quarter", yName="Revenue per employee", splitColorGroups=INDUSTRY_COLOURS),
      table=IQ, dash=D_MARKET, space=SPACE, rules=[FOUR, HAS_REVENUE, SINCE_2010_Q, (Q + "has_whole_quarter_of_jobs", "equals", [True])],
      sorts=[(Q + "quarter_quarter", False)], limit=1000)
chart("pay-and-prices-in-management-consulting", "Pay growth and price growth in management consulting, since 2022",
      "Average hourly pay and the producer price index for management consulting, each against the same month a year before. When prices rise faster than pay, firms' margins tend to widen. Starts in 2022 because the BLS price index has a break in January 2021 that would show as a false 18% jump." + BLS,
      [M + "month_month"], [M + "pay_growth", M + "price_growth"],
      cart(M + "month_month", [M + "pay_growth", M + "price_growth"], seriesType="line", showLegend=True, legendPosition="top",
           xAxisType="time", xTimeFormat="{yyyy}", xName="Month", yName="Growth on a year before"),
      table=IM, dash=D_MARKET, space=SPACE, rules=[MGMT_M, (M + "month_month", "inBetween", ["2022-01-01", "2100-01-01"]), (M + "producer_price_index", "notNull", [])],
      sorts=[(M + "month_month", False)], limit=2000)
chart("hourly-pay-by-industry-by-month", "Average hourly pay by industry, each month",
      "Average hourly earnings of all employees in each consulting industry, in dollars of the day. IT consulting pays the most per hour." + BLS,
      [M + "month_month", IND], [M + "hourly_pay"],
      cart(M + "month_month", M + "hourly_pay", IND, seriesType="line", showLegend=True, legendPosition="top", xAxisType="time",
           xTimeFormat="{yyyy}", xName="Month", yName="Hourly pay", splitColorGroups=INDUSTRY_COLOURS),
      table=IM, dash=D_MARKET, space=SPACE, rules=[FOUR_M, SINCE_2010_M, (M + "average_hourly_earnings", "notNull", [])], sorts=[(M + "month_month", False)], limit=2000)

# ---------- Consulting for the US government ----------
A, R, FY = "fct_federal_agencies", "fct_federal_recipients", "fct_firm_years"
AG, RE, Y = A + "_", R + "_", FY + "_"
chart("federal-consulting-by-year-by-industry", "Federal contract spending on consulting each year, by industry",
      "Money US federal agencies committed each federal year (October to September) to contracts coded to the four consulting industries. The newest year is only part way through." + SPEND,
      [AG + "fiscal_year", IND], [AG + "federal_obligations"],
      cart(AG + "fiscal_year", AG + "federal_obligations", IND, seriesType="bar", stack="normal", showLegend=True, legendPosition="top",
           xAxisType="category", xName="Federal year", yName="Contract spending", splitColorGroups=INDUSTRY_COLOURS),
      table=A, dash=D_GOV, space=SPACE, sorts=[(AG + "fiscal_year", False)], limit=1000)
chart("federal-consulting-by-month", "Federal contract spending on consulting each month, since 2015",
      "Money committed to consulting contracts each month. September, the last month of the federal year, is always the largest, as agencies commit what is left of their budgets." + SPEND,
      [M + "month_month", IND], [M + "federal_obligations"],
      cart(M + "month_month", M + "federal_obligations", IND, seriesType="bar", stack="normal", showLegend=True, legendPosition="top",
           xAxisType="time", xTimeFormat="{MMM} {yyyy}", xName="Month", yName="Contract spending", splitColorGroups=INDUSTRY_COLOURS),
      table=IM, dash=D_GOV, space=SPACE, rules=[FOUR_M, (M + "month_month", "inBetween", ["2015-01-01", "2100-01-01"]), (M + "federal_obligations_usd", "notNull", []), (M + "is_complete_month", "equals", [True])],
      sorts=[(M + "month_month", False)], limit=2000)
chart("agencies-buying-consulting-last-year", "Agencies buying the most consulting, last full federal year",
      "The departments and agencies that committed the most money to consulting contracts (all four industries) in the last complete federal year. Defense buys the most." + SPEND,
      [AG + "agency"], [AG + "federal_obligations"],
      cart(AG + "agency", AG + "federal_obligations", seriesType="bar", xAxisType="category", xName="Agency", yName="Contract spending", orientation="horizontal"),
      table=A, dash=D_GOV, space=SPACE, rules=[(AG + "is_last_full_fiscal_year", "equals", [True])],
      sorts=[(AG + "federal_obligations", True)], limit=12)
chart("largest-federal-consulting-contractors", "The 25 largest federal consulting contractors, last full federal year",
      "The contractors federal agencies committed the most to under the four consulting industry codes in the last complete federal year, with the firm they belong to where it is one in this project. Engineering services include naval and weapons design work, so shipbuilders and defence firms sit near the top." + SPEND,
      [RE + "recipient", "dim_firms_firm", IND], [RE + "federal_obligations"],
      table_config({RE + "recipient": "Contractor", "dim_firms_firm": "Firm", IND: "Industry", RE + "federal_obligations": "Contract spending"}),
      table=R, dash=D_GOV, space=SPACE, rules=[(RE + "is_last_full_fiscal_year", "equals", [True])], sorts=[(RE + "federal_obligations", True)], limit=25)
chart("federal-consulting-by-firm-by-year", "Federal consulting contracts to the largest firms each year",
      "Money federal agencies committed each federal year to five of the largest consultancies on contracts under the four consulting industry codes, adding up each firm's subsidiaries. Booz Allen has led since 2014." + SPEND,
      [Y + "fiscal_year", "dim_firms_firm"], [Y + "federal_obligations"],
      cart(Y + "fiscal_year", Y + "federal_obligations", "dim_firms_firm", seriesType="line", showLegend=True, legendPosition="top",
           xAxisType="category", xName="Federal year", yName="Contract spending"),
      table=FY, dash=D_GOV, space=SPACE, rules=[("dim_firms_firm_key", "equals", ["booz_allen", "leidos", "caci", "deloitte", "accenture"]),
                                                (Y + "is_current_fiscal_year", "equals", [False])],
      sorts=[(Y + "fiscal_year", False)], limit=1000)
chart("big-four-and-strategy-firms-federal-consulting", "Federal consulting contracts to the Big Four and strategy firms",
      "Money federal agencies committed each federal year to Deloitte, KPMG, EY, PwC, McKinsey and Boston Consulting Group on consulting contracts. Deloitte is by far the largest." + SPEND,
      [Y + "fiscal_year", "dim_firms_firm"], [Y + "federal_obligations"],
      cart(Y + "fiscal_year", Y + "federal_obligations", "dim_firms_firm", seriesType="bar", stack="normal", showLegend=True, legendPosition="top",
           xAxisType="category", xName="Federal year", yName="Contract spending"),
      table=FY, dash=D_GOV, space=SPACE, rules=[("dim_firms_kind", "equals", ["Big Four", "Strategy consulting"]), (Y + "is_current_fiscal_year", "equals", [False])],
      sorts=[(Y + "fiscal_year", False)], limit=1000)

# ---------- The listed consultancies ----------
FQ = "fct_firm_quarters"
FQ_ = FQ + "_"
for slug, name, keys, note in (
        ("government-consultancies-revenue-by-quarter", "Revenue of the government consultancies each quarter, since 2012",
         ["booz_allen", "caci", "saic", "leidos"], "Booz Allen, CACI, SAIC and Leidos, which earn most of their revenue from the US government. Leidos jumped in 2016 when it bought Lockheed Martin's IT business."),
        ("advisory-consultancies-revenue-by-quarter", "Revenue of the advisory and IT consultancies each quarter, since 2012",
         ["gartner", "epam", "fti", "huron", "icf"], "Gartner, EPAM, FTI Consulting, Huron and ICF, which sell mostly to businesses.")):
    chart(slug, name, "Quarterly revenue. " + note + SEC,
          [FQ_ + "quarter_quarter", "dim_firms_firm"], [FQ_ + "total_revenue"],
          cart(FQ_ + "quarter_quarter", FQ_ + "total_revenue", "dim_firms_firm", seriesType="line", showLegend=True, legendPosition="top",
               xAxisType="time", xTimeFormat="{yyyy}", xName="Quarter", yName="Revenue"),
          table=FQ, dash=D_FIRMS, space=SPACE, rules=[("dim_firms_firm_key", "equals", keys), (FQ_ + "quarter_quarter", "inBetween", ["2012-01-01", "2100-01-01"])],
          sorts=[(FQ_ + "quarter_quarter", False)], limit=2000)
chart("accenture-revenue-by-quarter", "Accenture revenue each quarter, since 2012",
      "Accenture's quarterly revenue. Its fiscal year ends in August, so its quarter to November counts as October to December." + SEC,
      [FQ_ + "quarter_quarter"], [FQ_ + "total_revenue"],
      cart(FQ_ + "quarter_quarter", FQ_ + "total_revenue", seriesType="bar", xAxisType="time", xTimeFormat="{yyyy}", xName="Quarter", yName="Revenue"),
      table=FQ, dash=D_FIRMS, space=SPACE, rules=[("dim_firms_firm_key", "equals", ["accenture"]), (FQ_ + "quarter_quarter", "inBetween", ["2012-01-01", "2100-01-01"])],
      sorts=[(FQ_ + "quarter_quarter", False)], limit=500)
chart("listed-consultancies-growth-latest-quarter", "Revenue growth of the listed consultancies, latest quarter",
      "Each firm's revenue in its latest reported quarter, against the same quarter a year before." + SEC,
      ["dim_firms_firm"], [FQ_ + "revenue_growth"],
      cart("dim_firms_firm", FQ_ + "revenue_growth", seriesType="bar", xAxisType="category", xName="Firm", yName="Growth on a year before", orientation="horizontal"),
      table=FQ, dash=D_FIRMS, space=SPACE, rules=[(FQ_ + "quarters_back", "equals", [1])], sorts=[(FQ_ + "revenue_growth", True)], limit=20)
chart("listed-consultancies-operating-margin", "Operating margin of the listed consultancies, last four quarters",
      "Operating income as a share of revenue over each firm's last four reported quarters. Research and advisory firms (Gartner) and pure advisory firms run higher margins than government contractors." + SEC,
      ["dim_firms_firm"], [FQ_ + "operating_margin"],
      cart("dim_firms_firm", FQ_ + "operating_margin", seriesType="bar", xAxisType="category", xName="Firm", yName="Operating margin", orientation="horizontal"),
      table=FQ, dash=D_FIRMS, space=SPACE, rules=[(FQ_ + "quarters_back", "lessThan", [5])], sorts=[(FQ_ + "operating_margin", True)], limit=20)
chart("federal-share-of-revenue-by-firm", "Federal consulting contracts as a share of revenue, by firm",
      "Money federal agencies committed to each listed firm on contracts under the four consulting industry codes, divided by its revenue over the same federal year. Government contractors also win work under other codes, so their true federal share is higher." + SPEND + SEC,
      [Y + "fiscal_year", "dim_firms_firm"], [Y + "federal_share_of_revenue"],
      cart(Y + "fiscal_year", Y + "federal_share_of_revenue", "dim_firms_firm", seriesType="line", showLegend=True, legendPosition="top",
           xAxisType="category", xName="Federal year", yName="Share of revenue"),
      table=FY, dash=D_FIRMS, space=SPACE, rules=[("dim_firms_firm_key", "equals", ["booz_allen", "saic", "caci", "leidos", "accenture"]),
                                                 (Y + "is_current_fiscal_year", "equals", [False]), (Y + "revenue_usd", "notNull", [])],
      sorts=[(Y + "fiscal_year", False)], limit=1000)

# ---------- Dashboards ----------
LINKS = ("[The consulting market](../the-consulting-market/view) · [Consulting for the US government](../consulting-for-the-us-government/view) · "
         "[The listed consultancies](../the-listed-consultancies/view) · [About the data](../about-the-data/view)")

d = Dash()
d.md("The consulting market",
     "How big US consulting is, how fast it is growing, who pays for it, and what it pays and charges. Four industries: **management consulting** (NAICS 5416), "
     "**IT consulting** (computer systems design, 5415), **engineering** (architecture and engineering, 5413) and **accounting** (5412). "
     "Revenue is quarterly from the Census Bureau; jobs, pay and prices are monthly from the Bureau of Labor Statistics.\n\n" + LINKS, 3)
d.heading("Management consulting today")
d.row(5, ("management-consulting-revenue-headline", "Revenue", 9), ("management-consulting-jobs-headline", "People employed", 9),
      ("management-consulting-pay-headline", "Hourly pay", 9), ("management-consulting-prices-headline", "Prices charged", 9))
d.heading("How big is it, and is it growing?")
d.row(10, ("revenue-by-industry-by-quarter", "Revenue each quarter, by industry", 18), ("revenue-growth-by-industry", "Revenue growth on a year before", 18))
d.row(10, ("government-share-of-revenue-by-industry", "Share of revenue paid by government", 36))
d.heading("People, pay and prices")
d.row(10, ("jobs-by-industry-by-month", "People employed, by industry", 18), ("revenue-per-employee-by-industry", "Revenue per employee", 18))
d.row(10, ("hourly-pay-by-industry-by-month", "Average hourly pay, by industry", 18), ("pay-and-prices-in-management-consulting", "Pay growth and price growth, management consulting, since 2022", 18))
d.save(D_MARKET, "The consulting market",
       "Revenue, who pays, jobs, pay and prices for US management, IT, engineering and accounting consulting, from the Census Bureau and the Bureau of Labor Statistics.", SPACE, verified=True)

d = Dash()
d.md("Consulting for the US government",
     "The federal government is the largest single buyer of consulting in the US. This page shows what agencies commit to consulting contracts each year and month, "
     "which agencies buy, and which firms win, from USAspending.gov. A federal year runs October to September and is named for the year it ends.\n\n"
     "Contracts are counted by the industry code the contracting officer chose, so the large government contractors win more work than shown here under other codes.\n\n" + LINKS, 4)
d.row(10, ("federal-consulting-by-year-by-industry", "Contract spending on consulting each federal year", 18), ("agencies-buying-consulting-last-year", "Agencies buying the most, last full federal year", 18))
d.row(10, ("federal-consulting-by-month", "Contract spending each month", 36))
d.heading("Who wins the work?")
d.row(10, ("federal-consulting-by-firm-by-year", "The largest firms each federal year", 18), ("big-four-and-strategy-firms-federal-consulting", "The Big Four and strategy firms", 18))
d.row(12, ("largest-federal-consulting-contractors", "The 25 largest contractors, last full federal year", 36))
d.heading("Follow the money")
d.app("who-buys-from-whom", "Who buys from whom: each year's money from agency to industry to contractor", 30)
d.save(D_GOV, "Consulting for the US government",
       "What federal agencies commit to consulting contracts, by industry, month, agency and firm, from USAspending.gov.", SPACE, verified=True)

d = Dash()
d.md("The listed consultancies",
     "Revenue, growth and margins of ten US-listed consultancies, from their SEC filings: Accenture, Booz Allen Hamilton, CACI, ICF, FTI Consulting, Huron, Gartner, EPAM, SAIC and Leidos. "
     "The last chart joins each firm's filings to its federal consulting contracts by federal year.\n\n" + LINKS, 3)
d.row(10, ("government-consultancies-revenue-by-quarter", "Government consultancies", 18), ("advisory-consultancies-revenue-by-quarter", "Advisory and IT consultancies", 18))
d.row(10, ("listed-consultancies-growth-latest-quarter", "Revenue growth, latest quarter", 18), ("listed-consultancies-operating-margin", "Operating margin, last four quarters", 18))
d.row(10, ("accenture-revenue-by-quarter", "Accenture revenue each quarter", 18), ("federal-share-of-revenue-by-firm", "Federal consulting contracts as a share of revenue", 18))
d.save(D_FIRMS, "The listed consultancies",
       "Revenue, growth, margins and federal contract share of ten US-listed consultancies, from SEC filings and USAspending.gov.", SPACE, verified=True)

about_dashboard(SPACE,
                "**How the sources join.** The four industries (NAICS 5412, 5413, 5415, 5416) are the spine: Census revenue, BLS jobs, pay and prices, and USAspending contract spending all carry the industry code and the period, so they meet in one row per industry and quarter. "
                "Firms join on a hand-kept list that maps contractor names on USAspending to firms (with Science Applications International Corporation counted as Leidos up to federal 2013 and as the spun-off SAIC after), and on stock tickers to SEC filings. "
                "The Consulting by quarter explore joins industries and firms on the calendar quarter.",
                LINKS)
print("content written")
