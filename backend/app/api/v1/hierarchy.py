import uuid

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.rbac import require_permission, resolve_organization_id
from app.db.session import get_db
from app.models.device import Device
from app.models.organization import Branch, Building, Department, Floor
from app.models.user import User
from app.schemas.hierarchy import (
    BranchCreate,
    BranchOut,
    BranchUpdate,
    BuildingCreate,
    BuildingOut,
    BuildingUpdate,
    DepartmentCreate,
    DepartmentOut,
    DepartmentUpdate,
    FloorCreate,
    FloorOut,
    FloorUpdate,
)
from app.services.audit import extract_client_ip, record_audit_log

router = APIRouter(prefix="/hierarchy", tags=["Organization Hierarchy"])


def _get_org_entity(db: Session, model, entity_id: uuid.UUID, org_id: uuid.UUID, label: str):
    row = db.scalar(select(model).where(model.id == entity_id, model.organization_id == org_id))
    if not row:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"{label} not found")
    return row


@router.get("/branches", response_model=list[BranchOut])
def list_branches(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("hierarchy:read")),
    db: Session = Depends(get_db),
):
    return list(
        db.scalars(select(Branch).where(Branch.organization_id == org_id).order_by(Branch.name)).all()
    )


@router.post("/branches", response_model=BranchOut, status_code=status.HTTP_201_CREATED)
def create_branch(
    payload: BranchCreate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("hierarchy:write")),
    db: Session = Depends(get_db),
):
    branch = Branch(organization_id=org_id, **payload.model_dump())
    db.add(branch)
    db.flush()
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="branch.created",
        resource_type="branch",
        resource_id=branch.id,
        summary=f"Created branch {branch.name} ({branch.code})",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(branch)
    return branch


@router.patch("/branches/{branch_id}", response_model=BranchOut)
def update_branch(
    branch_id: uuid.UUID,
    payload: BranchUpdate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("hierarchy:write")),
    db: Session = Depends(get_db),
):
    branch = _get_org_entity(db, Branch, branch_id, org_id, "Branch")
    for field, value in payload.model_dump(exclude_unset=True).items():
        setattr(branch, field, value)
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="branch.updated",
        resource_type="branch",
        resource_id=branch.id,
        summary=f"Updated branch {branch.name}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(branch)
    return branch


@router.delete("/branches/{branch_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_branch(
    branch_id: uuid.UUID,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("hierarchy:write")),
    db: Session = Depends(get_db),
):
    branch = _get_org_entity(db, Branch, branch_id, org_id, "Branch")
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="branch.deleted",
        resource_type="branch",
        resource_id=branch.id,
        summary=f"Deleted branch {branch.name}",
        ip_address=extract_client_ip(request),
    )
    db.delete(branch)
    db.commit()


@router.get("/buildings", response_model=list[BuildingOut])
def list_buildings(
    branch_id: uuid.UUID | None = None,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("hierarchy:read")),
    db: Session = Depends(get_db),
):
    stmt = select(Building).where(Building.organization_id == org_id)
    if branch_id:
        stmt = stmt.where(Building.branch_id == branch_id)
    return list(db.scalars(stmt.order_by(Building.name)).all())


@router.post("/buildings", response_model=BuildingOut, status_code=status.HTTP_201_CREATED)
def create_building(
    payload: BuildingCreate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("hierarchy:write")),
    db: Session = Depends(get_db),
):
    _get_org_entity(db, Branch, payload.branch_id, org_id, "Branch")
    building = Building(organization_id=org_id, **payload.model_dump())
    db.add(building)
    db.flush()
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="building.created",
        resource_type="building",
        resource_id=building.id,
        summary=f"Created building {building.name} ({building.code})",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(building)
    return building


