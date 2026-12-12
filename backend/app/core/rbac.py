import uuid
from collections.abc import Iterable

import jwt
from fastapi import Depends, Header, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.security import decode_token
from app.db.session import get_db
from app.models.user import Role, User

bearer_scheme = HTTPBearer(auto_error=False)

ROLE_DEFINITIONS: dict[str, dict] = {
    "super_admin": {
        "display_name": "Super Admin",
        "description": "Platform-wide administrator managing all organizations, health, and global audits.",
        "permissions": [
            "*",
        ],
    },
    "org_admin": {
        "display_name": "Organization Admin",
        "description": "Manages organization infrastructure, branches, users, collectors, and approvals.",
        "permissions": [
            "org:read",
            "org:write",
            "hierarchy:read",
            "hierarchy:write",
            "users:read",
            "users:write",
            "roles:read",
            "devices:read",
            "devices:write",
            "diagrams:read",
            "diagrams:write",
            "configs:read",
            "configs:propose",
            "configs:approve",
            "discovery:run",
            "troubleshooting:run",
            "audit:read",
            "reports:read",
        ],
    },
    "network_engineer": {
        "display_name": "Network Engineer",
        "description": "Designs diagrams, manages devices/ports, runs discovery, backups, and troubleshooting.",
        "permissions": [
            "org:read",
            "hierarchy:read",
            "hierarchy:write",
            "devices:read",
            "devices:write",
            "diagrams:read",
            "diagrams:write",
            "configs:read",
            "configs:propose",
            "discovery:run",
            "troubleshooting:run",
            "audit:read",
            "reports:read",
        ],
    },
    "it_support": {
        "display_name": "IT Support Engineer",
        "description": "Monitors devices, views diagrams, performs permitted troubleshooting, handles incidents.",
        "permissions": [
            "org:read",
            "hierarchy:read",
            "devices:read",
            "diagrams:read",
            "troubleshooting:run",
            "reports:read",
        ],
    },
    "read_only": {
        "display_name": "Read-Only User",
        "description": "Views authorized diagrams, device inventory, dashboards, and permitted reports.",
        "permissions": [
            "org:read",
            "hierarchy:read",
            "devices:read",
            "diagrams:read",
            "reports:read",
        ],
    },
}


def ensure_default_roles(db: Session) -> dict[str, Role]:
    """Ensure the five canonical RBAC roles exist in the database."""
    existing = {role.name: role for role in db.scalars(select(Role)).all()}
    created_any = False
    for name, meta in ROLE_DEFINITIONS.items():
        if name not in existing:
            role = Role(
                name=name,
                display_name=meta["display_name"],
                description=meta["description"],
                permissions=meta["permissions"],
                is_system=True,
            )
            db.add(role)
            existing[name] = role
            created_any = True
    if created_any:
        db.flush()
    return existing


def user_has_permission(user: User, permission: str) -> bool:
    if not user.role:
        return False
    perms = user.role.permissions or []
    return "*" in perms or permission in perms


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    if not credentials or not credentials.credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials were not provided",
        )
    try:
        payload = decode_token(credentials.credentials, expected_type="access")
        user_id = uuid.UUID(payload["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired access token",
        ) from exc

    user = db.scalar(select(User).options(joinedload(User.role)).where(User.id == user_id))
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account is inactive or missing",
        )
    return user


def require_permission(permission: str):
    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if not user_has_permission(current_user, permission):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Missing required permission: {permission}",
            )
        return current_user

    return _checker


def require_roles(allowed_roles: Iterable[str]):
    allowed = set(allowed_roles)

    def _checker(current_user: User = Depends(get_current_user)) -> User:
        if not current_user.role or current_user.role.name not in allowed:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Insufficient role privileges",
            )
        return current_user

    return _checker


def resolve_organization_id(
    current_user: User = Depends(get_current_user),
    x_organization_id: str | None = Header(default=None),
) -> uuid.UUID:
    """Enforce tenant isolation while letting Super Admin inspect a specific org via header."""
    if current_user.role and current_user.role.name == "super_admin" and x_organization_id:
        try:
            return uuid.UUID(x_organization_id)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid X-Organization-Id header",
            ) from exc

    if not current_user.organization_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No organization context associated with this account",
        )
    return current_user.organization_id
