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

// GetCountryGeoJSON streams the complete RFC 7946 GeoJSON FeatureCollection for Kenya.
func (h *Handler) GetCountryGeoJSON(w http.ResponseWriter, r *http.Request) {
	ctx, cancel := context.WithTimeout(r.Context(), 5*time.Second)
	defer cancel()

	query := "SELECT feature_collection FROM serving.v_county_geojson_collection;"

	var rawGeoJSON []byte
	err := h.pool.QueryRow(ctx, query).Scan(&rawGeoJSON)
	if err != nil {
		writeError(w, http.StatusInternalServerError, "failed to query GeoJSON FeatureCollection: "+err.Error())
		return
	}

	writeGeoJSON(w, http.StatusOK, rawGeoJSON)
}

// GetCountyGeoJSON streams an RFC 7946 GeoJSON Feature for a single county.
func (h *Handler) GetCountyGeoJSON(w http.ResponseWriter, r *http.Request) {
	ctx, cancel := context.WithTimeout(r.Context(), 5*time.Second)
	defer cancel()

	iso := strings.ToUpper(strings.TrimSpace(r.PathValue("iso")))
	iso = strings.TrimSuffix(iso, ".GEOJSON")
	query := "SELECT feature FROM serving.v_county_geojson_feature WHERE county_iso = $1;"

	var rawGeoJSON []byte
	err := h.pool.QueryRow(ctx, query, iso).Scan(&rawGeoJSON)
	if err != nil {
		if errors.Is(err, pgx.ErrNoRows) {
			writeError(w, http.StatusNotFound, fmt.Sprintf("county with ISO '%s' not found", iso))
			return
		}
		writeError(w, http.StatusInternalServerError, "failed to query county GeoJSON feature: "+err.Error())
		return
	}

	writeGeoJSON(w, http.StatusOK, rawGeoJSON)
}

// GetCountyNeighbors retrieves all topological neighbor counties and shared border lengths.
func (h *Handler) GetCountyNeighbors(w http.ResponseWriter, r *http.Request) {
	ctx, cancel := context.WithTimeout(r.Context(), 5*time.Second)
	defer cancel()

	iso := strings.ToUpper(strings.TrimSpace(r.PathValue("iso")))

	// First verify county existence
	var exists bool
	err := h.pool.QueryRow(ctx, "SELECT EXISTS(SELECT 1 FROM serving.dim_county WHERE county_iso = $1);", iso).Scan(&exists)
	if err != nil {
		writeError(w, http.StatusInternalServerError, "failed to verify county existence: "+err.Error())
		return
	}
	if !exists {
		writeError(w, http.StatusNotFound, fmt.Sprintf("county with ISO '%s' not found", iso))
		return
	}

	query := `
		SELECT neighbor_iso, neighbor_name, shared_boundary_km
		FROM serving.v_county_neighbors
		WHERE county_iso = $1
		ORDER BY shared_boundary_km DESC;
	`
	rows, err := h.pool.Query(ctx, query, iso)
	if err != nil {
		writeError(w, http.StatusInternalServerError, "failed to query county neighbors: "+err.Error())
		return
	}
	defer rows.Close()

	neighbors := make([]model.CountyNeighborSummary, 0)
	for rows.Next() {
		var n model.CountyNeighborSummary
		if err := rows.Scan(&n.NeighborISO, &n.NeighborName, &n.SharedBoundaryKM); err != nil {
			writeError(w, http.StatusInternalServerError, "failed to scan neighbor row: "+err.Error())
			return
		}
		neighbors = append(neighbors, n)
	}

	writeJSON(w, http.StatusOK, neighbors)
}
