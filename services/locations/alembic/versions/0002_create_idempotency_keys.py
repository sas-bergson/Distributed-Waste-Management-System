"""Create locations.idempotency_keys (Feature 20: safe retries of POST /reports).

One row per (district, reporter, client key). The row is inserted in the same transaction as the
report it protects, so "the key exists" and "the report exists" can never disagree.

Revision ID: 0002
Revises: 0001
Create Date: 2026-12-14
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = "locations"


def upgrade() -> None:
    op.create_table(
        "idempotency_keys",
        sa.Column("tenant_id", sa.String(100), nullable=False),
        sa.Column("reporter_id", sa.String(100), nullable=False),
        sa.Column("key", sa.String(128), nullable=False),
        # SHA-256 (hex) of the canonical request body: detects a key reused for another request
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("report_id", sa.Uuid(), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("tenant_id", "reporter_id", "key", name="pk_idempotency_keys"),
        # DEFERRABLE: the key row is claimed first (to win the race), the report row follows in
        # the same transaction; the constraint is checked at COMMIT.
        sa.ForeignKeyConstraint(
            ["report_id"],
            [f"{SCHEMA}.waste_reports.id"],
            name="fk_idempotency_keys_report",
            ondelete="CASCADE",
            deferrable=True,
            initially="DEFERRED",
        ),
        sa.CheckConstraint("char_length(key) BETWEEN 1 AND 128", name="ck_idempotency_keys_key"),
        sa.CheckConstraint("char_length(fingerprint) = 64", name="ck_idempotency_keys_fp"),
        schema=SCHEMA,
    )
    # Purge job: DELETE ... WHERE expires_at <= now()
    op.create_index(
        "ix_idempotency_keys_expires", "idempotency_keys", ["expires_at"], schema=SCHEMA
    )
    op.create_index("ix_idempotency_keys_report", "idempotency_keys", ["report_id"], schema=SCHEMA)


def downgrade() -> None:
    op.drop_table("idempotency_keys", schema=SCHEMA)
