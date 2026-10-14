import numpy as np
import pyarrow as pa
import shapely
from shapely.errors import GEOSException, ShapelyError

from kenya_lakehouse.validation.contract import SpatialSpec


def validate_spatial(table: pa.Table, spec: SpatialSpec) -> list[str]:
    """Return ALL spatial failures (empty list = pass)."""
    if spec.geometry_column not in table.column_names:
        return [f"missing geometry column {spec.geometry_column!r}"]

    column = table[spec.geometry_column]
    failures: list[str] = []
    if column.null_count:
        failures.append(f"{column.null_count} null geometries")
    wkb = [b for b in column.to_pylist() if b is not None]
    if not wkb:
        return [*failures, "no geometries to validate"]
    try:
        geoms = shapely.from_wkb(wkb)
    except ShapelyError as exc:
        return [*failures, f"unreadable WKB: {exc}"]

    empty = shapely.is_empty(geoms)
    if empty.any():
        failures.append(f"{int(empty.sum())} empty geometries")

    bad_types = sorted({g.geom_type for g in geoms} - set(spec.geometry_types))
    if bad_types:
        failures.append(f"geometry types {bad_types} not allowed (allowed: {spec.geometry_types})")

    if shapely.has_z(geoms).any():
        failures.append("geometries have Z coordinates (expected 2D)")

    if spec.require_valid:
        invalid = np.flatnonzero(~shapely.is_valid(geoms))
        if len(invalid):
            reasons = list(shapely.is_valid_reason(geoms[invalid[:3]]))
            msg = f"{len(invalid)} invalid geometries (rows {invalid[:5].tolist()}): {reasons}"
            failures.append(msg)

    nonempty = geoms[~empty]
    if len(nonempty):
        minx, miny, maxx, maxy = shapely.total_bounds(nonempty)
        bx0, by0, bx1, by1 = spec.bbox
        if minx < bx0 or miny < by0 or maxx > bx1 or maxy > by1:
            failures.append(
                f"coordinates [{minx:.3f}, {miny:.3f}, {maxx:.3f}, {maxy:.3f}] fall outside "
                f"bbox {list(spec.bbox)} (wrong CRS?)"
            )

    if spec.max_overlap_area is not None and len(nonempty) > 1:
        try:
            tree = shapely.STRtree(nonempty)
            pairs = tree.query(nonempty, predicate="intersects")
            mask = pairs[0] < pairs[1]
            left, right = pairs[0][mask], pairs[1][mask]
            if len(left):
                inter = shapely.intersection(nonempty[left], nonempty[right])
                areas = shapely.area(inter)
                bad = areas > spec.max_overlap_area
                if bad.any():
                    max_overlap = float(areas[bad].max())
                    failures.append(
                        f"{int(bad.sum())} overlapping geometry pairs "
                        f"(largest {max_overlap:.3e} deg²)"
                    )
        except GEOSException as exc:
            failures.append(f"overlap check failed: {exc}")

    return failures