@router.patch("/buildings/{building_id}", response_model=BuildingOut)
def update_building(
    building_id: uuid.UUID,
    payload: BuildingUpdate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("hierarchy:write")),
    db: Session = Depends(get_db),
):
    building = _get_org_entity(db, Building, building_id, org_id, "Building")
    data = payload.model_dump(exclude_unset=True)
    if "branch_id" in data and data["branch_id"]:
        _get_org_entity(db, Branch, data["branch_id"], org_id, "Branch")
    for field, value in data.items():
        setattr(building, field, value)
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="building.updated",
        resource_type="building",
        resource_id=building.id,
        summary=f"Updated building {building.name}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(building)
    return building


@router.delete("/buildings/{building_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_building(
    building_id: uuid.UUID,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("hierarchy:write")),
    db: Session = Depends(get_db),
):
    building = _get_org_entity(db, Building, building_id, org_id, "Building")
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="building.deleted",
        resource_type="building",
        resource_id=building.id,
        summary=f"Deleted building {building.name}",
        ip_address=extract_client_ip(request),
    )
    db.delete(building)
    db.commit()


@router.get("/floors", response_model=list[FloorOut])
def list_floors(
    building_id: uuid.UUID | None = None,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("hierarchy:read")),
    db: Session = Depends(get_db),
):
    stmt = select(Floor).where(Floor.organization_id == org_id)
    if building_id:
        stmt = stmt.where(Floor.building_id == building_id)
    return list(db.scalars(stmt.order_by(Floor.floor_number, Floor.name)).all())


@router.post("/floors", response_model=FloorOut, status_code=status.HTTP_201_CREATED)
def create_floor(
    payload: FloorCreate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("hierarchy:write")),
    db: Session = Depends(get_db),
):
    _get_org_entity(db, Building, payload.building_id, org_id, "Building")
    floor = Floor(organization_id=org_id, **payload.model_dump())
    db.add(floor)
    db.flush()
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="floor.created",
        resource_type="floor",
        resource_id=floor.id,
        summary=f"Created floor {floor.name}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(floor)
    return floor


@router.patch("/floors/{floor_id}", response_model=FloorOut)
def update_floor(
    floor_id: uuid.UUID,
    payload: FloorUpdate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("hierarchy:write")),
    db: Session = Depends(get_db),
):
    floor = _get_org_entity(db, Floor, floor_id, org_id, "Floor")
    data = payload.model_dump(exclude_unset=True)
    if "building_id" in data and data["building_id"]:
        _get_org_entity(db, Building, data["building_id"], org_id, "Building")
    for field, value in data.items():
        setattr(floor, field, value)
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="floor.updated",
        resource_type="floor",
        resource_id=floor.id,
        summary=f"Updated floor {floor.name}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(floor)
    return floor


@router.delete("/floors/{floor_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_floor(
    floor_id: uuid.UUID,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("hierarchy:write")),
    db: Session = Depends(get_db),
):
    floor = _get_org_entity(db, Floor, floor_id, org_id, "Floor")
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="floor.deleted",
        resource_type="floor",
        resource_id=floor.id,
        summary=f"Deleted floor {floor.name}",
        ip_address=extract_client_ip(request),
    )
    db.delete(floor)
    db.commit()


@router.get("/departments", response_model=list[DepartmentOut])
def list_departments(
    branch_id: uuid.UUID | None = None,
    building_id: uuid.UUID | None = None,
    floor_id: uuid.UUID | None = None,
    location_type: str | None = None,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("hierarchy:read")),
    db: Session = Depends(get_db),
):
    stmt = select(Department).where(Department.organization_id == org_id)
    if branch_id:
        stmt = stmt.where(Department.branch_id == branch_id)
    if building_id:
        stmt = stmt.where(Department.building_id == building_id)
    if floor_id:
        stmt = stmt.where(Department.floor_id == floor_id)
    if location_type:
        stmt = stmt.where(Department.location_type == location_type)
    return list(db.scalars(stmt.order_by(Department.name)).all())


