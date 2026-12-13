"""Unit tests for Feature 21 (PostGIS schema & seeding)."""

from __future__ import annotations

import ast
import sys
import unittest
import uuid
from pathlib import Path

SERVICE_ROOT = Path(__file__).resolve().parents[1]
SRC_ROOT = SERVICE_ROOT / "src"
if str(SRC_ROOT) not in sys.path:
    sys.path.insert(0, str(SRC_ROOT))

from locations_db.enums import (  # noqa: E402
    AmountBucket,
    LocationSource,
    ReportStatus,
    RoadCondition,
    WasteType,
)
from locations_db.seed_data import (  # noqa: E402
    ROAD_SEGMENT_SEEDS,
    WASTE_LOCATION_SEEDS,
)


class TestLocationsEnums(unittest.TestCase):
    """Verify domain enums match the DWMS README palette and specification."""

    def test_amount_buckets_match_palette(self) -> None:
        self.assertEqual(
            {b.value for b in AmountBucket},
            {"empty", "low", "moderate", "high", "overflow", "unknown"},
        )

    def test_road_conditions_match_palette(self) -> None:
        self.assertEqual(
            {c.value for c in RoadCondition},
            {"good", "degraded", "unpaved", "impassable"},
        )

    def test_location_sources(self) -> None:
        self.assertEqual(
            {s.value for s in LocationSource},
            {"citizen", "field_agent", "iot_bin"},
        )

    def test_report_statuses(self) -> None:
        self.assertEqual(
            {s.value for s in ReportStatus},
            {"active", "stale", "resolved", "rejected"},
        )

    def test_waste_types_non_empty(self) -> None:
        self.assertIn("mixed", {w.value for w in WasteType})
        self.assertIn("organic", {w.value for w in WasteType})
        self.assertIn("plastic", {w.value for w in WasteType})


class TestSeedData(unittest.TestCase):
    """Verify deterministic seed data integrity and coverage."""

    def test_waste_location_seeds_cover_all_amount_buckets(self) -> None:
        covered = {seed.amount_bucket for seed in WASTE_LOCATION_SEEDS}
        self.assertEqual(covered, set(AmountBucket))

    def test_road_segment_seeds_cover_all_conditions(self) -> None:
        covered = {seed.road_condition for seed in ROAD_SEGMENT_SEEDS}
        self.assertEqual(covered, set(RoadCondition))

    def test_waste_location_coordinates_and_ids_are_valid(self) -> None:
        ids = set()
        for seed in WASTE_LOCATION_SEEDS:
            parsed_id = uuid.UUID(seed.id)
            self.assertNotIn(parsed_id, ids)
            ids.add(parsed_id)
            self.assertGreaterEqual(seed.longitude, -180.0)
            self.assertLessEqual(seed.longitude, 180.0)
            self.assertGreaterEqual(seed.latitude, -90.0)
            self.assertLessEqual(seed.latitude, 90.0)
            if seed.fill_percentage is not None:
                self.assertGreaterEqual(seed.fill_percentage, 0)
                self.assertLessEqual(seed.fill_percentage, 100)

    def test_road_segment_coordinates_and_ids_are_valid(self) -> None:
        ids = set()
        for segment in ROAD_SEGMENT_SEEDS:
            parsed_id = uuid.UUID(segment.id)
            self.assertNotIn(parsed_id, ids)
            ids.add(parsed_id)
            self.assertGreaterEqual(len(segment.coordinates), 2)
            for lon, lat in segment.coordinates:
                self.assertGreaterEqual(lon, -180.0)
                self.assertLessEqual(lon, 180.0)
                self.assertGreaterEqual(lat, -90.0)
                self.assertLessEqual(lat, 90.0)

    def test_seed_includes_stale_and_active_records(self) -> None:
        statuses = {seed.status for seed in WASTE_LOCATION_SEEDS}
        self.assertIn(ReportStatus.ACTIVE, statuses)
        self.assertIn(ReportStatus.STALE, statuses)


class TestSqlAndMigrationArtefacts(unittest.TestCase):
    """Verify SQL DDL, seed SQL, and Alembic migration structure."""

    def test_init_sql_creates_postgis_schema_and_gist_indexes(self) -> None:
        init_sql = (SERVICE_ROOT / "sql" / "001_init_postgis.sql").read_text(encoding="utf-8")
        self.assertIn("CREATE EXTENSION IF NOT EXISTS postgis;", init_sql)
        self.assertIn("CREATE SCHEMA IF NOT EXISTS locations;", init_sql)
        self.assertIn("geometry(Point, 4326)", init_sql)
        self.assertIn("geometry(LineString, 4326)", init_sql)
        self.assertIn("USING GIST (geom)", init_sql)

    def test_seed_sql_is_idempotent(self) -> None:
        seed_sql = (SERVICE_ROOT / "sql" / "002_seed_sample_data.sql").read_text(encoding="utf-8")
        self.assertIn("ON CONFLICT (id) DO NOTHING;", seed_sql)
        for seed in WASTE_LOCATION_SEEDS:
            self.assertIn(seed.id, seed_sql)
        for segment in ROAD_SEGMENT_SEEDS:
            self.assertIn(segment.id, seed_sql)

    def test_alembic_migration_is_valid_python_with_upgrade_and_downgrade(self) -> None:
        migration_path = (
            SERVICE_ROOT / "alembic" / "versions" / "0001_create_locations_postgis_schema.py"
        )
        source = migration_path.read_text(encoding="utf-8")
        tree = ast.parse(source)
        function_names = {
            node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)
        }
        self.assertIn("upgrade", function_names)
        self.assertIn("downgrade", function_names)
        self.assertIn('postgresql_using="gist"', source)


if __name__ == "__main__":
    unittest.main()
