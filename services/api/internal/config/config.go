package config

import (
	"os"
	"strconv"
	"time"
)

// Config holds environment-driven configuration for the Go serving API.
type Config struct {
	Port           string
	DatabaseURL    string
	MaxConns       int32
	MinConns       int32
	ReadTimeout    time.Duration
	WriteTimeout   time.Duration
	AllowedOrigins string
}

// Load reads configuration from environment variables with sensible defaults.
func Load() *Config {
	port := getEnv("PORT", "8000")

	// Favor READER_DATABASE_URL with fallback to DATABASE_URL or local default
	dbURL := os.Getenv("READER_DATABASE_URL")
	if dbURL == "" {
		dbURL = os.Getenv("DATABASE_URL")
	}
	if dbURL == "" {
		dbURL = "postgresql://lakehouse_reader:reader_secure_password@127.0.0.1:5433/kenya_lakehouse"
	}

	maxConns := int32(10)
	if mc := os.Getenv("DB_MAX_CONNS"); mc != "" {
		if val, err := strconv.ParseInt(mc, 10, 32); err == nil && val > 0 {
			maxConns = int32(val)
		}
	}

	minConns := int32(2)
	if mc := os.Getenv("DB_MIN_CONNS"); mc != "" {
		if val, err := strconv.ParseInt(mc, 10, 32); err == nil && val >= 0 {
			minConns = int32(val)
		}
	}

	return &Config{
		Port:           port,
		DatabaseURL:    dbURL,
		MaxConns:       maxConns,
		MinConns:       minConns,
		ReadTimeout:    10 * time.Second,
		WriteTimeout:   15 * time.Second,
		AllowedOrigins: getEnv("CORS_ALLOWED_ORIGINS", "*"),
	}
}

func getEnv(key, defaultVal string) string {
	if val := os.Getenv(key); val != "" {
		return val
	}
	return defaultVal
}
