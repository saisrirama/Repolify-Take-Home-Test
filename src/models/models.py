from sqlalchemy import Column, Integer, String, Date, DateTime, Text, ForeignKey, UniqueConstraint, JSON
from sqlalchemy.orm import relationship
from . import Base

class Legislation(Base):
    __tablename__ = "legislation"
    id = Column(Integer, primary_key=True)
    identifier = Column(String, unique=True, nullable=False, index=True)
    title = Column(String, nullable=False)
    type = Column(String, nullable=False)
    status = Column(String, nullable=False)
    enacted_date = Column(Date)
    last_updated = Column(Date)
    source_url = Column(String)
    content_hash = Column(String, nullable=False)
    created_at = Column(DateTime, server_default="now()")
    updated_at = Column(DateTime, server_default="now()", onupdate="now()")

    versions = relationship("LegislationVersion", back_populates="legislation", cascade="all, delete-orphan")
    sections = relationship("LegislationSection", back_populates="legislation", cascade="all, delete-orphan")
    change_history = relationship("ChangeHistory", back_populates="legislation", cascade="all, delete-orphan")
    chunks = relationship("Chunk", back_populates="legislation", cascade="all, delete-orphan")

class LegislationVersion(Base):
    __tablename__ = "legislation_versions"
    id = Column(Integer, primary_key=True)
    legislation_id = Column(Integer, ForeignKey("legislation.id"), nullable=False)
    version_date = Column(DateTime, nullable=False)
    content_hash = Column(String, nullable=False)
    raw_content = Column(Text, nullable=False)

    legislation = relationship("Legislation", back_populates="versions")

class LegislationSection(Base):
    __tablename__ = "legislation_sections"
    id = Column(Integer, primary_key=True)
    legislation_id = Column(Integer, ForeignKey("legislation.id"), nullable=False)
    section_number = Column(String, nullable=False)
    heading = Column(String)
    content = Column(Text, nullable=False)

    legislation = relationship("Legislation", back_populates="sections")

class ChangeHistory(Base):
    __tablename__ = "change_history"
    id = Column(Integer, primary_key=True)
    legislation_id = Column(Integer, ForeignKey("legislation.id"), nullable=False)
    change_type = Column(String, nullable=False)
    description = Column(Text)
    change_date = Column(DateTime, nullable=False)

    legislation = relationship("Legislation", back_populates="change_history")

class IngestionRun(Base):
    __tablename__ = "ingestion_runs"
    id = Column(Integer, primary_key=True)
    started_at = Column(DateTime, nullable=False)
    completed_at = Column(DateTime)
    documents_processed = Column(Integer, default=0)
    updates_detected = Column(Integer, default=0)
    unchanged = Column(Integer, default=0)
    errors = Column(Integer, default=0)
    valid_records_stored = Column(Integer, default=0)
    records_skipped = Column(Integer, default=0)
    parsing_errors = Column(Integer, default=0)
    discovered_records = Column(Integer, default=0)
    successful_records = Column(Integer, default=0)
    skipped_records = Column(Integer, default=0)
    failed_records = Column(Integer, default=0)
    error_details = Column(JSON, default=list)

class Chunk(Base):
    __tablename__ = "chunks"
    id = Column(Integer, primary_key=True)
    legislation_id = Column(Integer, ForeignKey("legislation.id"), nullable=False)
    section_id = Column(Integer, ForeignKey("legislation_sections.id"))
    chunk_index = Column(Integer, nullable=False)
    chunk_text = Column(Text, nullable=False)
    token_count = Column(Integer, nullable=False)

    legislation = relationship("Legislation", back_populates="chunks")
    # optional relationship to section if needed
    # section = relationship("LegislationSection")
