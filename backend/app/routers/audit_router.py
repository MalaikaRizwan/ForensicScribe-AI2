from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import models, security, audit
from ..database import get_db

router = APIRouter(prefix="/audit", tags=["audit"])


@router.get("")
def list_audit_events(entity_id: str = None, action_type: str = None, db: Session = Depends(get_db),
                       user: models.User = Depends(security.require_permission("read"))):
    q = db.query(models.AuditEvent)
    if entity_id:
        q = q.filter(models.AuditEvent.entity_id == entity_id)
    if action_type:
        q = q.filter(models.AuditEvent.action_type == action_type)
    events = q.order_by(models.AuditEvent.timestamp.desc()).limit(500).all()
    return [
        {"id": e.id, "timestamp": e.timestamp, "username": e.username, "action_type": e.action_type,
         "entity_type": e.entity_type, "entity_id": e.entity_id, "reason": e.reason,
         "old_value": e.old_value, "new_value": e.new_value}
        for e in events
    ]


@router.get("/verify-chain")
def verify_chain(db: Session = Depends(get_db),
                  user: models.User = Depends(security.require_permission("read"))):
    result = audit.verify_chain(db)
    result["note"] = ("This confirms audit entries have not been altered within this application's "
                       "database. It is not a legally-binding timestamp or digital signature.")
    return result
