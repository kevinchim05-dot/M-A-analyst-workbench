# Seed deals

`seed_deals.csv` is the curated starting list of deals. The plan is about 40 deals, roughly 7 per sector. Load it with `workbench load-seed`.

The 5 rows here are well-known deals entered from memory to test the loader. They are marked `verified=false` and have no `source_url` yet. Check each one against the press release or 8-K, add the link, then set `verified=true`.

| Column | Meaning |
| --- | --- |
| `slug` | URL name, lowercase with hyphens, unique |
| `acquirer`, `target` | Company names |
| `acquirer_ticker`, `target_ticker` | Tickers. A target's ticker may no longer trade after closing |
| `sector` | A key from `config/sectors.yaml`: `tmt`, `energy`, `financials`, `healthcare`, `industrials`, `consumer` |
| `announced_date`, `closed_date` | ISO dates (`YYYY-MM-DD`) |
| `status` | `rumoured`, `announced`, `pending`, `completed`, `terminated` |
| `workflow_stage` | 1–6, see below |
| `deal_value_usd_m` | Headline transaction value in USD millions |
| `consideration` | `cash`, `stock` or `mixed` |
| `offer_price_per_share` | Per-share offer in USD. Blank for stock deals, where the exchange ratio sets the value |
| `source_url` | Press release or SEC filing the figures come from |
| `verified` | `true` once checked against `source_url` |

**Workflow stages:**

1. Strategy and Preparation
2. Sourcing, Outreach and Initial Offer
3. Valuation and LOI
4. Due Diligence and Structuring
5. Signing, Approvals and Closing
6. Post-Merger Integration

The weekly job writes generated data, such as the SQLite database, to `data/generated/`, which git ignores.
