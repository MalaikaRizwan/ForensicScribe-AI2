import os
import uuid
import mimetypes
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from .. import models, security, audit, hashing, pipeline
from ..database import get_db

router = APIRouter(prefix="/evidence", tags=["evidence"])

STORAGE_DIR = os.environ.get("EVIDENCE_STORAGE_DIR", "./storage/evidence")
WORKING_DIR = os.environ.get("EVIDENCE_WORKING_DIR", "./storage/working")
ALLOWED_EXTENSIONS = {
    ".wav", ".mp3", ".m4a", ".aac", ".flac", ".ogg",
    ".mp4", ".mov", ".mkv", ".webm",
}
MAX_UPLOAD_SIZE_MB = int(os.environ.get("MAX_UPLOAD_SIZE_MB", "500"))


@router.post("/{case_id}/upload")
def upload_evidence(case_id: str, file: UploadFile = File(...), db: Session = Depends(get_db),
                     user: models.User = Depends(security.require_permission("write"))):
    case = db.query(models.Case).filter(models.Case.id == case_id).first()
    if not case:
        raise HTTPException(404, "case not found")

    orig_name = file.filename or "upload"
    ext = os.path.splitext(orig_name)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(400, f"unsupported file extension '{ext}'. Allowed: {sorted(ALLOWED_EXTENSIONS)}")

    os.makedirs(STORAGE_DIR, exist_ok=True)
    # Never trust the user-supplied filename for storage -- use a random internal name.
    stored_filename = f"{uuid.uuid4()}{ext}"
    stored_path = os.path.join(STORAGE_DIR, stored_filename)

    size = 0
    max_bytes = MAX_UPLOAD_SIZE_MB * 1024 * 1024
    with open(stored_path, "wb") as out:
        while True:
            chunk = file.file.read(1024 * 1024)
            if not chunk:
                break
            size += len(chunk)
            if size > max_bytes:
                out.close()
                os.remove(stored_path)
                raise HTTPException(400, f"file exceeds max upload size of {MAX_UPLOAD_SIZE_MB} MB")
            out.write(chunk)

    # Make the original read-only at the filesystem level as a safety net.
    os.chmod(stored_path, 0o444)

    sha256_original = hashing.sha256_file(stored_path)

    metadata = {}
    try:
        metadata = pipeline.probe_media(stored_path)
    except pipeline.PipelineDependencyError:
        pass  # ffmpeg not available yet -- evidence is still safely stored and hashed

    evidence = models.Evidence(
        case_id=case_id,
        original_filename=orig_name,
        stored_filename=stored_filename,
        extension=ext,
        mime_type=file.content_type,
        file_size=size,
        duration_seconds=metadata.get("duration_seconds"),
        sample_rate=metadata.get("sample_rate"),
        channels=metadata.get("channels"),
        sha256_original=sha256_original,
        storage_path=stored_path,
        uploaded_by=user.username,
        processing_status="uploaded",
        integrity_status="verified",
    )
    db.add(evidence)
    db.commit()
    db.refresh(evidence)

    audit.log_event(db, user.username, "evidence_uploaded", "Evidence", evidence.id,
                     new_value={"filename": orig_name, "sha256": sha256_original, "size": size})

    return {
        "id": evidence.id,
        "original_filename": evidence.original_filename,
        "sha256_original": evidence.sha256_original,
        "file_size": evidence.file_size,
        "duration_seconds": evidence.duration_seconds,
    }


@router.get("/{evidence_id}/stream")
def stream_evidence(evidence_id: str, db: Session = Depends(get_db),
                     user: models.User = Depends(security.require_permission("read"))):
    """Streams audio for playback in the transcript workspace. Prefers the
    normalized working copy (consistent format for the waveform/player); falls
    back to the original file if processing hasn't produced a working copy yet.
    Starlette's FileResponse supports HTTP Range requests, so seeking works."""
    ev = db.query(models.Evidence).filter(models.Evidence.id == evidence_id).first()
    if not ev:
        raise HTTPException(404, "evidence not found")

    path = ev.working_copy_path if ev.working_copy_path and os.path.exists(ev.working_copy_path) else ev.storage_path
    if not os.path.exists(path):
        raise HTTPException(404, "media file missing from storage")

    media_type = mimetypes.guess_type(path)[0] or "application/octet-stream"
    return FileResponse(path, media_type=media_type)


@router.get("/{evidence_id}")
def get_evidence(evidence_id: str, db: Session = Depends(get_db),
                  user: models.User = Depends(security.require_permission("read"))):
    ev = db.query(models.Evidence).filter(models.Evidence.id == evidence_id).first()
    if not ev:
        raise HTTPException(404, "evidence not found")
    return {
        "id": ev.id, "case_id": ev.case_id, "original_filename": ev.original_filename,
        "mime_type": ev.mime_type, "file_size": ev.file_size, "duration_seconds": ev.duration_seconds,
        "sample_rate": ev.sample_rate, "channels": ev.channels,
        "sha256_original": ev.sha256_original, "sha256_working_copy": ev.sha256_working_copy,
        "processing_status": ev.processing_status, "integrity_status": ev.integrity_status,
        "upload_timestamp": ev.upload_timestamp, "uploaded_by": ev.uploaded_by,
        "examiner_notes": ev.examiner_notes,
    }


@router.post("/{evidence_id}/verify-integrity")
def verify_integrity(evidence_id: str, db: Session = Depends(get_db),
                      user: models.User = Depends(security.require_permission("read"))):
    ev = db.query(models.Evidence).filter(models.Evidence.id == evidence_id).first()
    if not ev:
        raise HTTPException(404, "evidence not found")
    if not os.path.exists(ev.storage_path):
        ev.integrity_status = "mismatch"
        db.commit()
        audit.log_event(db, user.username, "integrity_check_failed", "Evidence", ev.id,
                         reason="stored file missing")
        return {"matches": False, "detail": "stored file missing from disk"}

    current_hash = hashing.sha256_file(ev.storage_path)
    matches = current_hash == ev.sha256_original
    ev.integrity_status = "verified" if matches else "mismatch"
    db.commit()
    audit.log_event(db, user.username, "integrity_verified", "Evidence", ev.id,
                     old_value=ev.sha256_original, new_value=current_hash,
                     reason="manual re-verification")
    return {"matches": matches, "recorded_hash": ev.sha256_original, "current_hash": current_hash}
