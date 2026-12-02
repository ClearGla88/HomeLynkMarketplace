"""Audit trail helper."""

from __future__ import annotations

from sqlalchemy.orm import Session

from models import AuditLog, User


def record(
    db: Session,
    actor: User | None,
    action: str,
    target_type: str,
    target_id: int | None = None,
    **details,
) -> AuditLog:
    entry = AuditLog(
        actor_id=actor.id if actor else None,
        action=action,
        target_type=target_type,
        target_id=target_id,
        details={k: v for k, v in details.items() if v is not None},
    )
    db.add(entry)
    return entry
