from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from typing import List, Optional

from .. import models, schemas, security, audit
from ..database import get_db

router = APIRouter(prefix="/cases", tags=["cases"])


@router.post("", response_model=schemas.CaseOut)
def create_case(payload: schemas.CaseCreate, db: Session = Depends(get_db),
                 user: models.User = Depends(security.require_permission("write"))):
    case = models.Case(**payload.dict())
    db.add(case)
    db.commit()
    db.refresh(case)
    audit.log_event(db, user.username, "case_created", "Case", case.id, new_value=payload.dict())
    return case


@router.get("", response_model=List[schemas.CaseOut])
def list_cases(q: Optional[str] = None, status_filter: Optional[str] = None,
               db: Session = Depends(get_db),
               user: models.User = Depends(security.require_permission("read"))):
    query = db.query(models.Case)
    if q:
        query = query.filter(models.Case.title.ilike(f"%{q}%"))
    if status_filter:
        query = query.filter(models.Case.status == status_filter)
    return query.order_by(models.Case.created_at.desc()).all()


@router.get("/{case_id}", response_model=schemas.CaseOut)
def get_case(case_id: str, db: Session = Depends(get_db),
             user: models.User = Depends(security.require_permission("read"))):
    case = db.query(models.Case).filter(models.Case.id == case_id).first()
    if not case:
        from fastapi import HTTPException
        raise HTTPException(404, "case not found")
    return case
