"""
Append-only audit log with a simple hash chain for tamper-evidence.

IMPORTANT (honesty note): this hash chain proves that audit entries in this
application's database have not been silently altered or removed *after the
fact, within this system*. It is NOT a legally-binding timestamp and it is NOT
a digital-signature / non-repudiation system. Say so wherever this is surfaced
in the UI or reports.
"""
import hashlib
import json
from sqlalchemy.orm import Session
from sqlalchemy import desc

from . import models


def _canonical(entry: dict) -> str:
    return json.dumps(entry, sort_keys=True, default=str)


def log_event(
    db: Session,
    username: str,
    action_type: str,
    entity_type: str,
    entity_id: str | None = None,
    old_value=None,
    new_value=None,
    reason: str | None = None,
) -> models.AuditEvent:
    last = db.query(models.AuditEvent).order_by(desc(models.AuditEvent.timestamp)).first()
    prev_hash = last.entry_hash if last else None

    event = models.AuditEvent(
        username=username,
        action_type=action_type,
        entity_type=entity_type,
        entity_id=entity_id,
        old_value=json.dumps(old_value, default=str) if old_value is not None else None,
        new_value=json.dumps(new_value, default=str) if new_value is not None else None,
        reason=reason,
        prev_hash=prev_hash,
    )
    # Hash is computed over the canonical content + previous entry's hash.
    payload = {
        "username": username,
        "action_type": action_type,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "old_value": event.old_value,
        "new_value": event.new_value,
        "reason": reason,
        "prev_hash": prev_hash,
    }
    event.entry_hash = hashlib.sha256(_canonical(payload).encode("utf-8")).hexdigest()

    db.add(event)
    db.commit()
    db.refresh(event)
    return event


def verify_chain(db: Session) -> dict:
    """Walk the full audit chain in order and verify no entry was tampered with."""
    events = db.query(models.AuditEvent).order_by(models.AuditEvent.timestamp).all()
    prev_hash = None
    for e in events:
        payload = {
            "username": e.username,
            "action_type": e.action_type,
            "entity_type": e.entity_type,
            "entity_id": e.entity_id,
            "old_value": e.old_value,
            "new_value": e.new_value,
            "reason": e.reason,
            "prev_hash": prev_hash,
        }
        expected_hash = hashlib.sha256(_canonical(payload).encode("utf-8")).hexdigest()
        if e.prev_hash != prev_hash or e.entry_hash != expected_hash:
            return {
                "valid": False,
                "broken_at_event_id": e.id,
                "checked_entries": len(events),
            }
        prev_hash = e.entry_hash
    return {"valid": True, "broken_at_event_id": None, "checked_entries": len(events)}
