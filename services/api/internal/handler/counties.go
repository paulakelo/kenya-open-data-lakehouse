package handler

import (
	"context"
	"errors"
	"fmt"
	"net/http"
	"regexp"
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

	// 4. Query Statistical & Neighbor Benchmarks
	bmQuery := `
		SELECT
			national_gcp_2024_share_pct,
			national_pop_2024_share_pct,
			nominal_gcp_yoy_2023_2024_pct,
			nominal_gcp_cagr_2020_2024_pct,
			national_median_gcp_2024_ksh_million,
			national_median_gcp_per_capita_2024_ksh,
			national_median_real_gcp_cagr_pct,
			pct_vs_national_median_gcp_per_capita,
			pp_vs_national_median_real_cagr,
			rank_gcp_2024,
			rank_gcp_per_capita_2024,
			rank_real_gcp_cagr,
			rank_population_2024,
			neighbor_count,
			neighbor_median_gcp_per_capita_2024_ksh,
			delta_vs_neighbors_gcp_per_capita_ksh,
			neighbor_median_real_cagr_pct,
			delta_vs_neighbors_real_cagr_pp
		FROM serving.v_county_benchmarks
		WHERE county_iso = $1;
	`
	var bm model.CountyBenchmark
	if err := h.pool.QueryRow(ctx, bmQuery, iso).Scan(
		&bm.NationalGCPSharePct,
		&bm.NationalPopSharePct,
		&bm.NominalGCPYoY20232024Pct,
		&bm.NominalGCPCAGR20202024Pct,
		&bm.NationalMedianGCPKShMillion,
		&bm.NationalMedianGCPPerCapitaKSh,
		&bm.NationalMedianRealCAGR,
		&bm.PctVsNationalMedianGCPPerCapita,
		&bm.PPVsNationalMedianRealCAGR,
		&bm.RankGCP2024,
		&bm.RankGCPPerCapita2024,
		&bm.RankRealGCPCAGR,
		&bm.RankPopulation2024,
		&bm.NeighborCount,
		&bm.NeighborMedianGCPPerCapitaKSh,
		&bm.DeltaVsNeighborsGCPPerCapitaKSh,
		&bm.NeighborMedianRealCAGR,
		&bm.DeltaVsNeighborsRealCAGRPP,
	); err == nil {
		detail.Benchmarks = &bm
	} else if !errors.Is(err, pgx.ErrNoRows) {
		writeError(w, http.StatusInternalServerError, "failed to query county benchmarks: "+err.Error())
		return
	}

	writeJSON(w, http.StatusOK, detail)
}

var isoCodePattern = regexp.MustCompile(`^KE-[0-9]{2}$`)

