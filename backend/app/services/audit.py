import uuid

from fastapi import Request
from sqlalchemy.orm import Session

from app.models.user import AuditLog, User


def extract_client_ip(request: Request | None) -> str | None:
    if not request:
        return None
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else None


def record_audit_log(
    db: Session,
    *,
    action: str,
    resource_type: str,
    summary: str,
    actor: User | None = None,
    actor_email: str | None = None,
    organization_id: uuid.UUID | None = None,
    resource_id: str | uuid.UUID | None = None,
    details: dict | None = None,
    ip_address: str | None = None,
) -> AuditLog:
    """Persist an immutable audit log entry inside the current DB transaction."""
    entry = AuditLog(
        organization_id=organization_id or (actor.organization_id if actor else None),
        user_id=actor.id if actor else None,
        actor_email=actor.email if actor else (actor_email or "system"),
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        summary=summary,
        details_json=details or {},
        ip_address=ip_address,
    )
    db.add(entry)
    return entry
