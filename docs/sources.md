# Source list

All 24 sources are official public pages from HDFC Mutual Fund (the AMC), AMFI (including its investor-education site *Mutual Funds Sahi Hai*) and SEBI. No third-party blogs are used. Captured on 2026-12-12.

| # | Publisher | Scheme | Type | Title | URL |
|---|---|---|---|---|---|
| 1 | HDFC Mutual Fund | flexi_cap | scheme_page | HDFC Flexi Cap Fund - scheme page (Direct) | https://www.hdfcfund.com/explore/mutual-funds/hdfc-flexi-cap-fund/direct |
| 2 | HDFC Mutual Fund | large_cap | scheme_page | HDFC Large Cap Fund - scheme page (Direct) | https://www.hdfcfund.com/explore/mutual-funds/hdfc-large-cap-fund/direct |
| 3 | HDFC Mutual Fund | elss | scheme_page | HDFC ELSS Tax Saver Fund - scheme page (Direct) | https://www.hdfcfund.com/explore/mutual-funds/hdfc-elss-tax-saver-fund/direct |
| 4 | HDFC Mutual Fund | mid_cap | scheme_page | HDFC Mid Cap Fund - scheme page (Direct) | https://www.hdfcfund.com/explore/mutual-funds/hdfc-mid-cap-fund/direct |
| 5 | HDFC Mutual Fund | flexi_cap | kim | KIM - HDFC Flexi Cap Fund (Nov 25 2026) | https://files.hdfcfund.com/s3fs-public/KIM/2026-11/KIM_HDFC%20Flexi%20Cap%20Fund%20dated%20November%2025%2C%202026_0.pdf?VersionId=Q0ee9M9KpZPd1h8XTzMszDYXogZwRGoe |
| 6 | HDFC Mutual Fund | large_cap | kim | KIM - HDFC Large Cap Fund (Nov 25 2026) | https://files.hdfcfund.com/s3fs-public/KIM/2026-11/KIM_HDFC%20Large%20Cap%20Fund%20dated%20November%2025%2C%202026.pdf?VersionId=YAhAMZf.whs5g9ZG4tSN0BKD30VBT35L |
| 7 | HDFC Mutual Fund | elss | kim | KIM - HDFC ELSS Tax Saver Fund (Nov 25 2026) | https://files.hdfcfund.com/s3fs-public/KIM/2026-11/KIM_HDFC%20ELSS%20-%20Tax%20Saver%20Fund%20dated%20November%2025%2C%202026.pdf?VersionId=jusR0.yTxErEAffHZFY1oWzaCjI.yq8x |
| 8 | HDFC Mutual Fund | mid_cap | kim | KIM - HDFC Mid Cap Fund (Nov 25 2026) | https://files.hdfcfund.com/s3fs-public/KIM/2026-11/KIM_HDFC%20Mid%20Cap%20Fund%20dated%20November%2025%2C%202026.pdf?VersionId=bO0q0TWuFM0bDuH0MGff4n9nB.omdmX6 |
| 9 | HDFC Mutual Fund | general | statement_guide | HDFC MF - Request Statement (account / capital gains statements) | https://www.hdfcfund.com/services/additional-info/request-statement |
| 10 | HDFC Mutual Fund | general | statement_guide | HDFC MF - Download Account Statement | https://www.hdfcfund.com/services/consolidated-account-statement |
| 11 | HDFC Mutual Fund | general | faq | HDFC MF - Consolidated Account Statement FAQs | https://www.hdfcfund.com/services/faqs/consolidated-account-statement |
| 12 | HDFC Mutual Fund | general | faq | HDFC MF - Redemption Related FAQs | https://www.hdfcfund.com/services/faqs/redemption-related-faqs |
| 13 | AMFI | general | education | AMFI Knowledge Centre - Expense Ratio | https://www.amfiindia.com/investor/knowledge-center-info?zoneName=expenseRatio |
| 14 | AMFI | general | education | AMFI Knowledge Centre - Categorization of Mutual Fund Schemes | https://www.amfiindia.com/investor/knowledge-center-info?zoneName=CategorizationOfMutualFundSchemes |
| 15 | AMFI | general | statement_guide | AMFI - Download CAS | https://www.amfiindia.com/online-center/download-cas |
| 16 | AMFI | general | education | AMFI Investor Centre - Systematic Investment Plan (SIP) | https://www.amfiindia.com/investor/become-mf-distributor?zoneName=sip |
| 17 | AMFI (Mutual Funds Sahi Hai) | general | education | What is a Riskometer and what are its levels | https://www.mutualfundssahihai.com/en/what-riskometer-and-what-are-different-levels |
| 18 | AMFI (Mutual Funds Sahi Hai) | general | education | How is the Riskometer of a scheme derived | https://www.mutualfundssahihai.com/en/how-riskometer-scheme-derived |
| 19 | AMFI (Mutual Funds Sahi Hai) | general | statement_guide | How to get a capital gain statement for mutual funds | https://www.mutualfundssahihai.com/en/how-get-capital-gain-statement-mutual-funds |
| 20 | AMFI (Mutual Funds Sahi Hai) | elss | education | ELSS - tax saving mutual fund | https://www.mutualfundssahihai.com/en/elss-fund-tax-saving-mutual-fund |
| 21 | AMFI (Mutual Funds Sahi Hai) | general | education | What is a lock-in period | https://www.mutualfundssahihai.com/en/what-is-lock-in-period |
| 22 | AMFI (Mutual Funds Sahi Hai) | general | education | What costs does one incur while redeeming mutual fund units (exit load) | https://www.mutualfundssahihai.com/en/what-costs-does-one-incur-while-redeeming-mutual-fund-units |
| 23 | AMFI (Mutual Funds Sahi Hai) | general | education | What are the expenses incurred by a mutual fund scheme | https://www.mutualfundssahihai.com/en/what-are-expenses-incurred-mutual-fund-scheme |
| 24 | SEBI | general | statement_guide | SEBI Investor Portal - Consolidated Account Statement | https://investor.sebi.gov.in/consolidated_account_statement.html |

**How each source is loaded** (`method` column in `data/sources.csv`):

- `fetch_pdf` / `fetch_html`: downloaded by `ingest.py`.
- `snapshot`: the HDFC MF and AMFI websites render in JavaScript or block scripted downloads, so the page text was captured from a browser into `data/snapshots/<id>.md`, trimmed to the factual sections (the returns/performance blocks were removed).
