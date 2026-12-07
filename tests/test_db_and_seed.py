import sqlite3

import pytest

from pipeline.config import REPO_ROOT, sector_keys
from pipeline.db import connect, init_db
from pipeline.seed import SeedError, load_seed_deals

HEADER = (
    "slug,acquirer,acquirer_ticker,target,target_ticker,sector,announced_date,closed_date,"
    "status,workflow_stage,deal_value_usd_m,consideration,offer_price_per_share,source_url,verified\n"
)


@pytest.fixture
def conn():
    c = connect(":memory:")
    init_db(c)
    yield c
    c.close()


def write_csv(tmp_path, *rows):
    path = tmp_path / "deals.csv"
    path.write_text(HEADER + "".join(r + "\n" for r in rows))
    return path


def test_init_db_is_idempotent(conn):
    init_db(conn)  # second run must not fail
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    assert {"company", "deal", "source", "deal_source", "deal_party", "financial_period",
            "signal", "valuation_run", "ai_output"} <= tables


def test_repo_seed_file_loads(conn):
    count = load_seed_deals(conn, REPO_ROOT / "data" / "seed_deals.csv", sector_keys())
    assert count == conn.execute("SELECT COUNT(*) FROM deal").fetchone()[0] > 0
    # every sector used must be a configured one
    used = {r[0] for r in conn.execute("SELECT DISTINCT sector FROM deal")}
    assert used <= sector_keys()


def test_reloading_updates_instead_of_duplicating(conn, tmp_path):
    row = "a-b,Alpha,ALP,Beta,BET,tmt,2025-01-02,,announced,5,1200,cash,10.5,https://x.test/pr,false"
    path = write_csv(tmp_path, row)
    load_seed_deals(conn, path, sector_keys())
    load_seed_deals(conn, write_csv(tmp_path, row.replace("announced", "completed")), sector_keys())
    deals = conn.execute("SELECT status FROM deal").fetchall()
    assert [d[0] for d in deals] == ["completed"]
    assert conn.execute("SELECT COUNT(*) FROM company").fetchone()[0] == 2
    assert conn.execute("SELECT COUNT(*) FROM deal_source").fetchone()[0] == 1


def test_values_are_parsed(conn, tmp_path):
    path = write_csv(tmp_path, 'a-b,Alpha,,Beta,,energy,,,pending,,"2,500",mixed,,,true')
    load_seed_deals(conn, path, sector_keys())
    deal = conn.execute("SELECT * FROM deal").fetchone()
    assert deal["deal_value_usd_m"] == 2500
    assert deal["workflow_stage"] is None
    assert deal["verified"] == 1


@pytest.mark.parametrize(
    "row, message",
    [
        ("a-b,Alpha,,Beta,,space,,,announced,,,,,,", "unknown sector"),
        ("a-b,Alpha,,Beta,,tmt,,,maybe,,,,,,", "unknown status"),
        ("a-b,Alpha,,Beta,,tmt,,,announced,,,barter,,,", "unknown consideration"),
        (",Alpha,,Beta,,tmt,,,announced,,,,,,", "missing slug"),
    ],
)
def test_bad_rows_are_rejected_and_nothing_loads(conn, tmp_path, row, message):
    good = "c-d,Gamma,,Delta,,tmt,,,announced,,,,,,"
    with pytest.raises(SeedError, match=message):
        load_seed_deals(conn, write_csv(tmp_path, good, row), sector_keys())
    assert conn.execute("SELECT COUNT(*) FROM deal").fetchone()[0] == 0


def test_database_rejects_invalid_stage(conn):
    conn.execute("INSERT INTO company (name) VALUES ('A'), ('B')")
    with pytest.raises(sqlite3.IntegrityError):
        conn.execute(
            "INSERT INTO deal (slug, acquirer_id, target_id, sector, status, workflow_stage) "
            "VALUES ('x', 1, 2, 'tmt', 'announced', 7)"
        )
