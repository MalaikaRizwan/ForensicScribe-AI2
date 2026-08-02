import datetime as dt
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas, security, audit
from ..database import get_db

router = APIRouter(prefix="/transcript", tags=["transcript"])


@router.get("/{evidence_id}/segments")
def get_segments(evidence_id: str, db: Session = Depends(get_db),
                  user: models.User = Depends(security.require_permission("read"))):
    segments = (db.query(models.TranscriptSegment)
                .filter(models.TranscriptSegment.evidence_id == evidence_id)
                .order_by(models.TranscriptSegment.order_index).all())
    return [
        {
            "id": s.id, "start": s.start_time, "end": s.end_time,
            "speaker_id": s.speaker_id,
            "speaker_label": s.speaker.label if s.speaker else None,
            "text": s.text, "original_ai_text": s.original_ai_text,
            "language": s.language, "confidence": s.confidence,
            "is_corrected": s.is_corrected, "is_verified": s.is_verified,
        }
        for s in segments
    ]


@router.get("/{evidence_id}/speakers")
def get_speakers(evidence_id: str, db: Session = Depends(get_db),
                  user: models.User = Depends(security.require_permission("read"))):
    speakers = db.query(models.Speaker).filter(models.Speaker.evidence_id == evidence_id).all()
    return [
        {"id": sp.id, "label": sp.label, "total_speaking_seconds": sp.total_speaking_seconds,
         "turn_count": sp.turn_count}
        for sp in speakers
    ]


@router.patch("/speaker/{speaker_id}/rename")
def rename_speaker(speaker_id: str, payload: schemas.SpeakerRename, db: Session = Depends(get_db),
                    user: models.User = Depends(security.require_permission("write"))):
    speaker = db.query(models.Speaker).filter(models.Speaker.id == speaker_id).first()
    if not speaker:
        raise HTTPException(404, "speaker not found")
    old_label = speaker.label
    speaker.label = payload.new_label
    db.commit()
    audit.log_event(db, user.username, "speaker_renamed", "Speaker", speaker_id,
                     old_value=old_label, new_value=payload.new_label)
    return {"id": speaker.id, "label": speaker.label}


@router.patch("/segment/{segment_id}/correct")
def correct_segment(segment_id: str, payload: schemas.SegmentCorrection, db: Session = Depends(get_db),
                     user: models.User = Depends(security.require_permission("write"))):
    seg = db.query(models.TranscriptSegment).filter(models.TranscriptSegment.id == segment_id).first()
    if not seg:
        raise HTTPException(404, "segment not found")
    if seg.is_verified:
        raise HTTPException(409, "segment is verified/finalized; use the amendment flow instead of direct edit")

    old_text = seg.text
    revision = models.SegmentRevision(
        segment_id=segment_id, old_text=old_text, new_text=payload.new_text,
        editor=user.username, reason=payload.reason,
    )
    db.add(revision)
    seg.text = payload.new_text
    seg.is_corrected = True
    db.commit()

    audit.log_event(db, user.username, "segment_corrected", "TranscriptSegment", segment_id,
                     old_value=old_text, new_value=payload.new_text, reason=payload.reason)
    return {"id": seg.id, "text": seg.text, "is_corrected": True}


@router.get("/segment/{segment_id}/revisions")
def get_revisions(segment_id: str, db: Session = Depends(get_db),
                   user: models.User = Depends(security.require_permission("read"))):
    revisions = (db.query(models.SegmentRevision)
                 .filter(models.SegmentRevision.segment_id == segment_id)
                 .order_by(models.SegmentRevision.created_at).all())
    return [
        {"old_text": r.old_text, "new_text": r.new_text, "editor": r.editor,
         "reason": r.reason, "created_at": r.created_at}
        for r in revisions
    ]


@router.post("/segment/{segment_id}/verify")
def verify_segment(segment_id: str, payload: schemas.VerifyRequest, db: Session = Depends(get_db),
                    user: models.User = Depends(security.require_permission("verify"))):
    seg = db.query(models.TranscriptSegment).filter(models.TranscriptSegment.id == segment_id).first()
    if not seg:
        raise HTTPException(404, "segment not found")
    seg.is_verified = True
    seg.verified_by = user.username
    seg.verified_at = dt.datetime.utcnow()
    db.commit()
    audit.log_event(db, user.username, "segment_verified", "TranscriptSegment", segment_id,
                     reason=payload.certification_note)
    return {"id": seg.id, "is_verified": True, "verified_by": user.username}


@router.post("/segment/{segment_id}/reopen")
def reopen_segment(segment_id: str, payload: schemas.SegmentCorrection, db: Session = Depends(get_db),
                    user: models.User = Depends(security.require_permission("verify"))):
    """Reopens a verified segment for amendment. The reason is required and logged.
    The previously verified text is preserved in the revision history."""
    seg = db.query(models.TranscriptSegment).filter(models.TranscriptSegment.id == segment_id).first()
    if not seg:
        raise HTTPException(404, "segment not found")
    if not seg.is_verified:
        raise HTTPException(409, "segment is not currently verified")

    old_text = seg.text
    revision = models.SegmentRevision(
        segment_id=segment_id, old_text=old_text, new_text=payload.new_text,
        editor=user.username, reason=f"[AMENDMENT after verification] {payload.reason}",
    )
    db.add(revision)
    seg.text = payload.new_text
    seg.is_verified = False
    seg.verified_by = None
    seg.verified_at = None
    db.commit()

    audit.log_event(db, user.username, "segment_reopened", "TranscriptSegment", segment_id,
                     old_value=old_text, new_value=payload.new_text, reason=payload.reason)
    return {"id": seg.id, "text": seg.text, "is_verified": False}
