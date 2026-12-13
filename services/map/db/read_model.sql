-- Local read model for the viewport endpoint.
-- Feature 21 owns the canonical PostGIS migration. This script creates the
-- table and GiST index the map service reads when that migration is not
-- applied yet. CREATE IF NOT EXISTS keeps it from fighting a later migration
-- that already created the same objects.
--
-- The map service only reads this table. It does not write reports.

CREATE SCHEMA IF NOT EXISTS locations;

CREATE TABLE IF NOT EXISTS locations.waste_locations (
    id uuid PRIMARY KEY,
    amount_bucket text NOT NULL,
    waste_type text NOT NULL,
    road_condition text NOT NULL,
    reported_at timestamptz NOT NULL,
    geom geometry(Point, 4326) NOT NULL
);

CREATE INDEX IF NOT EXISTS waste_locations_geom_gix
    ON locations.waste_locations
    USING GIST (geom);

INSERT INTO locations.waste_locations (
    id, amount_bucket, waste_type, road_condition, reported_at, geom
)
VALUES
    (
        '11111111-1111-1111-1111-111111111111',
        'low',
        'organic',
        'good',
        '2026-12-01T10:00:00Z',
        ST_SetSRID(ST_MakePoint(0.02, 0.02), 4326)
    ),
    (
        '22222222-2222-2222-2222-222222222222',
        'high',
        'plastic',
        'degraded',
        '2026-12-02T11:00:00Z',
        ST_SetSRID(ST_MakePoint(0.05, 0.05), 4326)
    ),
    (
        '33333333-3333-3333-3333-333333333333',
        'overflow',
        'mixed',
        'impassable',
        '2026-12-03T12:00:00Z',
        ST_SetSRID(ST_MakePoint(0.08, 0.08), 4326)
    ),
    (
        '44444444-4444-4444-4444-444444444444',
        'moderate',
        'metal',
        'unpaved',
        '2026-12-04T13:00:00Z',
        ST_SetSRID(ST_MakePoint(1.00, 1.00), 4326)
    )
ON CONFLICT (id) DO NOTHING;
