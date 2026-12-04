package model

// CountySummary represents county profile attributes for listing views.
type CountySummary struct {
	CountyISO                  string   `json:"county_iso"`
	CountyName                 string   `json:"county_name"`
	Population2019             *int64   `json:"population_2019,omitempty"`
	Population2024             *int64   `json:"population_2024,omitempty"`
	GCP2024KShMillion          *int64   `json:"gcp_2024_ksh_million,omitempty"`
	RealGCP2024KShMillion      *int64   `json:"real_gcp_2024_2016_ksh_million,omitempty"`
	RealGCPCAGR20202024Pct     *float64 `json:"real_gcp_cagr_2020_2024_pct,omitempty"`
	GCPPerCapita2024KSh        *int64   `json:"gcp_per_capita_2024_ksh,omitempty"`
	RealGCPPerCapita2024KSh    *int64   `json:"real_gcp_per_capita_2024_ksh,omitempty"`
	AreaSqKm                   *float64 `json:"area_sq_km,omitempty"`
	PopulationDensityPerSqKm   *float64 `json:"population_density_per_sq_km,omitempty"`
	CentroidLongitude          *float64 `json:"centroid_longitude,omitempty"`
	CentroidLatitude           *float64 `json:"centroid_latitude,omitempty"`
}

// GCPYearRecord represents gross county product for a specific year.
type GCPYearRecord struct {
	Year                    int    `json:"year"`
	AmountKShMillion        int64  `json:"amount_ksh_million"`
	RealAmount2016KShMil    *int64 `json:"real_gcp_2016_ksh_million,omitempty"`
	ProjectedPopulation     *int64 `json:"projected_population,omitempty"`
	GCPPerCapitaKSh         *int64 `json:"gcp_per_capita_ksh,omitempty"`
	RealGCPPerCapita2016KSh *int64 `json:"real_gcp_per_capita_2016_ksh,omitempty"`
}

// CountyNeighborSummary represents an adjacent county and shared boundary length.
type CountyNeighborSummary struct {
	NeighborISO      string  `json:"neighbor_iso"`
	NeighborName     string  `json:"neighbor_name"`
	SharedBoundaryKM float64 `json:"shared_boundary_km"`
}

// CountyBenchmark holds national share, median deltas, ranks, and PostGIS neighbor deltas.
type CountyBenchmark struct {
	NationalGCPSharePct             float64  `json:"national_gcp_2024_share_pct"`
	NationalPopSharePct             float64  `json:"national_pop_2024_share_pct"`
	NominalGCPYoY20232024Pct        float64  `json:"nominal_gcp_yoy_2023_2024_pct"`
	NominalGCPCAGR20202024Pct       float64  `json:"nominal_gcp_cagr_2020_2024_pct"`
	NationalMedianGCPKShMillion     int64    `json:"national_median_gcp_2024_ksh_million"`
	NationalMedianGCPPerCapitaKSh   int64    `json:"national_median_gcp_per_capita_2024_ksh"`
	NationalMedianRealCAGR          float64  `json:"national_median_real_gcp_cagr_pct"`
	PctVsNationalMedianGCPPerCapita float64  `json:"pct_vs_national_median_gcp_per_capita"`
	PPVsNationalMedianRealCAGR      float64  `json:"pp_vs_national_median_real_cagr"`
	RankGCP2024                     int      `json:"rank_gcp_2024"`
	RankGCPPerCapita2024            int      `json:"rank_gcp_per_capita_2024"`
	RankRealGCPCAGR                 int      `json:"rank_real_gcp_cagr"`
	RankPopulation2024              int      `json:"rank_population_2024"`
	NeighborCount                   int      `json:"neighbor_count"`
	NeighborMedianGCPPerCapitaKSh   *int64   `json:"neighbor_median_gcp_per_capita_2024_ksh,omitempty"`
	DeltaVsNeighborsGCPPerCapitaKSh *int64   `json:"delta_vs_neighbors_gcp_per_capita_ksh,omitempty"`
	NeighborMedianRealCAGR          *float64 `json:"neighbor_median_real_cagr_pct,omitempty"`
	DeltaVsNeighborsRealCAGRPP      *float64 `json:"delta_vs_neighbors_real_cagr_pp,omitempty"`
}

