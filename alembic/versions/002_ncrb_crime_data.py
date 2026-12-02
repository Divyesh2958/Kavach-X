"""Add configurable NCRB data source and import tables.

Revision ID: 002_ncrb_crime_data
Revises: 001_initial_schema
Create Date: 2026-12-02
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "002_ncrb_crime_data"
down_revision: Union[str, None] = "001_initial_schema"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "crime_data_sources",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("organization", sa.String(length=200), nullable=False),
        sa.Column("dataset_title", sa.String(length=300), nullable=True),
        sa.Column("publication_year", sa.Integer(), nullable=True),
        sa.Column("source_url", sa.String(length=500), nullable=False),
        sa.Column("resource_id", sa.String(length=200), nullable=True),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_successful_sync", sa.DateTime(timezone=True), nullable=True),
        sa.Column("dataset_metadata", sa.JSON(), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_crime_data_sources_id", "crime_data_sources", ["id"], unique=False)
    op.create_index("ix_crime_data_sources_resource_id", "crime_data_sources", ["resource_id"], unique=True)

    op.create_table(
        "crime_geographic_areas",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("source_id", sa.Integer(), nullable=False),
        sa.Column("area_name", sa.String(length=250), nullable=False),
        sa.Column("area_type", sa.String(length=80), nullable=True),
        sa.Column("state", sa.String(length=150), nullable=True),
        sa.Column("official_code", sa.String(length=100), nullable=True),
        sa.Column("parent_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(["parent_id"], ["crime_geographic_areas.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source_id"], ["crime_data_sources.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "source_id", "area_name", "area_type", "state", "official_code",
            name="uq_crime_area_source_identity"
        ),
    )
    op.create_index("ix_crime_geographic_areas_id", "crime_geographic_areas", ["id"], unique=False)
    op.create_index(
        "ix_crime_area_type_state", "crime_geographic_areas", ["area_type", "state"], unique=False
    )

    op.create_table(
        "crime_categories",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("source_id", sa.Integer(), nullable=False),
        sa.Column("category_name", sa.String(length=300), nullable=False),
        sa.Column("official_code", sa.String(length=100), nullable=True),
        sa.Column("applicable_legal_framework", sa.String(length=150), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.ForeignKeyConstraint(["source_id"], ["crime_data_sources.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "source_id", "category_name", "official_code",
            name="uq_crime_category_source_identity"
        ),
    )
    op.create_index("ix_crime_categories_id", "crime_categories", ["id"], unique=False)

    op.create_table(
        "crime_statistics",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("area_id", sa.Integer(), nullable=False),
        sa.Column("category_id", sa.Integer(), nullable=True),
        sa.Column("source_id", sa.Integer(), nullable=False),
        sa.Column("reporting_year", sa.Integer(), nullable=False),
        sa.Column("registered_cases", sa.Integer(), nullable=True),
        sa.Column("official_crime_rate", sa.Float(), nullable=True),
        sa.Column("population_denominator", sa.Integer(), nullable=True),
        sa.Column("geographic_level", sa.String(length=80), nullable=True),
        sa.Column("source_fields", sa.JSON(), nullable=False),
        sa.Column("source_record", sa.JSON(), nullable=False),
        sa.Column("source_record_key", sa.String(length=64), nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["area_id"], ["crime_geographic_areas.id"], ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["category_id"], ["crime_categories.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["source_id"], ["crime_data_sources.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("source_id", "source_record_key", name="uq_crime_stat_source_record"),
    )
    op.create_index("ix_crime_statistics_id", "crime_statistics", ["id"], unique=False)
    op.create_index(
        "ix_crime_stat_year_area", "crime_statistics", ["reporting_year", "area_id"], unique=False
    )
    op.create_index(
        "ix_crime_stat_source_year", "crime_statistics", ["source_id", "reporting_year"], unique=False
    )

    op.create_table(
        "crime_import_batches",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("source_id", sa.Integer(), nullable=True),
        sa.Column("resource_id", sa.String(length=200), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("records_processed", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("records_inserted", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("records_updated", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("records_rejected", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("status", sa.String(length=30), nullable=False, server_default="running"),
        sa.Column("error_details", sa.JSON(), nullable=True),
        sa.ForeignKeyConstraint(["source_id"], ["crime_data_sources.id"], ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_crime_import_batches_id", "crime_import_batches", ["id"], unique=False)
    op.create_index(
        "ix_crime_import_source_started",
        "crime_import_batches",
        ["source_id", "started_at"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_table("crime_import_batches")
    op.drop_table("crime_statistics")
    op.drop_table("crime_categories")
    op.drop_table("crime_geographic_areas")
    op.drop_table("crime_data_sources")
