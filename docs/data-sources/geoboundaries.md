# geoBoundaries – Kenya Administrative Boundaries (ADM1)

**License check / retrieval date:** 2026-10-13 (Run: `20261012T232903Z`)

## Overview

geoBoundaries is an open database of political administrative boundaries maintained by the William & Mary geoLab. We ingest the **full-resolution GeoJSON** for Kenya First-Level Administrative Divisions (ADM1 – 47 Counties) along with the raw metadata response.

## Provenance & Metadata

From the raw metadata (`metadata.json`):

- **Boundary ID:** `KEN-ADM1-32016919`
- **Boundary ISO:** `KEN`
- **Boundary Type / Level:** `ADM1` (Counties)
- **Feature Count:** 47 administrative units
  - Geometry distribution: 43 `Polygon`, 4 `MultiPolygon`.
  - The 4 `MultiPolygon` counties verified from the data are: **Lamu**, **Kilifi**, **Kwale**, and **Mombasa** (coastal island/archipelago areas).
- **Boundary Year Represented:** `2020`
  > **Note on Temporal Scope:** Boundaries reflect the year **2020** (per `boundaryYearRepresented`), not "today". Kenya county boundaries were established under the 2010 Constitution and demarcated in subsequent years; analyses must note this representation year.
- **Underlying Boundary Source:** RCMRD Africa GeoPortal (`rcmrd.africageoportal.com/datasets/africageoportal`)
- **Boundary Source URL:** `rcmrd.africageoportal.com/datasets/africageoportal`
- **License Detail:** `licenseDetail: "nan"` is a literal string — a pandas NaN that leaked upstream. Raw preserves it, but nothing downstream may treat it as a real value.
- **Source Data Update Date:** `Thu Jan 19 07:31:04 2023`
- **geoBoundaries Build Date:** `Dec 12, 2023`
- **Pinned Download URL:** `https://github.com/wmgeolab/geoBoundaries/raw/9469f09/releaseData/gbOpen/KEN/ADM1/geoBoundaries-KEN-ADM1.geojson`

## Licensing & Attribution

- **Compilation License (`gbOpen`):** CC BY 4.0 compliant compilation.
- **Underlying Source License:**
  > geoBoundaries metadata lists the source license as "Public Domain" (source: RCMRD Africa GeoPortal). RCMRD's own terms were not independently verified. Attribution to geoBoundaries and RCMRD is retained regardless.

### Required Attribution

```text
geoBoundaries, William & Mary geoLab (Runfola et al. 2020, doi:10.1371/journal.pone.0231866); underlying source per metadata.json
```

Citation:
> Runfola, D. et al. (2020) "geoBoundaries: A global database of political administrative boundaries." *PLOS ONE* 15(4): e0231866. <https://doi.org/10.1371/journal.pone.0231866>
