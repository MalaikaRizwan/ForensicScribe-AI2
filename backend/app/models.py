"""ORM models for ForensicScribe AI."""
import uuid
import datetime as dt

from sqlalchemy import (
    Column, String, Integer, Float, Boolean, ForeignKey, Text, DateTime, JSON
)
from sqlalchemy.orm import relationship

from .database import Base


def gen_id() -> str:
    return str(uuid.uuid4())


def now() -> dt.datetime:
    return dt.datetime.utcnow()


class User(Base):
    __tablename__ = "users"
    id = Column(String, primary_key=True, default=gen_id)
    username = Column(String, unique=True, nullable=False, index=True)
    password_hash = Column(String, nullable=False)
    role = Column(String, nullable=False, default="examiner")  # administrator|examiner|reviewer|viewer
    full_name = Column(String, nullable=True)
    created_at = Column(DateTime, default=now)


class Case(Base):
    __tablename__ = "cases"
    id = Column(String, primary_key=True, default=gen_id)
    fir_number = Column(String, nullable=True)
    title = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    investigating_organization = Column(String, nullable=True, default="NCCIA")
    investigating_officer = Column(String, nullable=True)
    examiner = Column(String, nullable=True)
    status = Column(String, default="open")  # open|archived|closed
    classification = Column(String, nullable=True)
    remarks = Column(Text, nullable=True)
    created_at = Column(DateTime, default=now)
    updated_at = Column(DateTime, default=now, onupdate=now)

    evidence_items = relationship("Evidence", back_populates="case", cascade="all, delete-orphan")


class Evidence(Base):
    __tablename__ = "evidence"
    id = Column(String, primary_key=True, default=gen_id)
    case_id = Column(String, ForeignKey("cases.id"), nullable=False)
    original_filename = Column(String, nullable=False)
    stored_filename = Column(String, nullable=False)
    extension = Column(String, nullable=True)
    mime_type = Column(String, nullable=True)
    file_size = Column(Integer, nullable=True)
    duration_seconds = Column(Float, nullable=True)
    sample_rate = Column(Integer, nullable=True)
    channels = Column(Integer, nullable=True)
    sha256_original = Column(String, nullable=False)
    sha256_working_copy = Column(String, nullable=True)
    storage_path = Column(String, nullable=False)
    working_copy_path = Column(String, nullable=True)
    uploaded_by = Column(String, nullable=True)
    upload_timestamp = Column(DateTime, default=now)
    processing_status = Column(String, default="uploaded")
    examiner_notes = Column(Text, nullable=True)
    integrity_status = Column(String, default="unverified")  # unverified|verified|mismatch

    case = relationship("Case", back_populates="evidence_items")
    jobs = relationship("ProcessingJob", back_populates="evidence", cascade="all, delete-orphan")
    speakers = relationship("Speaker", back_populates="evidence", cascade="all, delete-orphan")
    segments = relationship("TranscriptSegment", back_populates="evidence", cascade="all, delete-orphan")


class ProcessingJob(Base):
    __tablename__ = "processing_jobs"
    id = Column(String, primary_key=True, default=gen_id)
    evidence_id = Column(String, ForeignKey("evidence.id"), nullable=False)
    status = Column(String, default="queued")
    progress_stage = Column(String, nullable=True)
    settings_json = Column(JSON, default=dict)
    model_versions_json = Column(JSON, default=dict)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime, nullable=True)
    completed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=now)

    evidence = relationship("Evidence", back_populates="jobs")


class Speaker(Base):
    __tablename__ = "speakers"
    id = Column(String, primary_key=True, default=gen_id)
    evidence_id = Column(String, ForeignKey("evidence.id"), nullable=False)
    label = Column(String, nullable=False)       # examiner-facing, renameable
    raw_label = Column(String, nullable=False)    # original "Person N" / diarization id
    total_speaking_seconds = Column(Float, default=0.0)
    turn_count = Column(Integer, default=0)

    evidence = relationship("Evidence", back_populates="speakers")
    segments = relationship("TranscriptSegment", back_populates="speaker")


class TranscriptSegment(Base):
    __tablename__ = "transcript_segments"
    id = Column(String, primary_key=True, default=gen_id)
    evidence_id = Column(String, ForeignKey("evidence.id"), nullable=False)
    speaker_id = Column(String, ForeignKey("speakers.id"), nullable=True)
    start_time = Column(Float, nullable=False)
    end_time = Column(Float, nullable=False)
    text = Column(Text, nullable=False)              # current working text
    original_ai_text = Column(Text, nullable=False)  # immutable original
    language = Column(String, nullable=True)
    confidence = Column(Float, nullable=True)
    is_corrected = Column(Boolean, default=False)
    is_verified = Column(Boolean, default=False)
    verified_by = Column(String, nullable=True)
    verified_at = Column(DateTime, nullable=True)
    order_index = Column(Integer, default=0)

    evidence = relationship("Evidence", back_populates="segments")
    speaker = relationship("Speaker", back_populates="segments")
    revisions = relationship("SegmentRevision", back_populates="segment", cascade="all, delete-orphan")


class SegmentRevision(Base):
    __tablename__ = "segment_revisions"
    id = Column(String, primary_key=True, default=gen_id)
    segment_id = Column(String, ForeignKey("transcript_segments.id"), nullable=False)
    old_text = Column(Text, nullable=False)
    new_text = Column(Text, nullable=False)
    editor = Column(String, nullable=False)
    reason = Column(Text, nullable=False)
    created_at = Column(DateTime, default=now)

    segment = relationship("TranscriptSegment", back_populates="revisions")


class AuditEvent(Base):
    __tablename__ = "audit_events"
    id = Column(String, primary_key=True, default=gen_id)
    timestamp = Column(DateTime, default=now)
    username = Column(String, nullable=False)
    action_type = Column(String, nullable=False)
    entity_type = Column(String, nullable=False)
    entity_id = Column(String, nullable=True)
    old_value = Column(Text, nullable=True)
    new_value = Column(Text, nullable=True)
    reason = Column(Text, nullable=True)
    prev_hash = Column(String, nullable=True)
    entry_hash = Column(String, nullable=False)


class ExportRecord(Base):
    __tablename__ = "export_records"
    id = Column(String, primary_key=True, default=gen_id)
    evidence_id = Column(String, ForeignKey("evidence.id"), nullable=False)
    format = Column(String, nullable=False)
    transcript_version = Column(String, nullable=False)  # ai|corrected|verified
    generated_by = Column(String, nullable=True)
    generated_at = Column(DateTime, default=now)
    file_path = Column(String, nullable=False)
    sha256 = Column(String, nullable=False)
