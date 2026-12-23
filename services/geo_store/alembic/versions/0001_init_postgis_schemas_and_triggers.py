"""Init PostGIS extension, locations & requests schemas, tables, and discovery triggers."""

from alembic import op
import geoalchemy2
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "0001_init"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis;")
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto;")
    op.execute("CREATE SCHEMA IF NOT EXISTS locations;")
    op.execute("CREATE SCHEMA IF NOT EXISTS requests;")

    # 1. locations.locations
    op.create_table(
        "locations",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("location", geoalchemy2.types.Geometry(geometry_type="POINT", srid=4326), nullable=False),
        sa.Column("display_name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("status", sa.Text(), server_default=sa.text("'ACTIVE'"), nullable=False),
        sa.Column("current_amount_bucket", sa.Text(), server_default=sa.text("'UNKNOWN'"), nullable=False),
        sa.Column("primary_waste_type", sa.Text(), nullable=True),
        sa.Column("last_reported_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("reporter_id", sa.Text(), nullable=False),
        sa.Column("reporter_role", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema="locations",
    )
    op.create_index("ix_locations_geom", "locations", ["location"], unique=False, schema="locations", postgresql_using="gist")
    op.create_index("ix_locations_tenant_status", "locations", ["tenant_id", "status"], unique=False, schema="locations")
    op.create_index("ix_locations_tenant_bucket", "locations", ["tenant_id", "current_amount_bucket"], unique=False, schema="locations")
    op.create_index("ix_locations_last_reported", "locations", ["last_reported_at"], unique=False, schema="locations")

    # 2. locations.waste_reports
    op.create_table(
        "waste_reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("location_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("client_report_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("location", geoalchemy2.types.Geometry(geometry_type="POINT", srid=4326), nullable=False),
        sa.Column("accuracy_m", sa.Float(), nullable=True),
        sa.Column("location_source", sa.Text(), nullable=False),
        sa.Column("amount_bucket", sa.Text(), nullable=False),
        sa.Column("waste_type", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("photo_url", sa.Text(), nullable=True),
        sa.Column("status", sa.Text(), server_default=sa.text("'ACCEPTED'"), nullable=False),
        sa.Column("reporter_id", sa.Text(), nullable=False),
        sa.Column("reporter_role", sa.Text(), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.ForeignKeyConstraint(["location_id"], ["locations.locations.id"]),
        sa.PrimaryKeyConstraint("id"),
        schema="locations",
    )
    op.create_index("ix_waste_reports_geom", "waste_reports", ["location"], unique=False, schema="locations", postgresql_using="gist")
    op.create_index("ix_waste_reports_loc_obs", "waste_reports", ["tenant_id", "location_id", "observed_at"], unique=False, schema="locations")
    op.create_index(
        "uq_waste_reports_client_id",
        "waste_reports",
        ["tenant_id", "client_report_id"],
        unique=True,
        schema="locations",
        postgresql_where=sa.text("client_report_id IS NOT NULL"),
    )

    # 3. locations.road_segments
    op.create_table(
        "road_segments",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("geometry", geoalchemy2.types.Geometry(geometry_type="LINESTRING", srid=4326), nullable=False),
        sa.Column("road_name", sa.Text(), nullable=True),
        sa.Column("condition", sa.Text(), server_default=sa.text("'GOOD'"), nullable=False),
        sa.Column("reported_by", sa.Text(), nullable=False),
        sa.Column("reporter_role", sa.Text(), nullable=False),
        sa.Column("last_reported_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema="locations",
    )
    op.create_index("ix_road_segments_geom", "road_segments", ["geometry"], unique=False, schema="locations", postgresql_using="gist")
    op.create_index("ix_road_segments_tenant_cond", "road_segments", ["tenant_id", "condition"], unique=False, schema="locations")

    # 4. requests.requests
    op.create_table(
        "requests",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("location_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("state", sa.Text(), server_default=sa.text("'REQUESTED'"), nullable=False),
        sa.Column("priority", sa.Text(), server_default=sa.text("'NORMAL'"), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("rejection_reason", sa.Text(), nullable=True),
        sa.Column("requested_by", sa.Text(), nullable=False),
        sa.Column("assigned_provider_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("idempotency_key", sa.Text(), nullable=False),
        sa.Column("sla_deadline", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("assigned_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("rejected_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancelled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema="requests",
    )
    op.create_index("ix_requests_tenant_state", "requests", ["tenant_id", "state", "created_at"], unique=False, schema="requests")
    op.create_index("ix_requests_tenant_loc", "requests", ["tenant_id", "location_id"], unique=False, schema="requests")
    op.create_index("uq_requests_idempotency", "requests", ["tenant_id", "idempotency_key"], unique=True, schema="requests")

    # 5. requests.request_audit_logs
    op.create_table(
        "request_audit_logs",
        sa.Column("id", postgresql.UUID(as_uuid=True), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("request_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tenant_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("from_state", sa.Text(), nullable=True),
        sa.Column("to_state", sa.Text(), nullable=False),
        sa.Column("actor_id", sa.Text(), nullable=False),
        sa.Column("actor_role", sa.Text(), nullable=False),
        sa.Column("reason", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["request_id"], ["requests.requests.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        schema="requests",
    )
    op.create_index("ix_audit_tenant_req", "request_audit_logs", ["tenant_id", "request_id", "created_at"], unique=False, schema="requests")

    # 6. Trigger 1: BEFORE INSERT assign_location() (< 8 meters in same tenant)
    op.execute("""
    CREATE OR REPLACE FUNCTION locations.assign_location()
    RETURNS TRIGGER AS $$
    DECLARE
        matched_id UUID;
    BEGIN
        IF NEW.location_id IS NULL THEN
            SELECT loc.id INTO matched_id
            FROM locations.locations loc
            WHERE loc.tenant_id = NEW.tenant_id
              AND loc.status = 'ACTIVE'
              AND ST_DWithin(loc.location::geography, NEW.location::geography, 8.0)
            ORDER BY ST_Distance(loc.location::geography, NEW.location::geography) ASC
            LIMIT 1;

            IF matched_id IS NOT NULL THEN
                NEW.location_id := matched_id;
                UPDATE locations.locations
                SET current_amount_bucket = NEW.amount_bucket,
                    primary_waste_type = NEW.waste_type,
                    last_reported_at = GREATEST(last_reported_at, NEW.observed_at),
                    updated_at = now()
                WHERE id = matched_id;
            END IF;
        END IF;
        RETURN NEW;
    END;
    $$ LANGUAGE plpgsql;
    """)

    op.execute("""CREATE TRIGGER trg_assign_location
    BEFORE INSERT ON locations.waste_reports
    FOR EACH ROW
    EXECUTE FUNCTION locations.assign_location();
    """)

    # 7. Trigger 2: AFTER INSERT location_from_report() (Progressive Location Discovery)
    op.execute("""
    CREATE OR REPLACE FUNCTION locations.location_from_report()
    RETURNS TRIGGER AS $$
    DECLARE
        new_loc_id UUID;
        lat DOUBLE PRECISION;
        lon DOUBLE PRECISION;
    BEGIN
        IF NEW.location_id IS NULL THEN
            lat := ST_Y(NEW.location);
            lon := ST_X(NEW.location);

            INSERT INTO locations.locations (
                tenant_id,
                location,
                display_name,
                description,
                status,
                current_amount_bucket,
                primary_waste_type,
                last_reported_at,
                reporter_id,
                reporter_role
            ) VALUES (
                NEW.tenant_id,
                NEW.location,
                COALESCE(NULLIF(NEW.description, ''), format('Discovered Site (%.5f, %.5f)', lat, lon)),
                NEW.description,
                'ACTIVE',
                NEW.amount_bucket,
                NEW.waste_type,
                NEW.observed_at,
                NEW.reporter_id,
                NEW.reporter_role
            )
            RETURNING id INTO new_loc_id;

            UPDATE locations.waste_reports
            SET location_id = new_loc_id
            WHERE id = NEW.id;
        END IF;
        RETURN NEW;
    END;
    $$ LANGUAGE plpgsql;
    """)

    op.execute("""CREATE TRIGGER trg_location_from_report
    AFTER INSERT ON locations.waste_reports
    FOR EACH ROW
    EXECUTE FUNCTION locations.location_from_report();
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS trg_location_from_report ON locations.waste_reports;")
    op.execute("DROP FUNCTION IF EXISTS locations.location_from_report();")
    op.execute("DROP TRIGGER IF EXISTS trg_assign_location ON locations.waste_reports;")
    op.execute("DROP FUNCTION IF EXISTS locations.assign_location();")
    op.drop_table("request_audit_logs", schema="requests")
    op.drop_table("requests", schema="requests")
    op.drop_table("road_segments", schema="locations")
    op.drop_table("waste_reports", schema="locations")
    op.drop_table("locations", schema="locations")