// CountyCompareItem represents one county row in a side-by-side peer comparison.
type CountyCompareItem struct {
	CountyISO                string          `json:"county_iso"`
	CountyName               string          `json:"county_name"`
	Population2024           int64           `json:"population_2024"`
	GCP2024KShMillion        int64           `json:"gcp_2024_ksh_million"`
	RealGCP2024KShMillion    int64           `json:"real_gcp_2024_2016_ksh_million"`
	GCPPerCapita2024KSh      int64           `json:"gcp_per_capita_2024_ksh"`
	RealGCPPerCapita2024KSh  int64           `json:"real_gcp_per_capita_2024_ksh"`
	RealGCPCAGR20202024Pct   float64         `json:"real_gcp_cagr_2020_2024_pct"`
	AreaSqKm                 float64         `json:"area_sq_km"`
	PopulationDensityPerSqKm float64         `json:"population_density_per_sq_km"`
	Benchmarks               CountyBenchmark `json:"benchmarks"`
}

// NationalBenchmarkSummary holds the 47-county national medians for comparison context.
type NationalBenchmarkSummary struct {
	MedianGCP2024KShMillion   int64   `json:"median_gcp_2024_ksh_million"`
	MedianGCPPerCapita2024KSh int64   `json:"median_gcp_per_capita_2024_ksh"`
	MedianRealGCPCAGR2024Pct  float64 `json:"median_real_gcp_cagr_pct"`
}

// CountyCompareResponse is returned by GET /api/v1/counties/compare.
type CountyCompareResponse struct {
	Counties         []CountyCompareItem      `json:"counties"`
	NationalMedians  NationalBenchmarkSummary `json:"national_medians"`
}

// CountyDetail represents full attributes, demographics, GCP history, and neighbors.
type CountyDetail struct {
	CountyISO                string                  `json:"county_iso"`
	CountyName               string                  `json:"county_name"`
	ShapeID                  string                  `json:"shape_id"`
	CensusCountyName         string                  `json:"census_county_name"`
	GCPCountyName            string                  `json:"gcp_county_name"`
	Population2019           *int64                  `json:"population_2019,omitempty"`
	Population2024           *int64                  `json:"population_2024,omitempty"`
	CensusYear               *int                    `json:"census_year,omitempty"`
	MalePopulation           *int64                  `json:"male_population,omitempty"`
	FemalePopulation         *int64                  `json:"female_population,omitempty"`
	IntersexPopulation       *int64                  `json:"intersex_population,omitempty"`
	GCP2024KShMillion        *int64                  `json:"gcp_2024_ksh_million,omitempty"`
	RealGCP2024KShMillion    *int64                  `json:"real_gcp_2024_2016_ksh_million,omitempty"`
	RealGCPCAGR20202024Pct   *float64                `json:"real_gcp_cagr_2020_2024_pct,omitempty"`
	GCPPerCapita2024KSh      *int64                  `json:"gcp_per_capita_2024_ksh,omitempty"`
	RealGCPPerCapita2024KSh  *int64                  `json:"real_gcp_per_capita_2024_ksh,omitempty"`
	AreaSqKm                 *float64                `json:"area_sq_km,omitempty"`
	PopulationDensityPerSqKm *float64                `json:"population_density_per_sq_km,omitempty"`
	CentroidLongitude        *float64                `json:"centroid_longitude,omitempty"`
	CentroidLatitude         *float64                `json:"centroid_latitude,omitempty"`
	BBox                     []float64               `json:"bbox,omitempty"`
	Benchmarks               *CountyBenchmark        `json:"benchmarks,omitempty"`
	GCPHistory               []GCPYearRecord         `json:"gcp_history"`
	Neighbors                []CountyNeighborSummary `json:"neighbors"`
}

// NationalIndicator represents World Bank macro-economic / demographic time-series data.
type NationalIndicator struct {
	IndicatorID    string  `json:"indicator_id"`
	Year           int     `json:"year"`
	IndicatorName  string  `json:"indicator_name"`
	IndicatorValue float64 `json:"indicator_value"`
}

// HealthResponse represents system and database status.
type HealthResponse struct {
	Status    string `json:"status"`
	Database  string `json:"database"`
	Timestamp string `json:"timestamp"`
}

// ErrorResponse represents standardized API error responses.
type ErrorResponse struct {
	Error string `json:"error"`
}
