# M&A Analyst Workbench

An AI-assisted M&A deal tracker and valuation workbench. Pick a real announced deal, and the site:

- builds profiles of the acquirer and the target,
- values the deal with DCF, trading comps, precedent transactions, LBO and accretion/dilution models written in Python,
- draws a football field,
- writes an AI deal memo,
- exports everything to Excel.

> Status: in development. Soft launch planned for end of December 2026, full v1 by March 2027.

## Highlights

- **Python finance engine.** The same tested code runs in the weekly data job and in the visitor's browser (via Pyodide), so assumptions can be edited live with no server.
- **Sourced data.** Deals and financials come from SEC EDGAR and public market data. AI-extracted numbers are cross-checked against official XBRL figures and labelled verified or unverified.
- **Weekly refresh.** A GitHub Actions job runs every Friday to pick up new deals, status changes and updated financials.
- **Coverage.** Six sectors:
  - TMT
  - Energy, Power & Infrastructure
  - Financial Services & Fintech
  - Healthcare & Life Sciences
  - Industrials, Manufacturing & Defense
  - Consumer & Retail
- **Open-source template.** Fork it, add your own API keys and models, and deploy your own copy on Cloudflare's free tier.

## Planned stack

| Layer | Technology |
| --- | --- |
| Website | Next.js (static export) on Cloudflare Pages |
| Finance engine | Python, numpy, openpyxl. Runs in the browser via Pyodide |
| Data pipeline | Python, SEC EDGAR, AI router (Claude + an extraction model) |
| Storage | SQLite and JSON on Cloudflare R2 |
| Automation | GitHub Actions |

## Disclaimer

This is an educational project, not investment advice.
