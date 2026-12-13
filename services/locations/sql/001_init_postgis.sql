-- DWMS Feature 21: PostGIS schema & GiST spatial indexes for services/locations
-- Objective 1: Collect waste-location information

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE SCHEMA IF NOT EXISTS locations;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_type t JOIN pg_namespace n ON n.oid = t.typnamespace WHERE t.typname = 'amount_bucket' AND n.nspname = 'locations') THEN
        CREATE TYPE locations.amount_bucket AS ENUM ('empty', 'low', 'moderate', 'high', 'overflow', 'unknown');
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_type t JOIN pg_namespace n ON n.oid = t.typnamespace WHERE t.typname = 'road_condition' AND n.nspname = 'locations') THEN
        CREATE TYPE locations.road_condition AS ENUM ('good', 'degraded', 'unpaved', 'impassable');
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_type t JOIN pg_namespace n ON n.oid = t.typnamespace WHERE t.typname = 'waste_type' AND n.nspname = 'locations') THEN
        CREATE TYPE locations.waste_type AS ENUM ('organic', 'plastic', 'metal', 'glass', 'mixed', 'hazardous', 'construction', 'electronic', 'other');
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_type t JOIN pg_namespace n ON n.oid = t.typnamespace WHERE t.typname = 'location_source' AND n.nspname = 'locations') THEN
        CREATE TYPE locations.location_source AS ENUM ('citizen', 'field_agent', 'iot_bin');
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_type t JOIN pg_namespace n ON n.oid = t.typnamespace WHERE t.typname = 'report_status' AND n.nspname = 'locations') THEN
        CREATE TYPE locations.report_status AS ENUM ('active', 'stale', 'resolved', 'rejected');
    END IF;
END
$$;

CREATE TABLE IF NOT EXISTS locations.waste_locations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id VARCHAR(64) NOT NULL DEFAULT 'default',
    reporter_id UUID NULL,
    source locations.location_source NOT NULL,
    bin_id VARCHAR(64) NULL,
    geom geometry(Point, 4326) NOT NULL,
    amount_bucket locations.amount_bucket NOT NULL,
    fill_percentage SMALLINT NULL CHECK (fill_percentage IS NULL OR (fill_percentage >= 0 AND fill_percentage <= 100)),
    waste_type locations.waste_type NOT NULL DEFAULT 'mixed',
    road_condition locations.road_condition NOT NULL DEFAULT 'good',
    status locations.report_status NOT NULL DEFAULT 'active',
    notes TEXT NULL,
    photo_url TEXT NULL,
    idempotency_key VARCHAR(128) NULL,
    observed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_waste_locations_geom
    ON locations.waste_locations USING GIST (geom);

CREATE INDEX IF NOT EXISTS idx_waste_locations_tenant_status
    ON locations.waste_locations (tenant_id, status);

CREATE INDEX IF NOT EXISTS idx_waste_locations_observed_at
    ON locations.waste_locations (observed_at);

CREATE UNIQUE INDEX IF NOT EXISTS idx_waste_locations_idempotency
    ON locations.waste_locations (tenant_id, idempotency_key)
    WHERE idempotency_key IS NOT NULL;

CREATE TABLE IF NOT EXISTS locations.road_segments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id VARCHAR(64) NOT NULL DEFAULT 'default',
    name VARCHAR(160) NULL,
    geom geometry(LineString, 4326) NOT NULL,
    road_condition locations.road_condition NOT NULL DEFAULT 'good',
    observed_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_road_segments_geom
    ON locations.road_segments USING GIST (geom);

CREATE INDEX IF NOT EXISTS idx_road_segments_tenant_condition
    ON locations.road_segments (tenant_id, road_condition);
