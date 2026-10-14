from pathlib import Path

import pyarrow as pa
import pytest

from kenya_lakehouse.transformation.county_crosswalk import (
    CountyMatch,
    CrosswalkError,
    load_aliases,
    match_counties,
    normalize_name,
)


def _make_tables(
    census_rows: list[tuple[str, int]],
    geo_rows: list[tuple[str, str, str]],
) -> tuple[pa.Table, pa.Table]:
    census_t = pa.table(
        {
            "county_name": pa.array([r[0] for r in census_rows], pa.string()),
            "total": pa.array([r[1] for r in census_rows], pa.int32()),
        }
    )
    geo_t = pa.table(
        {
            "shape_name": pa.array([r[0] for r in geo_rows], pa.string()),
            "shape_iso": pa.array([r[1] for r in geo_rows], pa.string()),
            "shape_id": pa.array([r[2] for r in geo_rows], pa.string()),
        }
    )
    return census_t, geo_t


def test_normalize_name() -> None:
    assert normalize_name("Elgeyo-Marakwet") == "elgeyomarakwet"
    assert normalize_name("Elgeyo/Marakwet") == "elgeyomarakwet"
    assert normalize_name("Murang'a") == "muranga"
    assert normalize_name("Taita Taveta") == "taitataveta"
    assert normalize_name("  NAIROBI CITY  ") == "nairobicity"


def test_load_real_alias_config() -> None:
    aliases = load_aliases(Path("configs/crosswalks/county_aliases.yaml"))
    assert aliases["Elgeyo/Marakwet"] == "Elgeyo-Marakwet"
    assert aliases["Nairobi City"] == "Nairobi"
    assert aliases["Taita/Taveta"] == "Taita Taveta"
    assert aliases["Tharaka-Nithi"] == "Tharaka"


def test_exact_1_to_1_matching_passes() -> None:
    census_t, geo_t = _make_tables(
        [("Mombasa", 1000), ("Kwale", 2000)],
        [("Mombasa", "KE-01", "ID1"), ("Kwale", "KE-02", "ID2")],
    )
    matches = match_counties(census_t, geo_t, {})
    assert len(matches) == 2
    assert matches[0] == CountyMatch(
        census_county_name="Kwale",
        canonical_name="Kwale",
        shape_iso="KE-02",
        shape_id="ID2",
        population_total=2000,
    )


def test_aliases_applied_successfully() -> None:
    census_t, geo_t = _make_tables(
        [("Nairobi City", 4000), ("Taita/Taveta", 300)],
        [("Nairobi", "KE-47", "ID47"), ("Taita Taveta", "KE-06", "ID6")],
    )
    aliases = {"Nairobi City": "Nairobi", "Taita/Taveta": "Taita Taveta"}
    matches = match_counties(census_t, geo_t, aliases)
    assert len(matches) == 2
    assert matches[0].canonical_name == "Nairobi"
    assert matches[0].census_county_name == "Nairobi City"
    assert matches[1].canonical_name == "Taita Taveta"


def test_unmatched_census_county_fails_naming_leftovers() -> None:
    census_t, geo_t = _make_tables(
        [("Mombasa", 1000), ("Atlantis", 50)],
        [("Mombasa", "KE-01", "ID1"), ("Kwale", "KE-02", "ID2")],
    )
    with pytest.raises(CrosswalkError) as exc_info:
        match_counties(census_t, geo_t, {})
    msg = str(exc_info.value)
    assert "unmatched Census counties" in msg
    assert "Atlantis" in msg
    assert "unmatched GeoBoundaries counties" in msg
    assert "Kwale" in msg


def test_duplicate_census_match_fails() -> None:
    census_t, geo_t = _make_tables(
        [("Mombasa", 1000), ("Mombasa County", 1200)],
        [("Mombasa", "KE-01", "ID1")],
    )
    aliases = {"Mombasa County": "Mombasa"}
    with pytest.raises(CrosswalkError) as exc_info:
        match_counties(census_t, geo_t, aliases)
    assert "duplicate matched Census counties" in str(exc_info.value)


def test_missing_required_column_raises_error() -> None:
    bad_census = pa.table({"county_name": ["Mombasa"]})  # missing total
    _, geo_t = _make_tables([], [("Mombasa", "KE-01", "ID1")])
    with pytest.raises(CrosswalkError, match="Census table missing required column: 'total'"):
        match_counties(bad_census, geo_t, {})


