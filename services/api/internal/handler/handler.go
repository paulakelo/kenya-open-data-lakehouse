package handler

import (
	"context"
	"encoding/json"
	"net/http"
	"os"
	"time"

	"github.com/jackc/pgx/v5/pgxpool"
	"github.com/paulakelo/kenya-open-data-lakehouse/services/api/internal/config"
	"github.com/paulakelo/kenya-open-data-lakehouse/services/api/internal/model"
)

// Handler holds dependencies for HTTP route handling.
type Handler struct {
	pool *pgxpool.Pool
	cfg  *config.Config
}

// New creates a new Handler instance.
func New(pool *pgxpool.Pool, cfg *config.Config) *Handler {
	return &Handler{pool: pool, cfg: cfg}
}

// RegisterRoutes sets up standard Go 1.22+ routing and middleware.
func RegisterRoutes(pool *pgxpool.Pool, cfg *config.Config) http.Handler {
	h := New(pool, cfg)
	mux := http.NewServeMux()

	// 1. Health & Readiness probe
	mux.HandleFunc("GET /healthz", h.HealthCheck)

	// 2. County profile & analytical endpoints
	mux.HandleFunc("GET /api/v1/counties", h.ListCounties)
	mux.HandleFunc("GET /api/v1/counties/compare", h.CompareCounties)
	mux.HandleFunc("GET /api/v1/counties/{iso}", h.GetCounty)

	// 3. PostGIS Spatial endpoints
	mux.HandleFunc("GET /api/v1/spatial/counties.geojson", h.GetCountryGeoJSON)
	mux.HandleFunc("GET /api/v1/spatial/counties", h.GetCountryGeoJSON)
	mux.HandleFunc("GET /api/v1/spatial/counties/{iso}", h.GetCountyGeoJSON)
	mux.HandleFunc("GET /api/v1/spatial/neighbors/{iso}", h.GetCountyNeighbors)

	// 4. National indicators endpoint
	mux.HandleFunc("GET /api/v1/national/indicators", h.ListNationalIndicators)

	// 5. Static Web Frontend (if web directory present)
	var webDir string
	for _, candidate := range []string{"web", "../../web", "../web"} {
		if info, err := os.Stat(candidate); err == nil && info.IsDir() {
			webDir = candidate
			break
		}
	}
	if webDir != "" {
		mux.Handle("GET /", http.FileServer(http.Dir(webDir)))
	}

	// Chain middlewares: Recover -> CORS -> Logging -> Mux
	var handler http.Handler = mux
	handler = CORSMiddleware(cfg.AllowedOrigins)(handler)
	handler = LoggingMiddleware(handler)
	handler = RecoverMiddleware(handler)

	return handler
}

// HealthCheck verifies server readiness and active database connection pool.
func (h *Handler) HealthCheck(w http.ResponseWriter, r *http.Request) {
	ctx, cancel := context.WithTimeout(r.Context(), 3*time.Second)
	defer cancel()

	dbStatus := "connected"
	if err := h.pool.Ping(ctx); err != nil {
		dbStatus = "error: " + err.Error()
		writeJSON(w, http.StatusServiceUnavailable, model.HealthResponse{
			Status:    "unhealthy",
			Database:  dbStatus,
			Timestamp: time.Now().UTC().Format(time.RFC3339),
		})
		return
	}

	writeJSON(w, http.StatusOK, model.HealthResponse{
		Status:    "healthy",
		Database:  dbStatus,
		Timestamp: time.Now().UTC().Format(time.RFC3339),
	})
}

func writeJSON(w http.ResponseWriter, status int, data any) {
	w.Header().Set("Content-Type", "application/json; charset=utf-8")
	w.WriteHeader(status)
	_ = json.NewEncoder(w).Encode(data)
}

func writeGeoJSON(w http.ResponseWriter, status int, rawJSON []byte) {
	w.Header().Set("Content-Type", "application/geo+json; charset=utf-8")
	w.WriteHeader(status)
	_, _ = w.Write(rawJSON)
}

func writeError(w http.ResponseWriter, status int, message string) {
	writeJSON(w, status, model.ErrorResponse{Error: message})
}
