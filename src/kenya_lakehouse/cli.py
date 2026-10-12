import argparse
import logging
import sys

from kenya_lakehouse.common.logging import configure_logging
from kenya_lakehouse.common.settings import get_settings
from kenya_lakehouse.ingestion.config import load_dataset_config
from kenya_lakehouse.ingestion.runner import run_ingestion

log = logging.getLogger(__name__)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="lakehouse")
    sub = parser.add_subparsers(dest="command", required=True)
    ingest = sub.add_parser("ingest", help="Fetch a dataset into the raw layer")
    ingest.add_argument("dataset")
    args = parser.parse_args(argv)

    settings = get_settings()
    configure_logging(settings.log_level)

    try:
        cfg = load_dataset_config(args.dataset, settings.config_dir)
        result = run_ingestion(cfg, settings.lake_root)
    except Exception:
        log.exception("ingestion failed")
        return 1
    print(f"{result.status}: {result.run_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
