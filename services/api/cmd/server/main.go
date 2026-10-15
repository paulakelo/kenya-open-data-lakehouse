package main

import (
	"context"
	"errors"
	"log"
	"net/http"
	"os"
	"os/signal"
	"syscall"
	"time"

	"github.com/paulakelo/kenya-open-data-lakehouse/services/api/internal/config"
	"github.com/paulakelo/kenya-open-data-lakehouse/services/api/internal/db"
	"github.com/paulakelo/kenya-open-data-lakehouse/services/api/internal/handler"
)

func main() {
	log.Println("Starting Kenya Open Data Lakehouse Serving API...")

	cfg := config.Load()

	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()

	// Initialize database connection pool
	pool, err := db.NewPool(ctx, cfg)
	if err != nil {
		log.Fatalf("Database connection error: %v", err)
	}
	defer pool.Close()
	log.Println("Connected to PostgreSQL/PostGIS serving layer successfully.")

	// Register HTTP routes
	routes := handler.RegisterRoutes(pool, cfg)

	server := &http.Server{
		Addr:         ":" + cfg.Port,
		Handler:      routes,
		ReadTimeout:  cfg.ReadTimeout,
		WriteTimeout: cfg.WriteTimeout,
		IdleTimeout:  60 * time.Second,
	}

	// Start server in background
	go func() {
		log.Printf("Server listening on http://localhost:%s\n", cfg.Port)
		if err := server.ListenAndServe(); err != nil && !errors.Is(err, http.ErrServerClosed) {
			log.Fatalf("Server failed to start: %v", err)
		}
	}()

	// Listen for shutdown signals
	shutdownChan := make(chan os.Signal, 1)
	signal.Notify(shutdownChan, os.Interrupt, syscall.SIGTERM)
	sig := <-shutdownChan
	log.Printf("Received termination signal (%s). Initiating graceful shutdown...", sig)

	shutdownCtx, shutdownCancel := context.WithTimeout(context.Background(), 10*time.Second)
	defer shutdownCancel()

	if err := server.Shutdown(shutdownCtx); err != nil {
		log.Printf("Server forced to shutdown: %v", err)
	}

	log.Println("Kenya Open Data Lakehouse Serving API stopped cleanly.")
}
