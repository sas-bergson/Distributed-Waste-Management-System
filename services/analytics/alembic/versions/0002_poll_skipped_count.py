"""Record the skipped items of the last poll; drop the unused observed_at index.

Revision ID: 0002
Revises: 0001
"""

import sqlalchemy as sa

from alembic import op
from app.config import get_settings

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None

SCHEMA = get_settings().db_schema


def upgrade() -> None:
    # Null until a poll completes after this migration, like data_as_of before the first poll.
    op.add_column("poll_state", sa.Column("skipped_last_poll", sa.Integer), schema=SCHEMA)
    # Reports are now dated by each record's first version (contract 0.3.2), so no query
    # filters report_versions by observed_at any more.
    op.drop_index("ix_report_versions_tenant_observed", "report_versions", schema=SCHEMA)


def downgrade() -> None:
    op.create_index(
        "ix_report_versions_tenant_observed",
        "report_versions",
        ["tenant_id", "observed_at"],
        schema=SCHEMA,
    )
    op.drop_column("poll_state", "skipped_last_poll", schema=SCHEMA)
