"""CLI entry-point for the Kenya Open Data Lakehouse."""

from __future__ import annotations

import argparse
import sys


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        prog="lakehouse",
        description="Kenya Open Data Lakehouse CLI",
    )
    sub = parser.add_subparsers(dest="command")

    # --- ingest ---------------------------------------------------------
    ingest_parser = sub.add_parser("ingest", help="Ingest a dataset into the lakehouse")
    ingest_parser.add_argument("dataset", help="Name of the dataset to ingest")

    args = parser.parse_args(argv)

    if args.command is None:
        parser.print_help()
        sys.exit(1)

    if args.command == "ingest":
        print(f"[lakehouse] ingesting dataset: {args.dataset}  (not yet implemented)")


if __name__ == "__main__":
    main()
