import os
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from .. import models, security, audit, hashing, exports as exp
from ..database import get_db

router = APIRouter(prefix="/export", tags=["export"])

EXPORT_DIR = os.environ.get("EXPORT_DIR", "./storage/exports")


def _get_segments_for_version(db, evidence_id, version):
    q = db.query(models.TranscriptSegment).filter(models.TranscriptSegment.evidence_id == evidence_id)
    if version == "verified":
        q = q.filter(models.TranscriptSegment.is_verified == True)  # noqa: E712
    return q.order_by(models.TranscriptSegment.order_index).all()


@router.get("/{evidence_id}/{fmt}")
def export_transcript(evidence_id: str, fmt: str, version: str = "ai", db: Session = Depends(get_db),
                       user: models.User = Depends(security.require_permission("export"))):
    if fmt not in {"txt", "json", "docx", "pdf", "srt", "vtt"}:
        raise HTTPException(400, "unsupported format")
    if version not in {"ai", "corrected", "verified"}:
        raise HTTPException(400, "version must be one of ai|corrected|verified")

    evidence = db.query(models.Evidence).filter(models.Evidence.id == evidence_id).first()
    if not evidence:
        raise HTTPException(404, "evidence not found")
    case = db.query(models.Case).filter(models.Case.id == evidence.case_id).first()

    segments = _get_segments_for_version(db, evidence_id, version)
    if not segments:
        raise HTTPException(404, f"no segments found for version '{version}'")

    os.makedirs(EXPORT_DIR, exist_ok=True)
    out_path = os.path.join(EXPORT_DIR, f"{evidence_id}_{version}.{fmt}")

    if fmt == "txt":
        exp.generate_txt(evidence, segments, out_path, version)
    elif fmt == "json":
        exp.generate_json(evidence, segments, out_path, version)
    elif fmt == "srt":
        exp.generate_srt(segments, out_path)
    elif fmt == "vtt":
        exp.generate_vtt(segments, out_path)
    elif fmt == "docx":
        exp.generate_docx(case, evidence, segments, out_path, version, {})
    elif fmt == "pdf":
        exp.generate_pdf(case, evidence, segments, out_path, version, {})

    file_hash = hashing.sha256_file(out_path)
    record = models.ExportRecord(
        evidence_id=evidence_id, format=fmt, transcript_version=version,
        generated_by=user.username, file_path=out_path, sha256=file_hash,
    )
    db.add(record)
    db.commit()

    audit.log_event(db, user.username, "export_generated", "Evidence", evidence_id,
                     new_value={"format": fmt, "version": version, "sha256": file_hash})

    return FileResponse(out_path, filename=os.path.basename(out_path))
