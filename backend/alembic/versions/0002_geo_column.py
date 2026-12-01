"""PostGIS-ready generated geography column + GiST index

Revision ID: 0002
Revises: 0001
Create Date: 2026-01-01 00:00:01
"""
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    # Maintained by Postgres itself from latitude/longitude; never written by the app.
    op.execute(
        """
        ALTER TABLE scraped_entities
        ADD COLUMN geom geography(Point, 4326)
        GENERATED ALWAYS AS (
            CASE WHEN latitude IS NOT NULL AND longitude IS NOT NULL
                 THEN ST_SetSRID(ST_MakePoint(longitude, latitude), 4326)::geography END
        ) STORED
        """
    )
    op.execute("CREATE INDEX ix_scraped_entities_geom ON scraped_entities USING GIST (geom)")


def downgrade() -> None:
    op.execute("DROP INDEX IF EXISTS ix_scraped_entities_geom")
    op.execute("ALTER TABLE scraped_entities DROP COLUMN IF EXISTS geom")
