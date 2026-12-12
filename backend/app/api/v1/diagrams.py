import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.rbac import require_permission, resolve_organization_id
from app.db.session import get_db
from app.models.diagram import DiagramVersion, NetworkDiagram
from app.models.user import User
from app.schemas.diagram import DiagramCreate, DiagramOut, DiagramUpdate, DiagramVersionOut
from app.services.audit import extract_client_ip, record_audit_log

router = APIRouter(prefix="/diagrams", tags=["Network Diagrams"])


def _get_diagram(db: Session, diagram_id: uuid.UUID, org_id: uuid.UUID) -> NetworkDiagram:
    diagram = db.scalar(
        select(NetworkDiagram).where(
            NetworkDiagram.id == diagram_id, NetworkDiagram.organization_id == org_id
        )
    )
    if not diagram:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Diagram not found")
    return diagram


@router.get("", response_model=list[DiagramOut])
def list_diagrams(
    diagram_type: str | None = None,
    branch_id: uuid.UUID | None = None,
    building_id: uuid.UUID | None = None,
    floor_id: uuid.UUID | None = None,
    department_id: uuid.UUID | None = None,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("diagrams:read")),
    db: Session = Depends(get_db),
):
    stmt = select(NetworkDiagram).where(NetworkDiagram.organization_id == org_id)
    if diagram_type:
        stmt = stmt.where(NetworkDiagram.diagram_type == diagram_type)
    if branch_id:
        stmt = stmt.where(NetworkDiagram.branch_id == branch_id)
    if building_id:
        stmt = stmt.where(NetworkDiagram.building_id == building_id)
    if floor_id:
        stmt = stmt.where(NetworkDiagram.floor_id == floor_id)
    if department_id:
        stmt = stmt.where(NetworkDiagram.department_id == department_id)
    return list(db.scalars(stmt.order_by(NetworkDiagram.updated_at.desc())).all())


@router.post("", response_model=DiagramOut, status_code=status.HTTP_201_CREATED)
def create_diagram(
    payload: DiagramCreate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("diagrams:write")),
    db: Session = Depends(get_db),
):
    diagram = NetworkDiagram(
        organization_id=org_id,
        created_by_id=current_user.id,
        current_version=1,
        last_autosaved_at=datetime.now(UTC),
        **payload.model_dump(),
    )
    db.add(diagram)
    db.flush()

    db.add(
        DiagramVersion(
            organization_id=org_id,
            diagram_id=diagram.id,
            version_number=1,
            change_note="Initial version",
            nodes_json=diagram.nodes_json,
            edges_json=diagram.edges_json,
            viewport_json=diagram.viewport_json,
            created_by_id=current_user.id,
        )
    )
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="diagram.created",
        resource_type="diagram",
        resource_id=diagram.id,
        summary=f"Created {diagram.diagram_type} diagram '{diagram.name}'",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(diagram)
    return diagram


@router.get("/{diagram_id}", response_model=DiagramOut)
def get_diagram(
    diagram_id: uuid.UUID,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("diagrams:read")),
    db: Session = Depends(get_db),
):
    return _get_diagram(db, diagram_id, org_id)


@router.patch("/{diagram_id}", response_model=DiagramOut)
def update_diagram(
    diagram_id: uuid.UUID,
    payload: DiagramUpdate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("diagrams:write")),
    db: Session = Depends(get_db),
):
    diagram = _get_diagram(db, diagram_id, org_id)
    data = payload.model_dump(exclude_unset=True, exclude={"autosave", "save_version", "change_note"})
    for field, value in data.items():
        setattr(diagram, field, value)

    now = datetime.now(UTC)
    if payload.autosave:
        diagram.last_autosaved_at = now

    if payload.save_version:
        next_ver = diagram.current_version + 1
        diagram.current_version = next_ver
        db.add(
            DiagramVersion(
                organization_id=org_id,
                diagram_id=diagram.id,
                version_number=next_ver,
                change_note=payload.change_note or f"Manual save v{next_ver}",
                nodes_json=diagram.nodes_json,
                edges_json=diagram.edges_json,
                viewport_json=diagram.viewport_json,
                created_by_id=current_user.id,
            )
        )
        record_audit_log(
            db,
            actor=current_user,
            organization_id=org_id,
            action="diagram.version_saved",
            resource_type="diagram",
            resource_id=diagram.id,
            summary=f"Saved diagram '{diagram.name}' v{next_ver}",
            ip_address=extract_client_ip(request),
        )
    elif not payload.autosave:
        record_audit_log(
            db,
            actor=current_user,
            organization_id=org_id,
            action="diagram.updated",
            resource_type="diagram",
            resource_id=diagram.id,
            summary=f"Updated diagram '{diagram.name}'",
            ip_address=extract_client_ip(request),
        )

    db.commit()
    db.refresh(diagram)
    return diagram


@router.delete("/{diagram_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_diagram(
    diagram_id: uuid.UUID,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("diagrams:write")),
    db: Session = Depends(get_db),
):
    diagram = _get_diagram(db, diagram_id, org_id)
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="diagram.deleted",
        resource_type="diagram",
        resource_id=diagram.id,
        summary=f"Deleted diagram '{diagram.name}'",
        ip_address=extract_client_ip(request),
    )
    db.delete(diagram)
    db.commit()


@router.get("/{diagram_id}/versions", response_model=list[DiagramVersionOut])
def list_diagram_versions(
    diagram_id: uuid.UUID,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("diagrams:read")),
    db: Session = Depends(get_db),
):
    _get_diagram(db, diagram_id, org_id)
    return list(
        db.scalars(
            select(DiagramVersion)
            .where(DiagramVersion.diagram_id == diagram_id, DiagramVersion.organization_id == org_id)
            .order_by(DiagramVersion.version_number.desc())
        ).all()
    )


@router.post("/{diagram_id}/versions/{version_number}/restore", response_model=DiagramOut)
def restore_diagram_version(
    diagram_id: uuid.UUID,
    version_number: int,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("diagrams:write")),
    db: Session = Depends(get_db),
):
    diagram = _get_diagram(db, diagram_id, org_id)
    target_version = db.scalar(
        select(DiagramVersion).where(
            DiagramVersion.diagram_id == diagram.id,
            DiagramVersion.organization_id == org_id,
            DiagramVersion.version_number == version_number,
        )
    )
    if not target_version:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Diagram version not found")

    next_ver = diagram.current_version + 1
    diagram.nodes_json = target_version.nodes_json
    diagram.edges_json = target_version.edges_json
    diagram.viewport_json = target_version.viewport_json
    diagram.current_version = next_ver
    diagram.last_autosaved_at = datetime.now(UTC)

    db.add(
        DiagramVersion(
            organization_id=org_id,
            diagram_id=diagram.id,
            version_number=next_ver,
            change_note=f"Restored from v{version_number}",
            nodes_json=target_version.nodes_json,
            edges_json=target_version.edges_json,
            viewport_json=target_version.viewport_json,
            created_by_id=current_user.id,
        )
    )
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="diagram.restored",
        resource_type="diagram",
        resource_id=diagram.id,
        summary=f"Restored diagram '{diagram.name}' to v{version_number} (saved as v{next_ver})",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(diagram)
    return diagram