@router.post("/departments", response_model=DepartmentOut, status_code=status.HTTP_201_CREATED)
def create_department(
    payload: DepartmentCreate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("hierarchy:write")),
    db: Session = Depends(get_db),
):
    if payload.branch_id:
        _get_org_entity(db, Branch, payload.branch_id, org_id, "Branch")
    if payload.building_id:
        _get_org_entity(db, Building, payload.building_id, org_id, "Building")
    if payload.floor_id:
        _get_org_entity(db, Floor, payload.floor_id, org_id, "Floor")

    dept = Department(organization_id=org_id, **payload.model_dump())
    db.add(dept)
    db.flush()
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="department.created",
        resource_type="department",
        resource_id=dept.id,
        summary=f"Created {dept.location_type} {dept.name} ({dept.code})",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(dept)
    return dept


@router.patch("/departments/{department_id}", response_model=DepartmentOut)
def update_department(
    department_id: uuid.UUID,
    payload: DepartmentUpdate,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("hierarchy:write")),
    db: Session = Depends(get_db),
):
    dept = _get_org_entity(db, Department, department_id, org_id, "Department")
    data = payload.model_dump(exclude_unset=True)
    if data.get("branch_id"):
        _get_org_entity(db, Branch, data["branch_id"], org_id, "Branch")
    if data.get("building_id"):
        _get_org_entity(db, Building, data["building_id"], org_id, "Building")
    if data.get("floor_id"):
        _get_org_entity(db, Floor, data["floor_id"], org_id, "Floor")
    for field, value in data.items():
        setattr(dept, field, value)
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="department.updated",
        resource_type="department",
        resource_id=dept.id,
        summary=f"Updated {dept.location_type} {dept.name}",
        ip_address=extract_client_ip(request),
    )
    db.commit()
    db.refresh(dept)
    return dept


@router.delete("/departments/{department_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_department(
    department_id: uuid.UUID,
    request: Request,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    current_user: User = Depends(require_permission("hierarchy:write")),
    db: Session = Depends(get_db),
):
    dept = _get_org_entity(db, Department, department_id, org_id, "Department")
    record_audit_log(
        db,
        actor=current_user,
        organization_id=org_id,
        action="department.deleted",
        resource_type="department",
        resource_id=dept.id,
        summary=f"Deleted {dept.location_type} {dept.name}",
        ip_address=extract_client_ip(request),
    )
    db.delete(dept)
    db.commit()


@router.get("/tree")
def get_hierarchy_tree(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("hierarchy:read")),
    db: Session = Depends(get_db),
):
    branches = list(db.scalars(select(Branch).where(Branch.organization_id == org_id).order_by(Branch.name)).all())
    buildings = list(db.scalars(select(Building).where(Building.organization_id == org_id).order_by(Building.name)).all())
    floors = list(db.scalars(select(Floor).where(Floor.organization_id == org_id).order_by(Floor.floor_number)).all())
    departments = list(db.scalars(select(Department).where(Department.organization_id == org_id).order_by(Department.name)).all())

    device_counts = dict(
        db.execute(
            select(Device.branch_id, func.count(Device.id))
            .where(Device.organization_id == org_id)
            .group_by(Device.branch_id)
        ).all()
    )

    tree = []
    for branch in branches:
        b_buildings = []
        for bld in [item for item in buildings if item.branch_id == branch.id]:
            b_floors = []
            for fl in [item for item in floors if item.building_id == bld.id]:
                fl_depts = [
                    {
                        "id": str(d.id),
                        "name": d.name,
                        "code": d.code,
                        "location_type": d.location_type,
                    }
                    for d in departments
                    if d.floor_id == fl.id
                ]
                b_floors.append(
                    {
                        "id": str(fl.id),
                        "floor_number": fl.floor_number,
                        "name": fl.name,
                        "departments": fl_depts,
                    }
                )
            b_buildings.append(
                {
                    "id": str(bld.id),
                    "name": bld.name,
                    "code": bld.code,
                    "floors": b_floors,
                }
            )
        tree.append(
            {
                "id": str(branch.id),
                "name": branch.name,
                "code": branch.code,
                "city": branch.city,
                "device_count": device_counts.get(branch.id, 0),
                "buildings": b_buildings,
            }
        )
    return {"branches": tree}
