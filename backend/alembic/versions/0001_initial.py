"""initial schema: users, scrape_jobs, scraped_entities

Revision ID: 0001
Revises:
Create Date: 2026-01-01 00:00:00
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql as pg

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("email", sa.String(320), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("role", sa.String(16), nullable=False, server_default="user"),
        sa.Column("is_active", sa.Boolean, nullable=False, server_default=sa.text("true")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_check_constraint("ck_users_role", "users", "role IN ('user','admin')")

    op.create_table(
        "scrape_jobs",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", pg.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.String(200)),
        sa.Column("source", sa.String(64), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        sa.Column("location_params", pg.JSONB, nullable=False, server_default="{}"),
        sa.Column("category_params", pg.JSONB, nullable=False, server_default="{}"),
        sa.Column("extra_factors", pg.JSONB, nullable=False, server_default="{}"),
        sa.Column("records_found", sa.Integer, nullable=False, server_default="0"),
        sa.Column("progress", sa.Integer, nullable=False, server_default="0"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.Column("error_log", sa.Text),
    )
    op.create_index("ix_scrape_jobs_user_id", "scrape_jobs", ["user_id"])
    op.create_index("ix_scrape_jobs_status", "scrape_jobs", ["status"])
    op.create_check_constraint(
        "ck_jobs_status", "scrape_jobs", "status IN ('pending','running','completed','failed')"
    )

    op.create_table(
        "scraped_entities",
        sa.Column("id", pg.UUID(as_uuid=True), primary_key=True),
        sa.Column("job_id", pg.UUID(as_uuid=True), sa.ForeignKey("scrape_jobs.id", ondelete="CASCADE")),
        sa.Column("user_id", pg.UUID(as_uuid=True), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("title", sa.String(512), nullable=False),
        sa.Column("category", sa.String(255)),
        sa.Column("sub_category", sa.String(255)),
        sa.Column("country", sa.String(100)),
        sa.Column("state", sa.String(100)),
        sa.Column("city", sa.String(150)),
        sa.Column("postal_code", sa.String(32)),
        sa.Column("latitude", sa.Float),
        sa.Column("longitude", sa.Float),
        sa.Column("rating", sa.Float),
        sa.Column("review_count", sa.Integer),
        sa.Column("price_numeric", sa.Numeric(14, 2)),
        sa.Column("currency", sa.String(8)),
        sa.Column("contact_email", sa.String(320)),
        sa.Column("contact_phone", sa.String(64)),
        sa.Column("website_url", sa.Text),
        sa.Column("source_url", sa.Text),
        sa.Column("raw_attributes", pg.JSONB, nullable=False, server_default="{}"),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("data_quality_score", sa.Float, nullable=False, server_default="0"),
        sa.Column("scraped_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("is_imported", sa.Boolean, nullable=False, server_default=sa.text("false")),
        sa.UniqueConstraint("user_id", "content_hash", name="uq_entity_user_hash"),
    )
    for col in ("job_id", "user_id", "category", "country", "city", "content_hash", "scraped_at"):
        op.create_index(f"ix_scraped_entities_{col}", "scraped_entities", [col])
    op.create_index("ix_entity_user_scraped", "scraped_entities", ["user_id", "scraped_at"])
    op.create_index("ix_scraped_entities_raw_gin", "scraped_entities", ["raw_attributes"], postgresql_using="gin")


def downgrade() -> None:
    op.drop_table("scraped_entities")
    op.drop_table("scrape_jobs")
    op.drop_table("users")