def test_uppercase_county_names_match_canonical() -> None:
    census_t, geo_t = _make_tables(
        [("NAIROBI CITY", 4000), ("MOMBASA", 1000), ("THARAKA-NITHI", 300)],
        [("Nairobi", "KE-47", "ID47"), ("Mombasa", "KE-01", "ID1"), ("Tharaka", "KE-41", "ID41")],
    )
    aliases = {"Nairobi City": "Nairobi", "Tharaka-Nithi": "Tharaka"}
    matches = match_counties(census_t, geo_t, aliases)
    assert len(matches) == 3
    assert {m.canonical_name for m in matches} == {"Nairobi", "Mombasa", "Tharaka"}


def test_match_counties_with_gcp_table() -> None:
    census_t, geo_t = _make_tables(
        [("Mombasa", 1000), ("Kwale", 2000)],
        [("Mombasa", "KE-01", "ID1"), ("Kwale", "KE-02", "ID2")],
    )
    gcp_t = pa.table({"county_name": ["MOMBASA", "KWALE"]})
    matches = match_counties(census_t, geo_t, {}, gcp_table=gcp_t)
    assert len(matches) == 2
    assert matches[0].canonical_name == "Kwale"
    assert matches[0].gcp_county_name == "KWALE"
    assert matches[1].canonical_name == "Mombasa"
    assert matches[1].gcp_county_name == "MOMBASA"


def test_match_counties_with_unmatched_gcp_fails() -> None:
    census_t, geo_t = _make_tables(
        [("Mombasa", 1000), ("Kwale", 2000)],
        [("Mombasa", "KE-01", "ID1"), ("Kwale", "KE-02", "ID2")],
    )
    gcp_t = pa.table({"county_name": ["MOMBASA", "UNKNOWN"]})
    with pytest.raises(CrosswalkError, match="unmatched GCP counties"):
        match_counties(census_t, geo_t, {}, gcp_table=gcp_t)


def test_match_counties_with_duplicate_gcp_fails() -> None:
    census_t, geo_t = _make_tables(
        [("Mombasa", 1000)],
        [("Mombasa", "KE-01", "ID1")],
    )
    gcp_t = pa.table({"county_name": ["MOMBASA", "Mombasa"]})
    with pytest.raises(CrosswalkError, match="duplicate matched GCP counties"):
        match_counties(census_t, geo_t, {}, gcp_table=gcp_t)


def test_match_counties_gcp_missing_column() -> None:
    census_t, geo_t = _make_tables([("Mombasa", 1000)], [("Mombasa", "KE-01", "ID1")])
    gcp_t = pa.table({"bad_col": ["MOMBASA"]})
    with pytest.raises(CrosswalkError, match="GCP table missing required column: 'county_name'"):
        match_counties(census_t, geo_t, {}, gcp_table=gcp_t)


def test_write_crosswalk_parquet_atomic(tmp_path: Path) -> None:
    from kenya_lakehouse.transformation.county_crosswalk import write_crosswalk_parquet

    alias_file = tmp_path / "aliases.yaml"
    alias_file.write_text("aliases:\n  Nairobi City: Nairobi\n")

    # Set up mock bronze layout
    for src, ds, tbl in [
        (
            "knbs",
            "knbs_census2019_vol1",
            pa.table({"county_name": ["Nairobi City"], "total": [4000]}),
        ),
        (
            "geoboundaries",
            "geoboundaries_kenya_adm1",
            pa.table({"shape_name": ["Nairobi"], "shape_iso": ["KE-47"], "shape_id": ["ID47"]}),
        ),
        (
            "knbs",
            "knbs_gcp2025",
            pa.table({"county_name": ["NAIROBI CITY"]}),
        ),
    ]:
        p = tmp_path / "bronze" / src / ds / "raw_run=20261014T000000Z"
        p.mkdir(parents=True)
        import pyarrow.parquet as pq

        pq.write_table(tbl, p / "part-0.parquet")

    out_file = write_crosswalk_parquet(tmp_path, alias_file)
    assert out_file.is_file()
    assert (tmp_path / "silver" / "crosswalk" / "_crosswalk_manifest.json").is_file()

    import pyarrow.parquet as pq

    written = pq.read_table(out_file)
    assert written.num_rows == 1
    assert written.column_names == [
        "county_iso",
        "canonical_name",
        "shape_id",
        "census_county_name",
        "gcp_county_name",
    ]
    assert written["county_iso"].to_pylist() == ["KE-47"]
    assert written["canonical_name"].to_pylist() == ["Nairobi"]
    assert written["census_county_name"].to_pylist() == ["Nairobi City"]
    assert written["gcp_county_name"].to_pylist() == ["NAIROBI CITY"]
