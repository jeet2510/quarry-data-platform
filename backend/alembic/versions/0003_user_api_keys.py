"""per-user encrypted Google Maps API key

Revision ID: 0003
Revises: 0002
"""
import sqlalchemy as sa
from alembic import op

revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("users", sa.Column("google_maps_api_key_enc", sa.Text))


def downgrade() -> None:
    op.drop_column("users", "google_maps_api_key_enc")