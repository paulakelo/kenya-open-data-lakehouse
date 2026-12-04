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
