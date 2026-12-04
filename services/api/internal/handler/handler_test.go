package handler_test

import (
	"context"
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"testing"
	"time"

	"github.com/paulakelo/kenya-open-data-lakehouse/services/api/internal/config"
	"github.com/paulakelo/kenya-open-data-lakehouse/services/api/internal/db"
	"github.com/paulakelo/kenya-open-data-lakehouse/services/api/internal/handler"
	"github.com/paulakelo/kenya-open-data-lakehouse/services/api/internal/model"
)

func setupTestServer(t *testing.T) http.Handler {
	t.Helper()

	cfg := config.Load()
	ctx, cancel := context.WithTimeout(context.Background(), 3*time.Second)
	defer cancel()

	pool, err := db.NewPool(ctx, cfg)
	if err != nil {
		t.Skipf("Skipping integration test: database unavailable (%v)", err)
	}
	t.Cleanup(func() {
		pool.Close()
	})

	return handler.RegisterRoutes(pool, cfg)
}

func TestHealthCheck(t *testing.T) {
	app := setupTestServer(t)

	req := httptest.NewRequest(http.MethodGet, "/healthz", nil)
	rec := httptest.NewRecorder()

	app.ServeHTTP(rec, req)

	if rec.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d", rec.Code)
	}

	var res model.HealthResponse
	if err := json.Unmarshal(rec.Body.Bytes(), &res); err != nil {
		t.Fatalf("failed to decode json: %v", err)
	}

	if res.Status != "healthy" {
		t.Errorf("expected status 'healthy', got '%s'", res.Status)
	}
	if res.Database != "connected" {
		t.Errorf("expected database 'connected', got '%s'", res.Database)
	}
}

func TestListCounties(t *testing.T) {
	app := setupTestServer(t)

	// 1. Default ordering
	req := httptest.NewRequest(http.MethodGet, "/api/v1/counties", nil)
	rec := httptest.NewRecorder()
	app.ServeHTTP(rec, req)

	if rec.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d (body: %s)", rec.Code, rec.Body.String())
	}

	var counties []model.CountySummary
	if err := json.Unmarshal(rec.Body.Bytes(), &counties); err != nil {
		t.Fatalf("failed to decode counties json: %v", err)
	}

	if len(counties) != 47 {
		t.Fatalf("expected 47 counties, got %d", len(counties))
	}

	// 2. Sorting by density DESC (Nairobi must be #1)
	reqDensity := httptest.NewRequest(http.MethodGet, "/api/v1/counties?sort=density&order=desc", nil)
	recDensity := httptest.NewRecorder()
	app.ServeHTTP(recDensity, reqDensity)

	var densestCounties []model.CountySummary
	if err := json.Unmarshal(recDensity.Body.Bytes(), &densestCounties); err != nil {
		t.Fatalf("failed to decode densest counties json: %v", err)
	}

	if len(densestCounties) != 47 {
		t.Fatalf("expected 47 counties, got %d", len(densestCounties))
	}
	if densestCounties[0].CountyName != "Nairobi" {
		t.Errorf("expected top densest county to be 'Nairobi', got '%s'", densestCounties[0].CountyName)
	}

	// 3. Sorting by area DESC (Marsabit must be #1)
	reqArea := httptest.NewRequest(http.MethodGet, "/api/v1/counties?sort=area&order=desc", nil)
	recArea := httptest.NewRecorder()
	app.ServeHTTP(recArea, reqArea)

	var largestCounties []model.CountySummary
	if err := json.Unmarshal(recArea.Body.Bytes(), &largestCounties); err != nil {
		t.Fatalf("failed to decode largest counties json: %v", err)
	}
	if largestCounties[0].CountyName != "Marsabit" {
		t.Errorf("expected largest county to be 'Marsabit', got '%s'", largestCounties[0].CountyName)
	}

	// 4. Sorting by gcp_per_capita DESC (Nairobi must be #1)
	reqPerCap := httptest.NewRequest(http.MethodGet, "/api/v1/counties?sort=gcp_per_capita&order=desc", nil)
	recPerCap := httptest.NewRecorder()
	app.ServeHTTP(recPerCap, reqPerCap)

	var perCapCounties []model.CountySummary
	if err := json.Unmarshal(recPerCap.Body.Bytes(), &perCapCounties); err != nil {
		t.Fatalf("failed to decode gcp_per_capita counties json: %v", err)
	}
	if perCapCounties[0].CountyName != "Nairobi" {
		t.Errorf("expected top GCP per capita county to be 'Nairobi', got '%s'", perCapCounties[0].CountyName)
	}
}

