# Kenya National Bureau of Statistics (KNBS) Datasets

**Retrieval date / Ingestion status:** Unverified / Pending manual download

---

## 1. Provenance & Compliance Notice

KNBS has no confirmed open license and restricts automated access (e.g. web scraping, automated download scripts). Consequently:

- **No automated HTTP downloads:** Automated retrieval against `knbs.or.ke` is strictly forbidden in our pipelines.
- **Manual ingestion protocol:** Users download the PDF report manually via their browser, and provide the local file path to the pipeline via `lakehouse ingest <dataset> --file <path>`.
- **Integrity verification:** The pipeline verifies the local file against magic bytes (`%PDF-`) and an expected SHA-256 fingerprint once pinned.
- **Redistribution & Cloud Storage Policy:**
  - The raw PDF and derived parquet datasets must **never** be committed to version control or redistributed publicly.
  - S3 and MinIO storage buckets are strictly configured as private repositories with Block Public Access unconditionally enforced (`block_public_acls`, `block_public_policy`, `ignore_public_acls`, `restrict_public_buckets`).
  - IAM credentials accessing S3/MinIO follow prefix-scoped least privilege and require TLS in transit. No public read access is ever granted.

---

## 2. Terms of Service & Robots.txt Verification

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

---

## 3. 2019 Census Volume I: Population by County and Sub-County

### Census Overview

The Kenya National Bureau of Statistics (KNBS) is the principal agency of the Government of Kenya responsible for collecting, compiling, analyzing, and disseminating official statistical information.

This dataset covers the **2019 Kenya Population and Housing Census Volume I: Population by County and Sub-County (November 2019)**.

### Census Dataset Details

- **Dataset Name:** `knbs_census2019_vol1`
- **Source URL:** `https://www.knbs.or.ke/wp-content/uploads/2023/09/2019-Kenya-population-and-Housing-Census-Volume-1-Population-By-County-And-Sub-County.pdf`
- **Filename:** `2019-census-volume-1.pdf`
- **License Status:** `UNVERIFIED: no open license found; KNBS terms not confirmed. Do not redistribute.`
- **Required Attribution:** `Kenya National Bureau of Statistics: 2019 Kenya Population and Housing Census, Volume I: Population by County and Sub-County (November 2019)`

### Census Table Selection & Chapter 2 Analysis

#### Selected Census Table

- **Title:** `Table 2. 2: Distribution of Population by Sex and County`
- **Page Location:** Page 17 (printed page 7)
- **Scope & Grain:** Total enumerated population across Kenya at the county grain (47 counties) with columns for Male, Female, Intersex, and Total.

#### Alternative Census Tables Examined & Reason for Rejection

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

---

## 4. Gross County Product (GCP) 2025

### GCP Overview

The **Gross County Product (GCP) 2025** report is the fifth edition in the KNBS GCP series, published in December 2025. It provides economic measurements across Kenya's 47 counties for the five-year period 2020 to 2024.

### GCP Dataset Details

- **Dataset Name:** `knbs_gcp2025`
- **Source URL:** `https://www.knbs.or.ke/wp-content/uploads/2025/12/2025-Gross-County-Product.pdf`
- **Portal URL:** `https://www.knbs.or.ke/gross-county-product/`
- **Filename:** `2025-Gross-County-Product.pdf`
- **Edition:** `2025`
- **License Status:** `UNVERIFIED: no open license found; KNBS terms not confirmed. Do not redistribute.`
- **Required Attribution:** `Kenya National Bureau of Statistics: Gross County Product 2025 (December 2025)`

### GCP Table Selection & Comparative Analysis

#### Selected Primary GCP Table

- **Title:** `Table 8: Gross County Product at Current Prices+, 2020–2024`
- **Location:** PDF pages 32–33 (printed pages 18–19)
- **Scope & Grain:** County-level nominal Gross County Product (47 counties) across 5 years (2020–2024) in KSh Million, followed by a printed national total row.
- **Selection Rationale:** Nominal GCP in KSh Million is the authoritative headline economic indicator at the county level, directly reconcilable against the printed national total.

#### Alternative GCP Tables Examined & Reason for Rejection

- **Table 9 (PDF pages 34–35, printed pages 20–21):**
  *Title:* `County Contribution to Gross Value Added+, 2020–2024`
  *Rejection Reason:* Normalized percentage shares (%) of national GVA. Can be derived analytically downstream from nominal GCP.
- **Table 10 (PDF pages 44–45, printed pages 30–31):**
  *Title:* `Gross County Product at Constant 2016 Prices+, 2020–2024`
  *Rejection Reason:* Real GCP deflated using national-level implicit deflators (2016 base). Valuable for growth rate analysis, but secondary to headline nominal production in the baseline Bronze layer.
- **Annexe IV (PDF pages 59–60, printed pages 45–46):**
  *Title:* `Annexe IV: GCP Per Capita+, 2020–2024`
  *Rejection Reason:* Derived indicator (`nominal GCP / projected county population`) in KSh. Lacks an additive national total row for contract validation. Can be computed with higher precision downstream by combining GCP Bronze and Census Bronze.
- **Annexes I–III (PDF pages 52–58, printed pages 38–44):**
  *Title:* `Annexes I - III: GVA at Current Prices by County and Industry`
  *Rejection Reason:* Multi-industry sectoral breakdowns across 20+ economic sectors for individual years. Exceeds the county x year aggregate headline scope for this milestone.
