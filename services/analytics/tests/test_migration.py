from pathlib import Path

import pytest

from alembic import command
from alembic.config import Config

SERVICE = Path(__file__).resolve().parents[1]


def _sql(capsys: pytest.CaptureFixture[str], *steps: str) -> str:
    # Offline mode prints the SQL without a database.
    config = Config(str(SERVICE / "alembic.ini"))
    config.set_main_option("script_location", str(SERVICE / "alembic"))
    for step in steps:
        if step == "upgrade":
            command.upgrade(config, "head", sql=True)
        else:
            command.downgrade(config, "head:base", sql=True)
    return capsys.readouterr().out


def test_upgrade_creates_the_schema_tables_and_spatial_index(
    capsys: pytest.CaptureFixture[str],
) -> None:
    sql = _sql(capsys, "upgrade")
    assert 'CREATE SCHEMA IF NOT EXISTS "analytics"' in sql
    assert "CREATE EXTENSION IF NOT EXISTS postgis" in sql
    assert "CREATE TABLE analytics.report_versions" in sql
    assert "PRIMARY KEY (id, version)" in sql
    assert "CREATE TABLE analytics.poll_state" in sql
    assert "USING gist (location)" in sql
    assert "CREATE TABLE analytics.alembic_version" in sql


def test_0002_records_skipped_items_and_drops_the_observed_index(
    capsys: pytest.CaptureFixture[str],
) -> None:
    sql = _sql(capsys, "upgrade")
    after_0002 = sql.split("-- Running upgrade 0001 -> 0002", 1)[1]
    assert "ALTER TABLE analytics.poll_state ADD COLUMN skipped_last_poll INTEGER" in after_0002
    assert "DROP INDEX analytics.ix_report_versions_tenant_observed" in after_0002


def test_downgrade_drops_what_upgrade_made(capsys: pytest.CaptureFixture[str]) -> None:
    sql = _sql(capsys, "downgrade")
    undo_0002 = sql.split("-- Running downgrade 0002 -> 0001", 1)[1].split("-- Running", 1)[0]
    assert "ALTER TABLE analytics.poll_state DROP COLUMN skipped_last_poll" in undo_0002
    assert "CREATE INDEX ix_report_versions_tenant_observed" in undo_0002
    assert "DROP TABLE analytics.poll_state" in sql
    assert "DROP TABLE analytics.report_versions" in sql