func TestGetCounty_Valid(t *testing.T) {
	app := setupTestServer(t)

	// Test Nairobi (KE-30)
	req := httptest.NewRequest(http.MethodGet, "/api/v1/counties/KE-30", nil)
	rec := httptest.NewRecorder()
	app.ServeHTTP(rec, req)

	if rec.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d", rec.Code)
	}

	var detail model.CountyDetail
	if err := json.Unmarshal(rec.Body.Bytes(), &detail); err != nil {
		t.Fatalf("failed to decode detail json: %v", err)
	}

	if detail.CountyName != "Nairobi" {
		t.Errorf("expected county name 'Nairobi', got '%s'", detail.CountyName)
	}
	if detail.Population2019 == nil || *detail.Population2019 != 4397073 {
		t.Errorf("expected population 4397073, got %v", detail.Population2019)
	}
	if detail.Population2024 == nil || *detail.Population2024 != 4828205 {
		t.Errorf("expected 2024 projected population 4828205, got %v", detail.Population2024)
	}
	if detail.GCPPerCapita2024KSh == nil || *detail.GCPPerCapita2024KSh != 850332 {
		t.Errorf("expected 2024 GCP per capita 850332, got %v", detail.GCPPerCapita2024KSh)
	}
	if len(detail.GCPHistory) != 5 {
		t.Errorf("expected 5 GCP history records, got %d", len(detail.GCPHistory))
	}
	if detail.GCPHistory[0].RealAmount2016KShMil == nil || *detail.GCPHistory[0].RealAmount2016KShMil <= 0 {
		t.Errorf("expected positive real 2016 GCP in history[0], got %v", detail.GCPHistory[0].RealAmount2016KShMil)
	}
	if len(detail.Neighbors) == 0 {
		t.Errorf("expected neighbors for Nairobi, got 0")
	}

	neighborNames := make(map[string]bool)
	for _, n := range detail.Neighbors {
		neighborNames[n.NeighborName] = true
	}
	if !neighborNames["Kiambu"] || !neighborNames["Machakos"] {
		t.Errorf("expected Nairobi neighbors to include Kiambu and Machakos, got %v", neighborNames)
	}
}

func TestGetCounty_NotFound(t *testing.T) {
	app := setupTestServer(t)

	req := httptest.NewRequest(http.MethodGet, "/api/v1/counties/KE-99", nil)
	rec := httptest.NewRecorder()
	app.ServeHTTP(rec, req)

	if rec.Code != http.StatusNotFound {
		t.Fatalf("expected status 404 for invalid county, got %d", rec.Code)
	}

	var errRes model.ErrorResponse
	if err := json.Unmarshal(rec.Body.Bytes(), &errRes); err != nil {
		t.Fatalf("failed to decode error json: %v", err)
	}
	if errRes.Error == "" {
		t.Errorf("expected non-empty error message")
	}
}

func TestGetCountryGeoJSON(t *testing.T) {
	app := setupTestServer(t)

	req := httptest.NewRequest(http.MethodGet, "/api/v1/spatial/counties.geojson", nil)
	rec := httptest.NewRecorder()
	app.ServeHTTP(rec, req)

	if rec.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d", rec.Code)
	}

	ct := rec.Header().Get("Content-Type")
	if ct != "application/geo+json; charset=utf-8" {
		t.Errorf("expected Content-Type application/geo+json, got '%s'", ct)
	}

	var fc map[string]any
	if err := json.Unmarshal(rec.Body.Bytes(), &fc); err != nil {
		t.Fatalf("failed to decode GeoJSON FeatureCollection: %v", err)
	}

	if fc["type"] != "FeatureCollection" {
		t.Errorf("expected type FeatureCollection, got %v", fc["type"])
	}

	features, ok := fc["features"].([]any)
	if !ok || len(features) != 47 {
		t.Fatalf("expected 47 features in GeoJSON, got %d", len(features))
	}
}

