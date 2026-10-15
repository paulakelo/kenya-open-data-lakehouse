package config_test

import (
	"os"
	"testing"
	"time"

	"github.com/paulakelo/kenya-open-data-lakehouse/services/api/internal/config"
)

func TestConfigLoad_Defaults(t *testing.T) {
	os.Unsetenv("PORT")
	os.Unsetenv("READER_DATABASE_URL")
	os.Unsetenv("DATABASE_URL")
	os.Unsetenv("DB_MAX_CONNS")
	os.Unsetenv("DB_MIN_CONNS")
	os.Unsetenv("CORS_ALLOWED_ORIGINS")

	cfg := config.Load()

	if cfg.Port != "8000" {
		t.Errorf("expected default port 8000, got %s", cfg.Port)
	}
	if cfg.MaxConns != 10 {
		t.Errorf("expected default max conns 10, got %d", cfg.MaxConns)
	}
	if cfg.MinConns != 2 {
		t.Errorf("expected default min conns 2, got %d", cfg.MinConns)
	}
	if cfg.ReadTimeout != 10*time.Second {
		t.Errorf("expected default read timeout 10s, got %v", cfg.ReadTimeout)
	}
	if cfg.AllowedOrigins != "*" {
		t.Errorf("expected default allowed origins '*', got %s", cfg.AllowedOrigins)
	}
}

func TestConfigLoad_CustomEnv(t *testing.T) {
	t.Setenv("PORT", "9090")
	t.Setenv("READER_DATABASE_URL", "postgresql://custom:custom@localhost:5432/db")
	t.Setenv("DB_MAX_CONNS", "25")
	t.Setenv("DB_MIN_CONNS", "5")
	t.Setenv("CORS_ALLOWED_ORIGINS", "http://localhost:3000")

	cfg := config.Load()

	if cfg.Port != "9090" {
		t.Errorf("expected port 9090, got %s", cfg.Port)
	}
	if cfg.DatabaseURL != "postgresql://custom:custom@localhost:5432/db" {
		t.Errorf("expected custom database url, got %s", cfg.DatabaseURL)
	}
	if cfg.MaxConns != 25 {
		t.Errorf("expected max conns 25, got %d", cfg.MaxConns)
	}
	if cfg.MinConns != 5 {
		t.Errorf("expected min conns 5, got %d", cfg.MinConns)
	}
	if cfg.AllowedOrigins != "http://localhost:3000" {
		t.Errorf("expected allowed origins 'http://localhost:3000', got %s", cfg.AllowedOrigins)
	}
}
