"""Generate minimal synthetic bronze fixtures for CI-safe dbt build."""

from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
from shapely.geometry import Polygon


def generate_synthetic_lake(target_dir: Path) -> None:
    target_dir.mkdir(parents=True, exist_ok=True)
    run_ts = "20261014T000000Z"

    # Load canonical aliases to know county names
    from kenya_lakehouse.transformation.county_crosswalk import (
        load_aliases,
    )

    alias_map = load_aliases(Path("configs/crosswalks/county_aliases.yaml"))
    rev_aliases = {v: k for k, v in alias_map.items()}

    # 47 Kenyan county names
    canonical_names = [
        "Baringo",
        "Bomet",
        "Bungoma",
        "Busia",
        "Elgeyo-Marakwet",
        "Embu",
        "Garissa",
        "Homa Bay",
        "Isiolo",
        "Kajiado",
        "Kakamega",
        "Kericho",
        "Kiambu",
        "Kilifi",
        "Kirinyaga",
        "Kisii",
        "Kisumu",
        "Kitui",
        "Kwale",
        "Laikipia",
        "Lamu",
        "Machakos",
        "Makueni",
        "Mandera",
        "Marsabit",
        "Meru",
        "Migori",
        "Mombasa",
        "Murang'a",
        "Nairobi",
        "Nakuru",
        "Nandi",
        "Narok",
        "Nyamira",
        "Nyandarua",
        "Nyeri",
        "Samburu",
        "Siaya",
        "Taita Taveta",
        "Tana River",
        "Tharaka",
        "Trans Nzoia",
        "Turkana",
        "Uasin Gishu",
        "Vihiga",
        "Wajir",
        "West Pokot",
    ]

    # Minimal polygon WKB
    dummy_poly = Polygon([(36.0, -1.0), (37.0, -1.0), (37.0, 0.0), (36.0, 0.0)]).wkb

    geo_dir = target_dir / "bronze/geoboundaries/geoboundaries_kenya_adm1" / f"raw_run={run_ts}"
    geo_dir.mkdir(parents=True, exist_ok=True)
    geo_rows = []
    for idx, name in enumerate(canonical_names, start=1):
        iso = f"KE-{idx:02d}"
        geo_rows.append(
            {
                "shape_name": name,
                "shape_iso": iso,
                "shape_id": f"SYN-{iso}",
                "shape_group": "KEN",
                "shape_type": "ADM1",
                "geometry": dummy_poly,
                "_source": "geoboundaries",
                "_dataset": "geoboundaries_kenya_adm1",
                "_raw_run": run_ts,
                "_raw_file": "geoBoundaries-KEN-ADM1.geojson",
                "_raw_sha256": "dummy",
                "_retrieved_at": "2026-10-14T00:00:00Z",
                "_pipeline_version": "0.1.0",
                "_git_sha": "dummy",
            }
        )
    geo_tbl = pa.Table.from_pylist(geo_rows)
    pq.write_table(geo_tbl, geo_dir / "part-0.parquet")

    # Census Table 2.2
    census_dir = target_dir / "bronze/knbs/knbs_census2019_vol1" / f"raw_run={run_ts}"
    census_dir.mkdir(parents=True, exist_ok=True)
    census_rows = []
    target_total = 47564296
    base_pop = target_total // 47
    remainder = target_total % 47

    for idx, name in enumerate(canonical_names, start=1):
        census_name = rev_aliases.get(name, name)
        pop = base_pop + (remainder if idx == 1 else 0)
        male = pop // 2
        female = pop - male
        census_rows.append(
            {
                "county_name": census_name,
                "male": male,
                "female": female,
                "intersex": 0,
                "total": pop,
                "_source": "knbs",
                "_dataset": "knbs_census2019_vol1",
                "_raw_run": run_ts,
                "_raw_file": "2019-census-volume-1.pdf",
                "_raw_page": 17,
                "_raw_row": idx,
                "_raw_sha256": "dummy",
                "_retrieved_at": "2026-10-14T00:00:00Z",
                "_pipeline_version": "0.1.0",
                "_git_sha": "dummy",
            }
        )
    census_tbl = pa.Table.from_pylist(census_rows)
    pq.write_table(census_tbl, census_dir / "part-0.parquet")

    # GCP Table 8
    gcp_dir = target_dir / "bronze/knbs/knbs_gcp2025" / f"raw_run={run_ts}"
    gcp_dir.mkdir(parents=True, exist_ok=True)
    gcp_rows = []
    gcp_totals = {2020: 9862147, 2021: 11031456, 2022: 12417686, 2023: 13815154, 2024: 14968094}

    gcp_year_bases = {y: tot // 47 for y, tot in gcp_totals.items()}
    gcp_year_rems = {y: tot % 47 for y, tot in gcp_totals.items()}

    for idx, name in enumerate(canonical_names, start=1):
        gcp_name = rev_aliases.get(name, name).upper()
        if gcp_name == "ELGEYO/MARAKWET":
            gcp_name = "ELGEYO/ MARAKWET"
        gcp_rows.append(
            {
                "county_name": gcp_name,
                "gcp_2020": gcp_year_bases[2020] + (gcp_year_rems[2020] if idx == 1 else 0),
                "gcp_2021": gcp_year_bases[2021] + (gcp_year_rems[2021] if idx == 1 else 0),
                "gcp_2022": gcp_year_bases[2022] + (gcp_year_rems[2022] if idx == 1 else 0),
                "gcp_2023": gcp_year_bases[2023] + (gcp_year_rems[2023] if idx == 1 else 0),
                "gcp_2024": gcp_year_bases[2024] + (gcp_year_rems[2024] if idx == 1 else 0),
                "_source": "knbs",
                "_dataset": "knbs_gcp2025",
                "_raw_run": run_ts,
                "_raw_file": "2025-Gross-County-Product.pdf",
                "_raw_page": 32,
                "_raw_row": idx,
                "_raw_sha256": "dummy",
                "_retrieved_at": "2026-10-14T00:00:00Z",
                "_pipeline_version": "0.1.0",
                "_git_sha": "dummy",
            }
        )
    gcp_tbl = pa.Table.from_pylist(gcp_rows)
    pq.write_table(gcp_tbl, gcp_dir / "part-0.parquet")

    # GCP Table 10 (Constant 2016 Prices)
    const_dir = target_dir / "bronze/knbs/knbs_gcp2025_constant" / f"raw_run={run_ts}"
    const_dir.mkdir(parents=True, exist_ok=True)
    const_totals = {2020: 8019178, 2021: 8597270, 2022: 9000636, 2023: 9537313, 2024: 9990769}
    const_bases = {y: tot // 47 for y, tot in const_totals.items()}
    const_rems = {y: tot % 47 for y, tot in const_totals.items()}
    const_rows = []
    for idx, name in enumerate(canonical_names, start=1):
        gcp_name = rev_aliases.get(name, name).upper()
        if gcp_name == "ELGEYO/MARAKWET":
            gcp_name = "ELGEYO/ MARAKWET"
        const_rows.append(
            {
                "county_name": gcp_name,
                "gcp_2020": const_bases[2020] + (const_rems[2020] if idx == 1 else 0),
                "gcp_2021": const_bases[2021] + (const_rems[2021] if idx == 1 else 0),
                "gcp_2022": const_bases[2022] + (const_rems[2022] if idx == 1 else 0),
                "gcp_2023": const_bases[2023] + (const_rems[2023] if idx == 1 else 0),
                "gcp_2024": const_bases[2024] + (const_rems[2024] if idx == 1 else 0),
                "_source": "knbs",
                "_dataset": "knbs_gcp2025_constant",
                "_raw_run": run_ts,
                "_raw_file": "2025-Gross-County-Product.pdf",
                "_raw_page": 44,
                "_raw_row": idx,
                "_raw_sha256": "dummy",
                "_retrieved_at": "2026-10-14T00:00:00Z",
                "_pipeline_version": "0.1.0",
                "_git_sha": "dummy",
            }
        )
    pq.write_table(pa.Table.from_pylist(const_rows), const_dir / "part-0.parquet")

    # GCP Table 1 (Actual 2019 + Projected 2020-2024 Population)
    pop_dir = target_dir / "bronze/knbs/knbs_gcp2025_population" / f"raw_run={run_ts}"
    pop_dir.mkdir(parents=True, exist_ok=True)
    pop_totals = {
        2019: 47564296,
        2020: 48817520,
        2021: 49720208,
        2022: 50622897,
        2023: 51525585,
        2024: 52428273,
    }
    pop_bases = {y: tot // 47 for y, tot in pop_totals.items()}
    pop_rems = {y: tot % 47 for y, tot in pop_totals.items()}
    pop_rows = []
    for idx, name in enumerate(canonical_names, start=1):
        pop_name = rev_aliases.get(name, name).upper()
        pop_rows.append(
            {
                "county_name": pop_name,
                "pop_2019": pop_bases[2019] + (pop_rems[2019] if idx == 1 else 0),
                "land_area_sq_km": 1000.0 + idx * 10.0,
                "density_2019": 500 + idx,
                "pop_2020": pop_bases[2020] + (pop_rems[2020] if idx == 1 else 0),
                "pop_2021": pop_bases[2021] + (pop_rems[2021] if idx == 1 else 0),
                "pop_2022": pop_bases[2022] + (pop_rems[2022] if idx == 1 else 0),
                "pop_2023": pop_bases[2023] + (pop_rems[2023] if idx == 1 else 0),
                "pop_2024": pop_bases[2024] + (pop_rems[2024] if idx == 1 else 0),
                "_source": "knbs",
                "_dataset": "knbs_gcp2025_population",
                "_raw_run": run_ts,
                "_raw_file": "2025-Gross-County-Product.pdf",
                "_raw_page": 18,
                "_raw_row": idx,
                "_raw_sha256": "dummy",
                "_retrieved_at": "2026-10-14T00:00:00Z",
                "_pipeline_version": "0.1.0",
                "_git_sha": "dummy",
            }
        )
    pq.write_table(pa.Table.from_pylist(pop_rows), pop_dir / "part-0.parquet")

    # World Bank
    wb_dir = target_dir / "bronze/worldbank/worldbank_population" / f"raw_run={run_ts}"
    wb_dir.mkdir(parents=True, exist_ok=True)
    wb_rows = [
        {
            "country_iso3": "KEN",
            "country_name": "Kenya",
            "indicator_id": "SP.POP.TOTL",
            "indicator_name": "Population, total",
            "year": 2020,
            "value": 53000000.0,
            "_source": "worldbank",
            "_dataset": "worldbank_population",
            "_raw_run": run_ts,
            "_raw_file": "worldbank_population.json",
            "_raw_sha256": "dummy",
            "_retrieved_at": "2026-10-14T00:00:00Z",
            "_pipeline_version": "0.1.0",
            "_git_sha": "dummy",
        },
        {
            "country_iso3": "KEN",
            "country_name": "Kenya",
            "indicator_id": "SP.POP.GROW",
            "indicator_name": "Population growth (annual %)",
            "year": 2020,
            "value": 2.1,
            "_source": "worldbank",
            "_dataset": "worldbank_population",
            "_raw_run": run_ts,
            "_raw_file": "worldbank_population.json",
            "_raw_sha256": "dummy",
            "_retrieved_at": "2026-10-14T00:00:00Z",
            "_pipeline_version": "0.1.0",
            "_git_sha": "dummy",
        },
    ]
    wb_tbl = pa.Table.from_pylist(wb_rows)
    pq.write_table(wb_tbl, wb_dir / "part-0.parquet")


if __name__ == "__main__":
    generate_synthetic_lake(Path("tests/data/synthetic_lake"))
    print("Generated synthetic lakehouse in tests/data/synthetic_lake")
