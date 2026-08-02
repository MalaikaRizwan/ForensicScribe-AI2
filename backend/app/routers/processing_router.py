import os
import datetime as dt
from fastapi import APIRouter, Depends, BackgroundTasks, HTTPException
from sqlalchemy.orm import Session

from .. import models, schemas, security, audit, pipeline, hashing
from ..database import get_db, SessionLocal

router = APIRouter(prefix="/processing", tags=["processing"])

WORKING_DIR = os.environ.get("EVIDENCE_WORKING_DIR", "./storage/working")


def _run_pipeline_job(job_id: str, evidence_id: str, settings: dict, username: str):
    """Runs in the background. Uses its own DB session since the request's session
    is closed by the time this executes."""
    db: Session = SessionLocal()
    try:
        job = db.query(models.ProcessingJob).filter(models.ProcessingJob.id == job_id).first()
        evidence = db.query(models.Evidence).filter(models.Evidence.id == evidence_id).first()
        if not job or not evidence:
            return

        def set_stage(stage, status="processing"):
            job.progress_stage = stage
            job.status = status
            db.commit()

        job.started_at = dt.datetime.utcnow()
        set_stage("inspecting_media")

        os.makedirs(WORKING_DIR, exist_ok=True)
        working_path = os.path.join(WORKING_DIR, f"{evidence.id}.wav")

        set_stage("extracting_audio")
        pipeline.extract_normalized_audio(evidence.storage_path, working_path)

        set_stage("hashing")
        evidence.sha256_working_copy = hashing.sha256_file(working_path)
        evidence.working_copy_path = working_path
        db.commit()

        set_stage("transcribing")
        whisper_segments, lang_info = pipeline.run_transcription(
            working_path,
            model_size=settings.get("model_size", "large-v3"),
            language=settings.get("language", "auto"),
            device=settings.get("device", "cpu") if settings.get("device") != "auto" else "cpu",
            compute_type="int8",
        )

        set_stage("diarizing")
        diar_segments = []
        diarization_available = True
        try:
            diar_segments = pipeline.run_diarization(
                working_path,
                hf_token=os.environ.get("HF_TOKEN"),
                num_speakers=settings.get("num_speakers"),
                min_speakers=settings.get("min_speakers"),
                max_speakers=settings.get("max_speakers"),
            )
        except pipeline.PipelineDependencyError as e:
            diarization_available = False
            job.error_message = f"Diarization unavailable, transcription-only mode used: {e}"
            db.commit()

        set_stage("aligning")
        aligned = pipeline.align(diar_segments, whisper_segments)

        # Persist speakers
        label_to_speaker = {}
        for seg in aligned:
            lbl = seg["speaker_label"] if diarization_available else "Unseparated"
            if lbl not in label_to_speaker:
                sp = models.Speaker(evidence_id=evidence.id, label=lbl, raw_label=lbl)
                db.add(sp)
                db.flush()
                label_to_speaker[lbl] = sp
            speaker = label_to_speaker[lbl]
            speaker.total_speaking_seconds = (speaker.total_speaking_seconds or 0) + (seg["end"] - seg["start"])
            speaker.turn_count = (speaker.turn_count or 0) + 1

        set_stage("saving_results")
        for idx, seg in enumerate(aligned):
            lbl = seg["speaker_label"] if diarization_available else "Unseparated"
            db.add(models.TranscriptSegment(
                evidence_id=evidence.id,
                speaker_id=label_to_speaker[lbl].id,
                start_time=seg["start"], end_time=seg["end"],
                text=seg["text"], original_ai_text=seg["text"],
                language=lang_info.get("detected_language"),
                confidence=seg.get("confidence"),
                order_index=idx,
            ))

        job.model_versions_json = {
            "whisper_model": settings.get("model_size", "large-v3"),
            "diarization_model": "pyannote/speaker-diarization-3.1" if diarization_available else "unavailable",
            "detected_language": lang_info.get("detected_language"),
        }
        job.completed_at = dt.datetime.utcnow()
        evidence.processing_status = "completed"
        set_stage("completed", status="completed")

        audit.log_event(db, username, "processing_completed", "Evidence", evidence.id,
                         new_value=job.model_versions_json)

    except Exception as e:  # noqa: broad-except -- must not crash the background worker silently
        job = db.query(models.ProcessingJob).filter(models.ProcessingJob.id == job_id).first()
        if job:
            job.status = "failed"
            job.error_message = str(e)[:1000]
            job.completed_at = dt.datetime.utcnow()
            db.commit()
        evidence = db.query(models.Evidence).filter(models.Evidence.id == evidence_id).first()
        if evidence:
            evidence.processing_status = "failed"
            db.commit()
        audit.log_event(db, username, "processing_failed", "Evidence", evidence_id, reason=str(e)[:500])
    finally:
        db.close()


@router.post("/{evidence_id}/start")
def start_processing(evidence_id: str, settings: schemas.ProcessingSettings,
                      background_tasks: BackgroundTasks, db: Session = Depends(get_db),
                      user: models.User = Depends(security.require_permission("write"))):
    evidence = db.query(models.Evidence).filter(models.Evidence.id == evidence_id).first()
    if not evidence:
        raise HTTPException(404, "evidence not found")

    job = models.ProcessingJob(evidence_id=evidence_id, status="queued",
                                settings_json=settings.dict())
    db.add(job)
    evidence.processing_status = "queued"
    db.commit()
    db.refresh(job)

    audit.log_event(db, user.username, "processing_started", "Evidence", evidence_id,
                     new_value=settings.dict())

    background_tasks.add_task(_run_pipeline_job, job.id, evidence_id, settings.dict(), user.username)
    return {"job_id": job.id, "status": job.status}


@router.get("/{job_id}/status")
def job_status(job_id: str, db: Session = Depends(get_db),
               user: models.User = Depends(security.require_permission("read"))):
    job = db.query(models.ProcessingJob).filter(models.ProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(404, "job not found")
    return {
        "id": job.id, "status": job.status, "progress_stage": job.progress_stage,
        "error_message": job.error_message, "model_versions": job.model_versions_json,
        "started_at": job.started_at, "completed_at": job.completed_at,
    }


@router.post("/{job_id}/retry")
def retry_job(job_id: str, background_tasks: BackgroundTasks, db: Session = Depends(get_db),
              user: models.User = Depends(security.require_permission("write"))):
    job = db.query(models.ProcessingJob).filter(models.ProcessingJob.id == job_id).first()
    if not job:
        raise HTTPException(404, "job not found")
    job.status = "queued"
    job.error_message = None
    db.commit()
    background_tasks.add_task(_run_pipeline_job, job.id, job.evidence_id, job.settings_json, user.username)
    return {"job_id": job.id, "status": "queued"}