// CompareCounties returns side-by-side metrics and national medians for 2 to 8 counties (?isos=KE-30,KE-13).
func (h *Handler) CompareCounties(w http.ResponseWriter, r *http.Request) {
	ctx, cancel := context.WithTimeout(r.Context(), 5*time.Second)
	defer cancel()

	rawISOs := strings.TrimSpace(r.URL.Query().Get("isos"))
	if rawISOs == "" {
		writeError(w, http.StatusBadRequest, "query parameter 'isos' is required (e.g. ?isos=KE-30,KE-13)")
		return
	}

	seen := make(map[string]bool)
	isos := make([]string, 0, 8)
	for _, part := range strings.Split(rawISOs, ",") {
		iso := strings.ToUpper(strings.TrimSpace(part))
		if iso == "" {
			continue
		}
		if !isoCodePattern.MatchString(iso) {
			writeError(w, http.StatusBadRequest, fmt.Sprintf("invalid county ISO code %q (expected KE-01..KE-47)", iso))
			return
		}
		if !seen[iso] {
			seen[iso] = true
			isos = append(isos, iso)
		}
	}

	if len(isos) < 2 || len(isos) > 8 {
		writeError(w, http.StatusBadRequest, fmt.Sprintf("provide between 2 and 8 unique county ISOs, got %d", len(isos)))
		return
	}

	query := `
		SELECT
			county_iso,
			county_name,
			population_2024,
			gcp_2024_ksh_million,
			real_gcp_2024_2016_ksh_million,
			gcp_per_capita_2024_ksh,
			real_gcp_per_capita_2024_ksh,
			real_gcp_cagr_2020_2024_pct,
			area_sq_km,
			population_density_per_sq_km,
			national_gcp_2024_share_pct,
			national_pop_2024_share_pct,
			nominal_gcp_yoy_2023_2024_pct,
			nominal_gcp_cagr_2020_2024_pct,
			national_median_gcp_2024_ksh_million,
			national_median_gcp_per_capita_2024_ksh,
			national_median_real_gcp_cagr_pct,
			pct_vs_national_median_gcp_per_capita,
			pp_vs_national_median_real_cagr,
			rank_gcp_2024,
			rank_gcp_per_capita_2024,
			rank_real_gcp_cagr,
			rank_population_2024,
			neighbor_count,
			neighbor_median_gcp_per_capita_2024_ksh,
			delta_vs_neighbors_gcp_per_capita_ksh,
			neighbor_median_real_cagr_pct,
			delta_vs_neighbors_real_cagr_pp
		FROM serving.v_county_benchmarks
		WHERE county_iso = ANY($1);
	`

	rows, err := h.pool.Query(ctx, query, isos)
	if err != nil {
		writeError(w, http.StatusInternalServerError, "failed to query county comparison: "+err.Error())
		return
	}
	defer rows.Close()

	byISO := make(map[string]model.CountyCompareItem, len(isos))
	for rows.Next() {
		var item model.CountyCompareItem
		var bm model.CountyBenchmark
		if err := rows.Scan(
			&item.CountyISO,
			&item.CountyName,
			&item.Population2024,
			&item.GCP2024KShMillion,
			&item.RealGCP2024KShMillion,
			&item.GCPPerCapita2024KSh,
			&item.RealGCPPerCapita2024KSh,
			&item.RealGCPCAGR20202024Pct,
			&item.AreaSqKm,
			&item.PopulationDensityPerSqKm,
			&bm.NationalGCPSharePct,
			&bm.NationalPopSharePct,
			&bm.NominalGCPYoY20232024Pct,
			&bm.NominalGCPCAGR20202024Pct,
			&bm.NationalMedianGCPKShMillion,
			&bm.NationalMedianGCPPerCapitaKSh,
			&bm.NationalMedianRealCAGR,
			&bm.PctVsNationalMedianGCPPerCapita,
			&bm.PPVsNationalMedianRealCAGR,
			&bm.RankGCP2024,
			&bm.RankGCPPerCapita2024,
			&bm.RankRealGCPCAGR,
			&bm.RankPopulation2024,
			&bm.NeighborCount,
			&bm.NeighborMedianGCPPerCapitaKSh,
			&bm.DeltaVsNeighborsGCPPerCapitaKSh,
			&bm.NeighborMedianRealCAGR,
			&bm.DeltaVsNeighborsRealCAGRPP,
		); err != nil {
			writeError(w, http.StatusInternalServerError, "failed to scan comparison row: "+err.Error())
			return
		}
		item.Benchmarks = bm
		byISO[item.CountyISO] = item
	}
	if err := rows.Err(); err != nil {
		writeError(w, http.StatusInternalServerError, "error reading comparison rows: "+err.Error())
		return
	}

	ordered := make([]model.CountyCompareItem, 0, len(isos))
	missing := make([]string, 0)
	for _, iso := range isos {
		item, ok := byISO[iso]
		if !ok {
			missing = append(missing, iso)
			continue
		}
		ordered = append(ordered, item)
	}
	if len(missing) > 0 {
		writeError(w, http.StatusNotFound, fmt.Sprintf("unknown county ISO(s): %s", strings.Join(missing, ", ")))
		return
	}

	resp := model.CountyCompareResponse{
		Counties: ordered,
		NationalMedians: model.NationalBenchmarkSummary{
			MedianGCP2024KShMillion:   ordered[0].Benchmarks.NationalMedianGCPKShMillion,
			MedianGCPPerCapita2024KSh: ordered[0].Benchmarks.NationalMedianGCPPerCapitaKSh,
			MedianRealGCPCAGR2024Pct:  ordered[0].Benchmarks.NationalMedianRealCAGR,
		},
	}
	writeJSON(w, http.StatusOK, resp)
}
