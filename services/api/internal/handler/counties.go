package handler

import (
	"context"
	"errors"
	"fmt"
	"net/http"
	"strings"
	"time"

	"github.com/jackc/pgx/v5"
	"github.com/paulakelo/kenya-open-data-lakehouse/services/api/internal/model"
)

var allowedSortColumns = map[string]string{
	"name":           "county_name",
	"population":     "population_2019",
	"population2024": "population_2024",
	"gcp":            "gcp_2024_ksh_million",
	"real_gcp":       "real_gcp_2024_2016_ksh_million",
	"real_growth":    "real_gcp_cagr_2020_2024_pct",
	"gcp_per_capita": "gcp_per_capita_2024_ksh",
	"area":           "area_sq_km",
	"density":        "population_density_per_sq_km",
}

// ListCounties retrieves summaries for all 47 Kenyan counties with sorting support.
func (h *Handler) ListCounties(w http.ResponseWriter, r *http.Request) {
	ctx, cancel := context.WithTimeout(r.Context(), 5*time.Second)
	defer cancel()

	sortParam := strings.ToLower(r.URL.Query().Get("sort"))
	orderParam := strings.ToUpper(r.URL.Query().Get("order"))

	sortCol, ok := allowedSortColumns[sortParam]
	if !ok {
		sortCol = "county_name"
	}

	orderDir := "ASC"
	if orderParam == "DESC" {
		orderDir = "DESC"
	}

	query := fmt.Sprintf(`
		SELECT
			county_iso,
			county_name,
			population_2019,
			population_2024,
			gcp_2024_ksh_million,
			real_gcp_2024_2016_ksh_million,
			real_gcp_cagr_2020_2024_pct,
			gcp_per_capita_2024_ksh,
			real_gcp_per_capita_2024_ksh,
			area_sq_km,
			population_density_per_sq_km,
			centroid_longitude,
			centroid_latitude
		FROM serving.v_county_spatial
		ORDER BY %s %s NULLS LAST;
	`, sortCol, orderDir)

	rows, err := h.pool.Query(ctx, query)
	if err != nil {
		writeError(w, http.StatusInternalServerError, "failed to query counties: "+err.Error())
		return
	}
	defer rows.Close()

	counties := make([]model.CountySummary, 0, 47)
	for rows.Next() {
		var c model.CountySummary
		if err := rows.Scan(
			&c.CountyISO,
			&c.CountyName,
			&c.Population2019,
			&c.Population2024,
			&c.GCP2024KShMillion,
			&c.RealGCP2024KShMillion,
			&c.RealGCPCAGR20202024Pct,
			&c.GCPPerCapita2024KSh,
			&c.RealGCPPerCapita2024KSh,
			&c.AreaSqKm,
			&c.PopulationDensityPerSqKm,
			&c.CentroidLongitude,
			&c.CentroidLatitude,
		); err != nil {
			writeError(w, http.StatusInternalServerError, "failed to scan county row: "+err.Error())
			return
		}
		counties = append(counties, c)
	}

	if err := rows.Err(); err != nil {
		writeError(w, http.StatusInternalServerError, "error reading county rows: "+err.Error())
		return
	}

	writeJSON(w, http.StatusOK, counties)
}

