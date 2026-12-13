-- DWMS Feature 21: Idempotent sample seed data for locations.waste_locations & locations.road_segments

INSERT INTO locations.waste_locations (
    id, tenant_id, source, bin_id, geom, amount_bucket, fill_percentage,
    waste_type, road_condition, status, notes, observed_at
)
VALUES
    (
        '11111111-1111-4111-8111-111111111101',
        'default', 'iot_bin', 'BIN-YDE-001',
        ST_SetSRID(ST_MakePoint(11.5167, 3.8667), 4326),
        'empty', 5, 'mixed', 'good', 'active',
        'Central collection bin recently cleared.',
        '2026-12-01T10:00:00Z'
    ),
    (
        '11111111-1111-4111-8111-111111111102',
        'default', 'citizen', NULL,
        ST_SetSRID(ST_MakePoint(11.5210, 3.8712), 4326),
        'low', 25, 'plastic', 'good', 'active',
        'Plastic bottles accumulating near market entrance.',
        '2026-12-01T06:00:00Z'
    ),
    (
        '11111111-1111-4111-8111-111111111103',
        'default', 'field_agent', NULL,
        ST_SetSRID(ST_MakePoint(11.5085, 3.8594), 4326),
        'moderate', 55, 'organic', 'degraded', 'active',
        'Organic market waste; potholes on approach road.',
        '2026-11-30T12:00:00Z'
    ),
    (
        '11111111-1111-4111-8111-111111111104',
        'default', 'iot_bin', 'BIN-YDE-004',
        ST_SetSRID(ST_MakePoint(11.5295, 3.8801), 4326),
        'high', 82, 'mixed', 'unpaved', 'active',
        'High fill level reported by ultrasonic sensor.',
        '2026-12-01T08:00:00Z'
    ),
    (
        '11111111-1111-4111-8111-111111111105',
        'default', 'field_agent', NULL,
        ST_SetSRID(ST_MakePoint(11.4990, 3.8520), 4326),
        'overflow', 98, 'mixed', 'impassable', 'active',
        'Overflowing skip; access road flooded after rain.',
        '2026-12-01T11:00:00Z'
    ),
    (
        '11111111-1111-4111-8111-111111111106',
        'default', 'citizen', NULL,
        ST_SetSRID(ST_MakePoint(11.5142, 3.8475), 4326),
        'unknown', NULL, 'construction', 'degraded', 'stale',
        'Older than 7-day staleness TTL; kept for stale rendering tests.',
        '2026-11-21T12:00:00Z'
    )
ON CONFLICT (id) DO NOTHING;

INSERT INTO locations.road_segments (
    id, tenant_id, name, geom, road_condition, observed_at
)
VALUES
    (
        '22222222-2222-4222-8222-222222222201',
        'default', 'Avenue Kennedy',
        ST_GeomFromText('LINESTRING(11.5140 3.8640, 11.5190 3.8685)', 4326),
        'good', '2026-11-30T12:00:00Z'
    ),
    (
        '22222222-2222-4222-8222-222222222202',
        'default', 'Rue Mfoundi',
        ST_GeomFromText('LINESTRING(11.5060 3.8580, 11.5110 3.8610)', 4326),
        'degraded', '2026-11-30T12:00:00Z'
    ),
    (
        '22222222-2222-4222-8222-222222222203',
        'default', 'Piste Nkolbisson',
        ST_GeomFromText('LINESTRING(11.5270 3.8780, 11.5320 3.8820)', 4326),
        'unpaved', '2026-11-29T12:00:00Z'
    ),
    (
        '22222222-2222-4222-8222-222222222204',
        'default', 'Voie Etoudi Sud',
        ST_GeomFromText('LINESTRING(11.4970 3.8505, 11.5010 3.8535)', 4326),
        'impassable', '2026-12-01T00:00:00Z'
    )
ON CONFLICT (id) DO NOTHING;
