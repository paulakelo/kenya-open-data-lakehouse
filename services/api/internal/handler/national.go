package handler

import (
	"context"
	"net/http"
	"strings"
	"time"

	"github.com/paulakelo/kenya-open-data-lakehouse/services/api/internal/model"
)

// ListNationalIndicators retrieves national demographic / macro indicators from World Bank.
func (h *Handler) ListNationalIndicators(w http.ResponseWriter, r *http.Request) {
	ctx, cancel := context.WithTimeout(r.Context(), 5*time.Second)
	defer cancel()

	indicatorFilter := strings.TrimSpace(r.URL.Query().Get("indicator_id"))

	var query string
	var args []any

	if indicatorFilter != "" {
		query = `
			SELECT indicator_id, year, indicator_name, indicator_value
			FROM serving.fact_national_indicator
			WHERE indicator_id = $1
			ORDER BY year DESC;
		`
		args = append(args, indicatorFilter)
	} else {
		query = `
			SELECT indicator_id, year, indicator_name, indicator_value
			FROM serving.fact_national_indicator
			ORDER BY indicator_id, year DESC;
		`
	}

	rows, err := h.pool.Query(ctx, query, args...)
	if err != nil {
		writeError(w, http.StatusInternalServerError, "failed to query national indicators: "+err.Error())
		return
	}
	defer rows.Close()

	indicators := make([]model.NationalIndicator, 0)
	for rows.Next() {
		var ind model.NationalIndicator
		if err := rows.Scan(&ind.IndicatorID, &ind.Year, &ind.IndicatorName, &ind.IndicatorValue); err != nil {
			writeError(w, http.StatusInternalServerError, "failed to scan national indicator row: "+err.Error())
			return
		}
		indicators = append(indicators, ind)
	}

	writeJSON(w, http.StatusOK, indicators)
}
