# Decision: CI Hermetic Testing & Synthetic Fixtures for KNBS Data

## Status

Accepted

## Context

The CI pipeline runs automated quality gates (`make check`: linting, strict type checking, and unit tests) across supported Python runtimes on every push and pull request.

The lakehouse ingests data from multiple sources with distinct licensing profiles:
1. **World Bank & geoBoundaries**: Openly licensed (CC BY 4.0 / gbOpen) with public APIs.
2. **Kenya National Bureau of Statistics (KNBS)**: Official statistical publications (e.g., 2019 Population and Housing Census Vol. I, 2025 Gross County Product report). KNBS does not provide an open data license, prohibits automated scraping, and restricts redistribution of its raw documents.

In addition to legal constraints, testing against real multi-megabyte PDFs in CI introduces:
- Network dependencies, latency, and potential flakiness from remote downloads.
- Inability to systematically test negative cases (e.g., corrupted totals, malformed headers, invalid schemas, missing columns) without altering real source artifacts.

## Decision

1. **Synthetic Fixtures Only in CI**: CI test suites must run completely hermetically using synthetic in-memory fixtures. No raw KNBS PDFs or copyrighted materials may be committed to Git or fetched during CI.
2. **Network Isolation**: All network-hitting integration tests (tagged `@pytest.mark.integration`) are excluded from CI runs via `pytest -m "not integration"`.
3. **Negative Testing via Synthetic Scenarios**: Parser edge cases (e.g., multi-page continuation, wrapped county lines, non-numeric values, and rounding discrepancies) and contract violation rollbacks must be exercised through programmatic test mocks and minimal synthetic inputs.
4. **Local-Only Real Ingestion**: End-to-end validation against actual KNBS publications remains a manual, local-first workflow executed by the data engineer (`lakehouse ingest <dataset> --file <path>`) with pinned SHA-256 verification.

## Consequences

- **Compliance**: Eliminates risk of redistributing unlicensed or copyrighted data on public infrastructure.
- **Speed & Reliability**: CI runs execute in seconds with zero network dependence or flakiness.
- **Robust Quality Gate**: Contract rules and rollback mechanisms are rigorously validated against controlled anomalous data that would never appear in a single static real document.
- **Maintenance**: Schema changes in newly released KNBS reports must be probed and tested locally before committing updated contracts and synthetic fixtures.
