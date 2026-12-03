# Data roadmap

Open datasets that could join the energy showcase, what each would add, and what has been done. Written 3 December 2026.

## What is here now

- **Ofgem retail market indicators** (OGL): market share by supplier, active suppliers, entries and exits, switching, tariff prices, the price cap and what it is made of, accounts by tariff type. Quarterly.
- **RTE éCO2mix** (Licence Ouverte): France's grid every half hour from 2023, nationally and by region. Weekly load.
- **Added in this round:** Ofgem wholesale market indicators, ONS consumer prices for energy, and NESO's historic GB generation mix (below).
- **Added 3 December 2026:** Ember's monthly electricity data and European wholesale prices, so the showcase covers Europe.

The sources now join in the semantic layer, not in dbt. `dim_months` (Energy by month) joins tariff prices, switching, wholesale prices, consumer prices and Britain's grid on the month. `fct_gb_grid_daily` (Britain's grid by day) joins France's grid on the day. `dim_countries` (Countries) is the hub for Ember's tables: Electricity by country joins it, European wholesale prices on the country and month, and Britain's and France's grids on the month. Every joined table has a primary key and every join a relationship, so totals stay right.

## Candidates

| Source | Publisher, licence | Refresh | Joins on | What it adds | Verdict |
|---|---|---|---|---|---|
| Historic GB generation mix | NESO, NESO Open Data Licence (attribution "Supported by National Energy SO Open Data") | Daily | Day, month | Britain's mix and carbon intensity every half hour since 2009; Britain against France | **Added** (`neso_generation_mix`, dashboard Britain's grid) |
| Wholesale market indicators | Ofgem, OGL (prices assessed by price reporting agencies, credited on the page) | Quarterly | Month | Wholesale gas and electricity prices; how they reach the price cap and switching | **Added** (`ofgem_wholesale`, dashboard Wholesale prices and bills) |
| Consumer price index, electricity and gas | ONS, OGL | Monthly | Month | Household energy prices against prices in general | **Added** (`ons_consumer_prices`) |
| Energy Trends: UK weather (heating degree days, wind speed, sun hours) | DESNZ, OGL | Monthly | Month | Why demand and wind output move: cold months burn more gas, windy months are cleaner | **Recommended next.** Spreadsheet loader, same pattern as the others |
| Carbon Intensity API, regional | NESO, CC BY 4.0, no key | Half hourly, with a forecast | Day, DNO region | Cleanest region and time to plug in for Britain, the counterpart of the French When to plug in app | **Recommended.** Joins best once Ofgem's price cap by region is loaded too |
| Price cap levels by region and payment method | Ofgem, OGL | Quarterly | Cap period, region | Regional bills; standing charges against unit rates | **Recommended.** Needed for any regional story |
| Smart meters in Great Britain, quarterly | DESNZ, OGL | Quarterly | Quarter, supplier group (large and small) | Smart meter rollout against switching and suppliers | **Recommended**, check the supplier split in the tables first |
| Elexon Insights (BMRS) generation by fuel and system prices | Elexon, BSC open data licence, no key | Every 5 to 30 minutes | Half hour, day | Balancing prices and interconnector flows; finer than NESO's mix | Recommended later; overlaps with NESO for most stories |
| Sub-national electricity and gas consumption | DESNZ, OGL | Yearly | Local authority, year | Household use by area; would tie in to the housing showcase's local authorities | Recommended later, needs a geography story first |
| Annual fuel poverty statistics | DESNZ, OGL | Yearly | Year, region, local authority | Who struggles to pay as bills rise | Recommended later, same geography point |
| Ember monthly electricity data and European wholesale prices | Ember, CC BY 4.0, no key | Twice a month (generation), daily (prices) | Month, country | Europe's mix, CO2 and wholesale prices country by country, Britain and France picked out | **Added** (`ember_generation`, `ember_wholesale_prices`, dashboard Europe's power) |
| ENTSO-E transparency platform | ENTSO-E, free with an API token | Hourly | Hour, country | Hourly prices and mixes across Europe | Not needed: Ember republishes ENTSO-E's prices and mixes monthly with no token. Only worth it for hourly detail |
| Citizens Advice supplier star ratings and complaints | Citizens Advice | Quarterly | Quarter, supplier | Customer service by supplier, a strong join to market share | **Done.** Loaded as `citizens_advice_ratings`, joined to market share. Not openly licensed: included 2026-12-03, credited to Citizens Advice on every chart |
| Ofgem forward weekly prices and spark spreads | Ofgem, OGL | Weekly | Week, month | Already loaded in `ofgem_wholesale_chart_values`; not modelled yet | Recommended: a chart of where the market expects the next price cap to land |

## Decisions

1. **ENTSO-E token.** Decided 2026-12-03: make the showcase European through Ember instead (CC BY 4.0, no token).
2. **Citizens Advice ratings.** Decided 2026-12-03: include them. Their [website terms](https://www.citizensadvice.org.uk/about-us/information/terms-and-conditions/) reserve copyright and forbid commercial reuse without written permission; every chart credits Citizens Advice.
3. **Naming.** Decided 2026-12-03: renamed to "Energy". The space slug stays `uk-energy-suppliers` so links and content keep working.