func TestGetCountyGeoJSON(t *testing.T) {
	app := setupTestServer(t)

	// 1. Valid county: Mombasa (KE-28)
	req := httptest.NewRequest(http.MethodGet, "/api/v1/spatial/counties/KE-28.geojson", nil)
	rec := httptest.NewRecorder()
	app.ServeHTTP(rec, req)

	if rec.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d", rec.Code)
	}

	var feat map[string]any
	if err := json.Unmarshal(rec.Body.Bytes(), &feat); err != nil {
		t.Fatalf("failed to decode GeoJSON feature: %v", err)
	}

	if feat["type"] != "Feature" {
		t.Errorf("expected type Feature, got %v", feat["type"])
	}
	if feat["id"] != "KE-28" {
		t.Errorf("expected id KE-28, got %v", feat["id"])
	}

	// 2. Nonexistent county: 404
	reqNotFound := httptest.NewRequest(http.MethodGet, "/api/v1/spatial/counties/KE-99.geojson", nil)
	recNotFound := httptest.NewRecorder()
	app.ServeHTTP(recNotFound, reqNotFound)

	if recNotFound.Code != http.StatusNotFound {
		t.Fatalf("expected status 404 for invalid county GeoJSON, got %d", recNotFound.Code)
	}
}

func TestGetCountyNeighbors(t *testing.T) {
	app := setupTestServer(t)

	// Valid county: Mombasa (KE-28)
	req := httptest.NewRequest(http.MethodGet, "/api/v1/spatial/neighbors/KE-28", nil)
	rec := httptest.NewRecorder()
	app.ServeHTTP(rec, req)

	if rec.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d", rec.Code)
	}

	var neighbors []model.CountyNeighborSummary
	if err := json.Unmarshal(rec.Body.Bytes(), &neighbors); err != nil {
		t.Fatalf("failed to decode neighbors json: %v", err)
	}

	if len(neighbors) != 2 {
		t.Fatalf("expected Mombasa to have 2 neighbors (Kilifi, Kwale), got %d", len(neighbors))
	}

	// Invalid county: 404
	reqNotFound := httptest.NewRequest(http.MethodGet, "/api/v1/spatial/neighbors/KE-99", nil)
	recNotFound := httptest.NewRecorder()
	app.ServeHTTP(recNotFound, reqNotFound)

	if recNotFound.Code != http.StatusNotFound {
		t.Fatalf("expected status 404, got %d", recNotFound.Code)
	}
}

func TestListNationalIndicators(t *testing.T) {
	app := setupTestServer(t)

	// 1. All indicators
	req := httptest.NewRequest(http.MethodGet, "/api/v1/national/indicators", nil)
	rec := httptest.NewRecorder()
	app.ServeHTTP(rec, req)

	if rec.Code != http.StatusOK {
		t.Fatalf("expected status 200, got %d", rec.Code)
	}

	var indicators []model.NationalIndicator
	if err := json.Unmarshal(rec.Body.Bytes(), &indicators); err != nil {
		t.Fatalf("failed to decode indicators json: %v", err)
	}

	if len(indicators) == 0 {
		t.Errorf("expected national indicators, got 0")
	}

	// 2. Filtered by indicator_id
	reqFiltered := httptest.NewRequest(http.MethodGet, "/api/v1/national/indicators?indicator_id=SP.POP.TOTL", nil)
	recFiltered := httptest.NewRecorder()
	app.ServeHTTP(recFiltered, reqFiltered)

	var filtered []model.NationalIndicator
	if err := json.Unmarshal(recFiltered.Body.Bytes(), &filtered); err != nil {
		t.Fatalf("failed to decode filtered indicators json: %v", err)
	}

	for _, ind := range filtered {
		if ind.IndicatorID != "SP.POP.TOTL" {
			t.Errorf("expected indicator_id SP.POP.TOTL, got %s", ind.IndicatorID)
		}
	}
}

func TestCORSMiddleware(t *testing.T) {
	app := setupTestServer(t)

	req := httptest.NewRequest(http.MethodOptions, "/api/v1/counties", nil)
	rec := httptest.NewRecorder()
	app.ServeHTTP(rec, req)

	if rec.Code != http.StatusNoContent {
		t.Fatalf("expected 204 No Content for OPTIONS, got %d", rec.Code)
	}

	origin := rec.Header().Get("Access-Control-Allow-Origin")
	if origin != "*" {
		t.Errorf("expected Access-Control-Allow-Origin '*', got '%s'", origin)
	}
}
