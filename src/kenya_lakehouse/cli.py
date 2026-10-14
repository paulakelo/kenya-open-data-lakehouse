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

    crosswalk_p = sub.add_parser(
        "crosswalk",
        help="Verify 1-to-1 county crosswalk between census and geoBoundaries",
    )
    crosswalk_p.add_argument(
        "--write",
        action="store_true",
        help="Atomically write silver/crosswalk/county_crosswalk.parquet and manifest",
    )

    args = parser.parse_args(argv)

    settings = get_settings()
    configure_logging(settings.log_level)

    try:
        if args.command == "crosswalk":
            from kenya_lakehouse.transformation.county_crosswalk import (
                latest_bronze_table,
                load_aliases,
                match_counties,
                write_crosswalk_parquet,
            )

            if args.write:
                out_path = write_crosswalk_parquet(settings.lake_root, settings.crosswalk_config)
                print(f"wrote: 47 rows -> {out_path}")
                return 0

            aliases = load_aliases(settings.crosswalk_config)
            census_table = latest_bronze_table(settings.lake_root, "knbs", "knbs_census2019_vol1")
            geo_table = latest_bronze_table(
                settings.lake_root, "geoboundaries", "geoboundaries_kenya_adm1"
            )
            matches = match_counties(census_table, geo_table, aliases)
            print(f"{'Census Name':<20} {'Canonical Name':<20} {'ISO':<8} {'Total':>12}")
            print("-" * 64)
            for m in matches:
                print(
                    f"{m.census_county_name:<20} {m.canonical_name:<20} "
                    f"{m.shape_iso:<8} {m.population_total:>12,}"
                )
            print("-" * 64)
            print(f"Successfully matched all {len(matches)} counties 1-to-1.")
            return 0

        cfg = load_dataset_config(args.dataset, settings.config_dir)
        if args.command == "ingest":
            result = run_ingestion(cfg, settings.lake_root, local_file=args.file)
            print(f"{result.status}: {result.run_dir}")
        else:
            contract = load_contract(args.dataset, settings.contract_dir)
            built = build_bronze(cfg, contract, settings.lake_root)
            print(f"{built.status}: {built.rows} rows -> {built.bronze_dir}")
    except (ManualFileError, Exception) as exc:
        from kenya_lakehouse.transformation.county_crosswalk import CrosswalkError

        if isinstance(exc, (ManualFileError, CrosswalkError)):
            log.error("%s", exc)
            return 1
        log.exception("%s failed", args.command)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
