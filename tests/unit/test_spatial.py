import pyarrow as pa
import shapely

from kenya_lakehouse.validation.spatial import validate_spatial

from .helpers import make_geo_contract

_contract = make_geo_contract()
assert _contract.spatial is not None
SPEC = _contract.spatial
BOWTIE = shapely.Polygon([(36, 0), (37, 1), (37, 0), (36, 1)])  # self-intersecting
GOOD = shapely.box(36, 0, 37, 1)


def geom_table(*geoms: shapely.Geometry) -> pa.Table:
    return pa.table({"geometry": pa.array([shapely.to_wkb(g) for g in geoms], pa.binary())})


def test_valid_geometries_pass():
    assert validate_spatial(geom_table(GOOD, shapely.box(38, 1, 39, 2)), SPEC) == []


def test_self_intersection_flagged():
    failures = validate_spatial(geom_table(GOOD, BOWTIE), SPEC)
    assert any("invalid geometries" in f and "Self-intersection" in f for f in failures)


def test_projected_coordinates_flagged_as_wrong_crs():
    failures = validate_spatial(geom_table(shapely.box(500000, 9900000, 510000, 9910000)), SPEC)
    assert any("wrong CRS" in f for f in failures)


def test_wrong_geometry_type_flagged():
    failures = validate_spatial(geom_table(shapely.Point(36.5, 0.5)), SPEC)
    assert any("not allowed" in f for f in failures)


def test_empty_geometry_flagged():
    assert any("empty" in f for f in validate_spatial(geom_table(GOOD, shapely.Polygon()), SPEC))


def test_z_coordinates_flagged():
    z_poly = shapely.Polygon([(36, 0, 5), (37, 0, 5), (37, 1, 5), (36, 1, 5)])
    assert any("Z" in f for f in validate_spatial(geom_table(z_poly), SPEC))


def test_missing_column():
    assert validate_spatial(pa.table({"x": [1]}), SPEC) == ["missing geometry column 'geometry'"]


def test_overlapping_geometries_flagged():
    overlapping_box = shapely.box(36.5, 0.5, 37.5, 1.5)
    failures = validate_spatial(geom_table(GOOD, overlapping_box), SPEC)
    assert any("overlapping geometry pairs" in f and "largest" in f for f in failures)


def test_edge_touching_geometries_pass():
    touching_box = shapely.box(37, 0, 38, 1)
    assert validate_spatial(geom_table(GOOD, touching_box), SPEC) == []


def test_geos_exception_in_overlap_handled(monkeypatch):
    from shapely.errors import GEOSException

    def _failing_inter(*args, **kwargs):
        raise GEOSException("simulated GEOS failure")

    monkeypatch.setattr(shapely, "intersection", _failing_inter)
    overlapping_box = shapely.box(36.5, 0.5, 37.5, 1.5)
    failures = validate_spatial(geom_table(GOOD, overlapping_box), SPEC)
    assert any("overlap check failed: simulated GEOS failure" in f for f in failures)
