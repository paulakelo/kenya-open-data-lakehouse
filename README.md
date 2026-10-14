# kenya-open-data-lakehouse

[![CI](https://github.com/paulakelo/kenya-open-data-lakehouse/actions/workflows/ci.yml/badge.svg)](https://github.com/paulakelo/kenya-open-data-lakehouse/actions/workflows/ci.yml)

Open data lakehouse pipeline for Kenya statistical and spatial indicators.

## Data Sources

- **World Bank (World Development Indicators):** National demographic indicators (total population, population growth) under CC BY 4.0.
- **geoBoundaries (Kenya ADM1 - Counties):** Full-resolution administrative county boundaries compiled by William & Mary geoLab (`gbOpen` CC BY 4.0 compliant compilation, underlying RCMRD source in Public Domain).
  - *Temporal Caveat:* Ingested county boundaries reflect **2020** (`boundaryYearRepresented: "2020"`), not "today".
