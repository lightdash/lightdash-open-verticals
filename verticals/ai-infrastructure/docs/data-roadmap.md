# Data roadmap

Open datasets that could join the AI Infrastructure showcase, checked in December 2026. Every source here must be free to reuse with attribution, keep being updated, and join what is already loaded on the quarter (or month), the company, the country, the US state or the chip.

## What is loaded

| Source | Joins on | Explores |
|---|---|---|
| Census imports of AI hardware (monthly from 2013) | month, quarter, country | US imports of AI hardware, AI build-out by quarter |
| Census construction spending (monthly from 1993) | month, quarter | US construction spending, AI build-out by quarter |
| SEC filings: capital spending and revenue of nine companies | quarter, company | Company spending and revenue, Companies, AI build-out by quarter |
| Epoch AI GPU clusters | quarter first running, owner, country | AI computing clusters, Companies, AI build-out by quarter |
| Epoch AI chip sales and chip owners (added December 2026) | quarter, designer, owner, chip | AI chips sold, AI chips bought, Companies, AI build-out by quarter |
| Epoch AI data centres (added December 2026) | quarter, owner, country, US state | Largest AI data centres, Companies, AI build-out by quarter |
| EIA electricity sales (added December 2026) | month, quarter, US state | US electricity sales, US states, AI build-out by quarter |
| Epoch AI companies (added December 2026) | date to quarter, AI lab | AI lab revenue reports, AI lab funding rounds, AI labs, AI build-out by quarter |
| Taiwan Stock Exchange monthly revenue with Fed H.10 exchange rates (added December 2026) | month, quarter | Taiwan's AI suppliers, AI build-out by quarter |
| TOP500 lists (added December 2026, at Josh's decision) | list to quarter, country | TOP500 supercomputers, AI build-out by quarter |

The joins are in the semantic layer: `dim_quarters` and `dim_companies` are hubs with one-to-many joins to every fact table, and chip purchases and clusters join their owner's company quarter. Every fact table has a primary key, so Lightdash keeps totals right across the joins.

## Candidates

| Source | Licence | Cadence | Joins on | Story | Verdict |
|---|---|---|---|---|---|
| [Epoch AI chip sales](https://epoch.ai/data/ai-chip-sales) and [chip owners](https://epoch.ai/data/ai-chip-owners) | CC BY 4.0 | Updated as Epoch revises, quarterly figures | quarter, company, chip | How much AI computing power is sold and who buys it; Nvidia revenue per unit of computing power; capital spending per unit bought | **Added** |
| [Epoch AI data centres](https://epoch.ai/data/ai-data-centers) | CC BY 4.0 | Updated as Epoch adds observations | quarter, company, US state, country | Power of the largest AI data centres, built and planned to 2030; which states host them | **Added** |
| SEC filings: finance lease payments and depreciation (`FinanceLeasePrincipalPayments`, `Depreciation`) | Public records | Quarterly | quarter, company (already loaded) | Capital spending today leaves out leased equipment, which is large for Microsoft and CoreWeave. Adding lease payments gives a fuller "money spent on AI" line, and depreciation shows when the spending hits profits. Every cloud company files `FinanceLeasePrincipalPayments` up to September 2026 | **Recommended next.** Small change to `sec_financials` (two more measures, and the "every company has every measure" guard made per measure), same year-to-date logic |
| [Epoch AI notable AI models](https://epoch.ai/data/ai-models) | CC BY 4.0 | Daily | quarter published, organisation to company | Training compute of frontier models against chips sold and data centre power: does the computing power go into bigger models? | **Recommended.** Organisation names need a small mapping seed to companies; models from AI labs (OpenAI, Anthropic) have no SEC company |
| [Epoch AI companies](https://epoch.ai/data/ai-companies) (revenue run rates, compute spend, funding rounds of OpenAI, Anthropic and others) | CC BY 4.0 | As reported | date to quarter, company | Who pays for the data centres: AI lab revenue and funding against cloud company capital spending, and the labs listed as data centre users | **Added** (2026-12-03). Revenue reports, funding rounds and companies; charts show each figure as a dated point with Epoch's confidence and say it is press-reported, at Josh's decision, 2026-12-03 |
| [Federal Reserve industrial production (G.17)](https://www.federalreserve.gov/releases/g17/) for semiconductors (NAICS 3344) and computers (3341) | US government data, free to reuse | Monthly | month, quarter | Is the US making more chips and computers as the CHIPS Act factories open? Sits beside chip factory construction | **Recommended.** Keyless fixed-width text file (`ipdisk/ip_nsa.txt`, 56 semiconductor series); needs a small parser |
| [BLS producer price indexes](https://www.bls.gov/ppi/) for semiconductors (`PCU334413334413`) and computers | US government data, public domain | Monthly | month, quarter | Prices of chips and servers made in the US, to set against the rising declared value of imported servers | **Recommended.** The v1 API answers without a key (25 requests a day, ten years per request), enough for a weekly load |
| [EIA electricity sales by state and sector](https://www.eia.gov/electricity/data/eia861m/) | US government data, public domain | Monthly | month, quarter, US state | Commercial electricity use in Virginia, Texas, Oregon and the other states with the largest AI data centres, against the data centre power Epoch tracks there | **Done** (2026-12-03). Loaded from the keyless EIA-861M spreadsheet (2.3 MB), so no API key or bulk file is needed. Joined on the quarter (`dim_quarters`) and the state (`dim_us_states`) |
| Census exports of AI hardware | US government data, public domain | Monthly | month, country, product | Where US-made AI hardware goes, and the effect of export controls on China | **Possible.** Same API and key as imports; weaker story than the others |
| [TOP500 supercomputer lists](https://top500.org/) | Copyright TOP500.org, no open licence stated ([imprint](https://top500.org/imprint/)) | Twice a year | half year, country | The fastest public supercomputers, many now AI systems | **Added at Josh's decision, 2026-12-03** (terms: https://top500.org/imprint/). No open source covers the same systems. Every list from June 2012, joined on the quarter; every chart cites TOP500.org |
| TSMC monthly revenue ([Taiwan Stock Exchange](https://openapi.twse.com.tw/)) | Open Government Data License 1.0 (Taiwan) via the exchange; TSMC's website states no licence | Monthly | month | The one chip maker every AI chip goes through | **Added from an open source** (2026-12-03). The Taiwan Stock Exchange publishes every listed company's monthly revenue under Taiwan's Open Government Data License 1.0 (open data API for the newest month, MOPS archive pages back to 2015), so TSMC's own site (no licence stated) is not needed. TSMC's SEC 6-K filings carry the monthly figures only as press-release exhibits, not machine-readable facts. Foxconn, Quanta, Wistron, Wiwynn and ASE come from the same table |
| State-level data centre construction | No open source | | | | **Not available.** Census does not publish data centre construction by state; the commercial sources (Dodge) are paid |

## Decisions for Josh

Josh's rule (2026-12-03) for sources without an open licence: prefer an open source that covers the same thing, use the restricted one only where nothing open does, record the decision with the terms, and cite the source on every chart.

- **TOP500.** No open licence stated and no open alternative. Included at Josh's decision, 2026-12-03 (terms: https://top500.org/imprint/).
- **TSMC.** Resolved without the restricted source: the Taiwan Stock Exchange's open data carries TSMC's monthly revenue.
- **Epoch AI company figures.** Open (CC BY 4.0) but mostly press reports. Charted at Josh's decision, 2026-12-03, with each figure's confidence level and source type shown.
