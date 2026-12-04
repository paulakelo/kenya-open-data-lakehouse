# Kenya Open Data Lakehouse: Serving API

A high-performance, lightweight Go HTTP microservice that serves Kenya statistical, demographic, economic, and spatial datasets directly from the PostgreSQL/PostGIS serving layer.

---

## 1. Architectural Highlights

- **Standard Library Routing (Go 1.22+)**: Leverages enhanced `net/http.ServeMux` path matching and path parameter extraction with zero heavy routing framework dependencies.
- **High-Throughput Connection Pooling**: Connects via `github.com/jackc/pgx/v5/pgxpool` with automatic health checks, connection lifetime limits, and connection reuse.
- **Least-Privilege Security**: Runs under the dedicated `lakehouse_reader` PostgreSQL role with read-only permissions (`SELECT` only).
- **Direct GeoJSON Streaming**: Pre-serialized RFC 7946 GeoJSON collections and features are queried directly from PostGIS views (`serving.v_county_geojson_collection` and `serving.v_county_geojson_feature`), eliminating in-memory JSON serialization overhead in Go.
- **Resilience & Observability**: Structured request logging middleware, panic recovery, CORS support for browser frontends, and graceful shutdown on `SIGINT`/`SIGTERM`.

---

## 2. API Endpoints

| Method | Path | Description | Response Content-Type |
| :--- | :--- | :--- | :--- |
| `GET` | `/healthz` | Health and database connectivity check | `application/json` |
| `GET` | `/api/v1/counties` | List all 47 counties (supports `?sort=name\|population\|population2024\|gcp\|real_gcp\|real_growth\|gcp_per_capita\|area\|density` & `?order=asc\|desc`) | `application/json` |
| `GET` | `/api/v1/counties/compare` | Side-by-side peer comparison for 2–8 counties (`?isos=KE-30,KE-28,KE-31`) with national medians | `application/json` |
| `GET` | `/api/v1/counties/{iso}` | Detailed profile for a county (demographics, 2020–2024 nominal/real GCP history, benchmarks, neighbors) | `application/json` |
| `GET` | `/api/v1/spatial/counties.geojson` | Full-country RFC 7946 GeoJSON FeatureCollection | `application/geo+json` |
| `GET` | `/api/v1/spatial/counties/{iso}` | Single county GeoJSON Feature (supports optional `.geojson` suffix) | `application/geo+json` |
| `GET` | `/api/v1/spatial/neighbors/{iso}` | Topological county neighbors and shared boundary length (km) | `application/json` |
| `GET` | `/api/v1/national/indicators` | National World Bank demographic time series (optional `?indicator_id=...`) | `application/json` |

---

## 3. Running & Testing

### Prerequisites
PostgreSQL container must be running:
```bash
make db-up
```

### Build Binary
```bash
make api-build
# Produces static binary in services/api/bin/server
```

### Run Server Locally
```bash
make api-run
# Listens on http://localhost:8000
```

### Run Tests with Race Detector
```bash
make api-test
```

---

## 4. Example Queries

```bash
# 1. Health probe
curl -s http://localhost:8000/healthz

# 2. Top 5 densest counties in Kenya
curl -s "http://localhost:8000/api/v1/counties?sort=density&order=desc" | jq '.[0:5]'

# 3. County details for Nairobi (KE-30)
curl -s http://localhost:8000/api/v1/counties/KE-30 | jq .

# 4. Side-by-side comparison across peer counties
curl -s "http://localhost:8000/api/v1/counties/compare?isos=KE-30,KE-28,KE-31" | jq .

# 4. Stream Kenya nationwide GeoJSON FeatureCollection
curl -s http://localhost:8000/api/v1/spatial/counties.geojson | jq '.type, (.features | length)'

# 5. Nairobi topological neighbors and boundary lengths
curl -s http://localhost:8000/api/v1/spatial/neighbors/KE-30 | jq .
```