// GetCounty retrieves comprehensive demographics, GCP history, and neighbors for a single county.
func (h *Handler) GetCounty(w http.ResponseWriter, r *http.Request) {
	ctx, cancel := context.WithTimeout(r.Context(), 5*time.Second)
	defer cancel()

	iso := strings.ToUpper(strings.TrimSpace(r.PathValue("iso")))

	// 1. Query county profile & spatial metrics
	countyQuery := `
		SELECT
			d.county_iso,
			d.county_name,
			d.shape_id,
			d.census_county_name,
			d.gcp_county_name,
			s.population_2019,
			s.population_2024,
			s.population_census_year,
			p.male_population,
			p.female_population,
			p.intersex_population,
			s.gcp_2024_ksh_million,
			s.real_gcp_2024_2016_ksh_million,
			s.real_gcp_cagr_2020_2024_pct,
			s.gcp_per_capita_2024_ksh,
			s.real_gcp_per_capita_2024_ksh,
			s.area_sq_km,
			s.population_density_per_sq_km,
			s.centroid_longitude,
			s.centroid_latitude,
			s.bbox_xmin,
			s.bbox_ymin,
			s.bbox_xmax,
			s.bbox_ymax
		FROM serving.dim_county d
		LEFT JOIN serving.v_county_spatial s ON d.county_iso = s.county_iso
		LEFT JOIN serving.fact_county_population p ON d.county_iso = p.county_iso
		WHERE d.county_iso = $1;
	`

	var detail model.CountyDetail
	var bboxXmin, bboxYmin, bboxXmax, bboxYmax *float64

	err := h.pool.QueryRow(ctx, countyQuery, iso).Scan(
		&detail.CountyISO,
		&detail.CountyName,
		&detail.ShapeID,
		&detail.CensusCountyName,
		&detail.GCPCountyName,
		&detail.Population2019,
		&detail.Population2024,
		&detail.CensusYear,
		&detail.MalePopulation,
		&detail.FemalePopulation,
		&detail.IntersexPopulation,
		&detail.GCP2024KShMillion,
		&detail.RealGCP2024KShMillion,
		&detail.RealGCPCAGR20202024Pct,
		&detail.GCPPerCapita2024KSh,
		&detail.RealGCPPerCapita2024KSh,
		&detail.AreaSqKm,
		&detail.PopulationDensityPerSqKm,
		&detail.CentroidLongitude,
		&detail.CentroidLatitude,
		&bboxXmin,
		&bboxYmin,
		&bboxXmax,
		&bboxYmax,
	)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			writeError(w, http.StatusNotFound, fmt.Sprintf("county with ISO '%s' not found", iso))
			return
		}
		writeError(w, http.StatusInternalServerError, "failed to query county: "+err.Error())
		return
	}

	if bboxXmin != nil && bboxYmin != nil && bboxXmax != nil && bboxYmax != nil {
		detail.BBox = []float64{*bboxXmin, *bboxYmin, *bboxXmax, *bboxYmax}
	}

	// 2. Query GCP Time Series
	gcpQuery := `
		SELECT
			year,
			gcp_amount_ksh_million,
			real_gcp_2016_ksh_million,
			projected_population,
			gcp_per_capita_ksh,
			real_gcp_per_capita_2016_ksh
		FROM serving.fact_county_gcp
		WHERE county_iso = $1
		ORDER BY year ASC;
	`
	gcpRows, err := h.pool.Query(ctx, gcpQuery, iso)
	if err != nil {
		writeError(w, http.StatusInternalServerError, "failed to query gcp history: "+err.Error())
		return
	}
	defer gcpRows.Close()

	detail.GCPHistory = make([]model.GCPYearRecord, 0, 5)
	for gcpRows.Next() {
		var yr model.GCPYearRecord
		if err := gcpRows.Scan(
			&yr.Year,
			&yr.AmountKShMillion,
			&yr.RealAmount2016KShMil,
			&yr.ProjectedPopulation,
			&yr.GCPPerCapitaKSh,
			&yr.RealGCPPerCapita2016KSh,
		); err != nil {
			writeError(w, http.StatusInternalServerError, "failed to scan gcp record: "+err.Error())
			return
		}
		detail.GCPHistory = append(detail.GCPHistory, yr)
	}

	// 3. Query Topological Neighbors
	neighborQuery := `
		SELECT neighbor_iso, neighbor_name, shared_boundary_km
		FROM serving.v_county_neighbors
		WHERE county_iso = $1
		ORDER BY shared_boundary_km DESC;
	`
	neighborRows, err := h.pool.Query(ctx, neighborQuery, iso)
	if err != nil {
		writeError(w, http.StatusInternalServerError, "failed to query county neighbors: "+err.Error())
		return
	}
	defer neighborRows.Close()

	detail.Neighbors = make([]model.CountyNeighborSummary, 0)
	for neighborRows.Next() {
		var n model.CountyNeighborSummary
		if err := neighborRows.Scan(&n.NeighborISO, &n.NeighborName, &n.SharedBoundaryKM); err != nil {
			writeError(w, http.StatusInternalServerError, "failed to scan neighbor record: "+err.Error())
			return
		}
		detail.Neighbors = append(detail.Neighbors, n)
	}

	writeJSON(w, http.StatusOK, detail)
}
