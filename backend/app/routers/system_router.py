import os
import shutil
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text

from .. import models, security, pipeline
from ..database import get_db

router = APIRouter(prefix="/system", tags=["system"])


@router.get("/readiness")
def readiness(db: Session = Depends(get_db),
              user: models.User = Depends(security.require_permission("read"))):
    checks = {}

    checks["ffmpeg"] = pipeline.check_ffmpeg_available()

    try:
        db.execute(text("SELECT 1"))
        checks["database"] = True
    except Exception:
        checks["database"] = False

    storage_dir = os.environ.get("EVIDENCE_STORAGE_DIR", "./storage/evidence")
    os.makedirs(storage_dir, exist_ok=True)
    total, used, free = shutil.disk_usage(storage_dir)
    checks["storage_writable"] = os.access(storage_dir, os.W_OK)
    checks["free_disk_gb"] = round(free / (1024 ** 3), 1)

    try:
        import torch
        checks["cuda_available"] = torch.cuda.is_available()
        checks["gpu_name"] = torch.cuda.get_device_name(0) if torch.cuda.is_available() else None
    except ImportError:
        checks["cuda_available"] = False
        checks["gpu_name"] = None
        checks["torch_installed"] = False

    try:
        import faster_whisper  # noqa: F401
        checks["faster_whisper_installed"] = True
    except ImportError:
        checks["faster_whisper_installed"] = False

    try:
        import pyannote.audio  # noqa: F401
        checks["pyannote_installed"] = True
    except ImportError:
        checks["pyannote_installed"] = False

    checks["hf_token_configured"] = bool(os.environ.get("HF_TOKEN"))  # never expose the value itself

    return checks
