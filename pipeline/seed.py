"""Load the curated starting deals from data/seed_deals.csv into SQLite."""

from __future__ import annotations

import csv
import sqlite3
from pathlib import Path

REQUIRED = ("slug", "acquirer", "target", "sector", "status")
STATUSES = {"rumoured", "announced", "pending", "completed", "terminated"}
CONSIDERATIONS = {"cash", "stock", "mixed"}


class SeedError(ValueError):
    pass


def _blank_to_none(value: str | None) -> str | None:
    value = (value or "").strip()
    return value or None


def _number(value: str | None) -> float | None:
    value = _blank_to_none(value)
    return float(value.replace(",", "")) if value else None


def _upsert_company(conn: sqlite3.Connection, name: str, ticker: str | None, sector: str) -> int:
    conn.execute(
        "INSERT INTO company (name, ticker, sector) VALUES (?, ?, ?) "
        "ON CONFLICT(name) DO UPDATE SET ticker = COALESCE(excluded.ticker, company.ticker)",
        (name, ticker, sector),
    )
    return conn.execute("SELECT id FROM company WHERE name = ?", (name,)).fetchone()[0]


def load_seed_deals(conn: sqlite3.Connection, csv_path: str | Path, sectors: set[str]) -> int:
    """Insert or update every deal in the CSV. Returns the number of deals loaded.

    The whole file is validated first, so a bad row loads nothing.
    """
    with open(csv_path, newline="", encoding="utf-8") as fh:
        rows = [r for r in csv.DictReader(fh) if any((v or "").strip() for v in r.values())]

    for line, row in enumerate(rows, start=2):
        missing = [c for c in REQUIRED if not _blank_to_none(row.get(c))]
        if missing:
            raise SeedError(f"line {line}: missing {', '.join(missing)}")
        if row["sector"] not in sectors:
            raise SeedError(f"line {line}: unknown sector '{row['sector']}'")
        if row["status"] not in STATUSES:
            raise SeedError(f"line {line}: unknown status '{row['status']}'")
        consideration = _blank_to_none(row.get("consideration"))
        if consideration and consideration not in CONSIDERATIONS:
            raise SeedError(f"line {line}: unknown consideration '{consideration}'")

    with conn:
        for row in rows:
            sector = row["sector"]
            acquirer_id = _upsert_company(
                conn, row["acquirer"].strip(), _blank_to_none(row.get("acquirer_ticker")), sector
            )
            target_id = _upsert_company(
                conn, row["target"].strip(), _blank_to_none(row.get("target_ticker")), sector
            )
            stage = _blank_to_none(row.get("workflow_stage"))
            conn.execute(
                """
                INSERT INTO deal (slug, acquirer_id, target_id, sector, announced_date,
                    closed_date, status, workflow_stage, deal_value_usd_m, consideration,
                    offer_price_per_share, verified)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(slug) DO UPDATE SET
                    acquirer_id = excluded.acquirer_id, target_id = excluded.target_id,
                    sector = excluded.sector, announced_date = excluded.announced_date,
                    closed_date = excluded.closed_date, status = excluded.status,
                    workflow_stage = excluded.workflow_stage,
                    deal_value_usd_m = excluded.deal_value_usd_m,
                    consideration = excluded.consideration,
                    offer_price_per_share = excluded.offer_price_per_share,
                    verified = excluded.verified
                """,
                (
                    row["slug"].strip(),
                    acquirer_id,
                    target_id,
                    sector,
                    _blank_to_none(row.get("announced_date")),
                    _blank_to_none(row.get("closed_date")),
                    row["status"],
                    int(stage) if stage else None,
                    _number(row.get("deal_value_usd_m")),
                    _blank_to_none(row.get("consideration")),
                    _number(row.get("offer_price_per_share")),
                    1 if (row.get("verified") or "").strip().lower() == "true" else 0,
                ),
            )
            url = _blank_to_none(row.get("source_url"))
            if url:
                conn.execute("INSERT OR IGNORE INTO source (url) VALUES (?)", (url,))
                deal_id = conn.execute(
                    "SELECT id FROM deal WHERE slug = ?", (row["slug"].strip(),)
                ).fetchone()[0]
                source_id = conn.execute(
                    "SELECT id FROM source WHERE url = ?", (url,)
                ).fetchone()[0]
                conn.execute(
                    "INSERT OR IGNORE INTO deal_source (deal_id, source_id) VALUES (?, ?)",
                    (deal_id, source_id),
                )
    return len(rows)
