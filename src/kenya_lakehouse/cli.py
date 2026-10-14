import argparse
import logging
import sys
from pathlib import Path

from kenya_lakehouse.common.logging import configure_logging
from kenya_lakehouse.common.settings import get_settings
from kenya_lakehouse.ingestion.config import load_dataset_config
from kenya_lakehouse.ingestion.manual import ManualFileError
from kenya_lakehouse.ingestion.runner import run_ingestion
from kenya_lakehouse.transformation.bronze_runner import build_bronze
from kenya_lakehouse.validation.contract import load_contract

log = logging.getLogger(__name__)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="lakehouse")
    sub = parser.add_subparsers(dest="command", required=True)

    ingest_p = sub.add_parser("ingest", help="Fetch a dataset into the raw layer")
    ingest_p.add_argument("dataset")
    ingest_p.add_argument(
        "--file",
        type=Path,
        default=None,
        help="Path to local file for manual ingestion",
    )

    bronze_p = sub.add_parser("bronze", help="Build the bronze layer from the latest raw run")
    bronze_p.add_argument("dataset")

    args = parser.parse_args(argv)

    settings = get_settings()
    configure_logging(settings.log_level)

    try:
        cfg = load_dataset_config(args.dataset, settings.config_dir)
        if args.command == "ingest":
            result = run_ingestion(cfg, settings.lake_root, local_file=args.file)
            print(f"{result.status}: {result.run_dir}")
        else:
            contract = load_contract(args.dataset, settings.contract_dir)
            built = build_bronze(cfg, contract, settings.lake_root)
            print(f"{built.status}: {built.rows} rows -> {built.bronze_dir}")
    except ManualFileError as exc:
        log.error("%s", exc)
        return 1
    except Exception:
        log.exception("%s failed", args.command)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
