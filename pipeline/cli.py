"""Command line entry point: ``workbench <command>``."""

from __future__ import annotations

import argparse

from pipeline.config import REPO_ROOT, database_path, sector_keys
from pipeline.db import connect, init_db
from pipeline.seed import load_seed_deals


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="workbench", description="M&A Analyst Workbench pipeline")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init-db", help="create the SQLite database tables")
    seed = sub.add_parser("load-seed", help="load data/seed_deals.csv into the database")
    seed.add_argument("--csv", default=str(REPO_ROOT / "data" / "seed_deals.csv"))
    args = parser.parse_args(argv)

    conn = connect(database_path())
    init_db(conn)
    if args.command == "init-db":
        print(f"Database ready at {database_path()}")
    elif args.command == "load-seed":
        count = load_seed_deals(conn, args.csv, sector_keys())
        print(f"Loaded {count} deals into {database_path()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
