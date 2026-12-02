from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import relationship

from backend.database import Base


def utc_now():
    return datetime.now(timezone.utc)


class CrimeDataSource(Base):
    __tablename__ = "crime_data_sources"

    id = Column(Integer, primary_key=True, index=True)
    organization = Column(String(200), nullable=False)
    dataset_title = Column(String(300), nullable=True)
    publication_year = Column(Integer, nullable=True)
    source_url = Column(String(500), nullable=False)
    resource_id = Column(String(200), unique=True, nullable=True, index=True)
    retrieved_at = Column(DateTime(timezone=True), nullable=True)
    last_successful_sync = Column(DateTime(timezone=True), nullable=True)
    dataset_metadata = Column(JSON, nullable=True)

    areas = relationship("CrimeGeographicArea", back_populates="source")
    categories = relationship("CrimeCategory", back_populates="source")
    statistics = relationship("CrimeStatistic", back_populates="source")
    import_batches = relationship("CrimeImportBatch", back_populates="source")


class CrimeGeographicArea(Base):
    __tablename__ = "crime_geographic_areas"
    __table_args__ = (
        UniqueConstraint(
            "source_id", "area_name", "area_type", "state", "official_code",
            name="uq_crime_area_source_identity"
        ),
        Index("ix_crime_area_type_state", "area_type", "state"),
    )

    id = Column(Integer, primary_key=True, index=True)
    source_id = Column(Integer, ForeignKey("crime_data_sources.id", ondelete="CASCADE"), nullable=False)
    area_name = Column(String(250), nullable=False)
    area_type = Column(String(80), nullable=True)
    state = Column(String(150), nullable=True)
    official_code = Column(String(100), nullable=True)
    parent_id = Column(Integer, ForeignKey("crime_geographic_areas.id", ondelete="SET NULL"), nullable=True)

    source = relationship("CrimeDataSource", back_populates="areas")
    parent = relationship("CrimeGeographicArea", remote_side=[id], backref="children")
    statistics = relationship("CrimeStatistic", back_populates="area")


class CrimeCategory(Base):
    __tablename__ = "crime_categories"
    __table_args__ = (
        UniqueConstraint(
            "source_id", "category_name", "official_code",
            name="uq_crime_category_source_identity"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    source_id = Column(Integer, ForeignKey("crime_data_sources.id", ondelete="CASCADE"), nullable=False)
    category_name = Column(String(300), nullable=False)
    official_code = Column(String(100), nullable=True)
    applicable_legal_framework = Column(String(150), nullable=True)
    description = Column(Text, nullable=True)

    source = relationship("CrimeDataSource", back_populates="categories")
    statistics = relationship("CrimeStatistic", back_populates="category")


class CrimeStatistic(Base):
    __tablename__ = "crime_statistics"
    __table_args__ = (
        UniqueConstraint("source_id", "source_record_key", name="uq_crime_stat_source_record"),
        Index("ix_crime_stat_year_area", "reporting_year", "area_id"),
        Index("ix_crime_stat_source_year", "source_id", "reporting_year"),
    )

    id = Column(Integer, primary_key=True, index=True)
    area_id = Column(Integer, ForeignKey("crime_geographic_areas.id", ondelete="CASCADE"), nullable=False)
    category_id = Column(Integer, ForeignKey("crime_categories.id", ondelete="SET NULL"), nullable=True)
    source_id = Column(Integer, ForeignKey("crime_data_sources.id", ondelete="CASCADE"), nullable=False)
    reporting_year = Column(Integer, nullable=False)
    registered_cases = Column(Integer, nullable=True)
    official_crime_rate = Column(Float, nullable=True)
    population_denominator = Column(Integer, nullable=True)
    geographic_level = Column(String(80), nullable=True)
    source_fields = Column(JSON, nullable=False)
    source_record = Column(JSON, nullable=False)
    source_record_key = Column(String(64), nullable=False)
    retrieved_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)

    area = relationship("CrimeGeographicArea", back_populates="statistics")
    category = relationship("CrimeCategory", back_populates="statistics")
    source = relationship("CrimeDataSource", back_populates="statistics")


class CrimeImportBatch(Base):
    __tablename__ = "crime_import_batches"
    __table_args__ = (
        Index("ix_crime_import_source_started", "source_id", "started_at"),
    )

    id = Column(Integer, primary_key=True, index=True)
    source_id = Column(Integer, ForeignKey("crime_data_sources.id", ondelete="SET NULL"), nullable=True)
    resource_id = Column(String(200), nullable=False)
    started_at = Column(DateTime(timezone=True), nullable=False, default=utc_now)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    records_processed = Column(Integer, nullable=False, default=0)
    records_inserted = Column(Integer, nullable=False, default=0)
    records_updated = Column(Integer, nullable=False, default=0)
    records_rejected = Column(Integer, nullable=False, default=0)
    status = Column(String(30), nullable=False, default="running")
    error_details = Column(JSON, nullable=True)

    source = relationship("CrimeDataSource", back_populates="import_batches")
