# kenya-open-data-lakehouse

[![CI](https://github.com/paulakelo/kenya-open-data-lakehouse/actions/workflows/ci.yml/badge.svg)](https://github.com/paulakelo/kenya-open-data-lakehouse/actions/workflows/ci.yml)

Open data lakehouse pipeline for Kenya statistical and spatial indicators.

## Data Sources

- **World Bank (World Development Indicators):** National demographic indicators (total population, population growth) under CC BY 4.0.
- **geoBoundaries (Kenya ADM1 - Counties):** Full-resolution administrative county boundaries compiled by William & Mary geoLab (`gbOpen` CC BY 4.0 compliant compilation, underlying RCMRD source in Public Domain).
  - *Temporal Caveat:* Ingested county boundaries reflect **2020** (`boundaryYearRepresented: "2020"`), not "today".
- **KNBS 2019 Kenya Population and Housing Census (Volume 1):** County-level population distribution by sex. Manually ingested; no automated scraping.
- **KNBS Gross County Product 2025:** County-level economic output (Nominal GCP 2020–2024). Manually ingested; no automated scraping.

## Architecture & Storage

- **Local-First & Multi-Backend:** The lakehouse abstracts storage via a `LakeStore` protocol supporting local atomic directories (`LocalStore`) and S3-compatible object storage (`S3Store`).
- **Object Storage Support:** Runs seamlessly with local containerized MinIO (`http://127.0.0.1:9000`) for zero cloud spend, or AWS S3 for cloud deployment.
- **Infrastructure as Code:** OpenTofu / Terraform configs (`infra/terraform/`) provision S3 buckets with unconditional Block Public Access, object versioning, server-side AES256 encryption, TLS enforcement, lifecycle policies, and prefix-scoped least-privilege IAM policies.
- **Data Compliance:** Due to unconfirmed open licensing on KNBS reports, storage buckets remain strictly private with public access permanently blocked.
