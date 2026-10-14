# Kenya National Bureau of Statistics (KNBS) – 2019 Census Volume I

**Retrieval date / Ingestion status:** Unverified / Pending manual download

## Overview

The Kenya National Bureau of Statistics (KNBS) is the principal agency of the Government of Kenya responsible for collecting, compiling, analyzing, and disseminating official statistical information.

This dataset covers the **2019 Kenya Population and Housing Census Volume I: Population by County and Sub-County (November 2019)**.

## Provenance & Compliance Notice

KNBS has no confirmed open license and restricts automated access (e.g. web scraping, automated download scripts). Consequently:

- **No automated HTTP downloads:** Automated retrieval against `knbs.or.ke` is strictly forbidden in our pipelines.
- **Manual ingestion protocol:** Users download the PDF report manually via their browser, and provide the local file path to the pipeline via `lakehouse ingest knbs_census2019_vol1 --file <path>`.
- **Integrity verification:** The pipeline verifies the local file against magic bytes (`%PDF-`) and an expected SHA-256 fingerprint once pinned.
- **Redistribution:** The raw PDF must **never** be committed to version control or redistributed publicly.

## Terms of Service & Robots.txt Verification

*Note: The following entries must be verified and recorded manually by the project owner.*

- **Robots.txt URL:** `https://www.knbs.or.ke/robots.txt`
  - Exact wording / directives:

    ```text
    User-agent: *
    Disallow: /wp-admin/
    Allow: /wp-admin/admin-ajax.php

    Sitemap: https://www.knbs.or.ke/sitemap_index.xml
    ```

- **Terms / Copyright URL:** `[PLACEHOLDER: Record exact URL of KNBS Terms / Copyright]`
  - Exact wording: `[PLACEHOLDER: Record exact licensing/terms wording]`

## Dataset Details

- **Dataset Name:** `knbs_census2019_vol1`
- **Source URL:** `https://www.knbs.or.ke/wp-content/uploads/2023/09/2019-Kenya-population-and-Housing-Census-Volume-1-Population-By-County-And-Sub-County.pdf`
- **Filename:** `2019-census-volume-1.pdf`
- **License Status:** `UNVERIFIED: no open license found; KNBS terms not confirmed. Do not redistribute.`
- **Required Attribution:** `Kenya National Bureau of Statistics: 2019 Kenya Population and Housing Census, Volume I: Population by County and Sub-County (November 2019)`

## Table Selection & Chapter 2 Analysis

### Selected Table

- **Title:** `Table 2. 2: Distribution of Population by Sex and County`
- **Page Location:** Page 17 (printed page 7)
- **Scope & Grain:** Total enumerated population across Kenya at the county grain (47 counties) with columns for Male, Female, Intersex, and Total.

### Alternative Tables Examined & Reason for Rejection

- **Table 2.1 (Page 15, printed page 5):**
  *Title:* `Census Indicators at a Glance, 2019`
  *Rejection Reason:* National-level summary indicators rounded to thousands; lacks county grain.
- **Table 2.3 (Page 19, printed page 9):**
  *Title:* `Distribution of Population, Number of Households and Average Household Size by County`
  *Rejection Reason:* Covers population residing exclusively in conventional households (national total 47,213,282), excluding institutional populations (prisons, hospitals, hotels, outdoor sleepers).
- **Table 2.4 (Page 20, printed page 10):**
  *Title:* `Distribution of Population, Land Area and Population Density by County`
  *Rejection Reason:* Focuses on geographic area and density calculations; does not provide the sex distribution breakdown.
- **Table 2.5 (Pages 22–30):**
  *Title:* `Distribution of Population by Sex and Sub-County`
  *Rejection Reason:* Sub-county administrative grain across 9 continuation pages; exceeds the ADM1 county boundary scope.
