"""Pydantic schemas for request/response validation."""
import datetime as dt
from typing import Optional
from pydantic import BaseModel


class UserCreate(BaseModel):
    username: str
    password: str
    role: str = "examiner"
    full_name: Optional[str] = None


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"
    role: str


class CaseCreate(BaseModel):
    title: str
    description: Optional[str] = None
    fir_number: Optional[str] = None
    investigating_officer: Optional[str] = None
    examiner: Optional[str] = None
    classification: Optional[str] = None
    remarks: Optional[str] = None


class CaseOut(BaseModel):
    id: str
    title: str
    description: Optional[str]
    fir_number: Optional[str]
    investigating_officer: Optional[str]
    examiner: Optional[str]
    status: str
    created_at: dt.datetime

    class Config:
        from_attributes = True


class ProcessingSettings(BaseModel):
    language: str = "auto"           # auto | en | ur
    model_size: str = "large-v3"
    device: str = "auto"             # auto | cpu | cuda
    num_speakers: Optional[int] = None
    min_speakers: Optional[int] = None
    max_speakers: Optional[int] = None


class SegmentCorrection(BaseModel):
    new_text: str
    reason: str


class VerifyRequest(BaseModel):
    certification_note: Optional[str] = None


class SpeakerRename(BaseModel):
    new_label: str
