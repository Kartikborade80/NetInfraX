from fastapi import APIRouter

from app.api.v1 import (
    ai_twin_reports,
    alerts_incidents,
    assets,
    auth,
    backups_changes,
    collectors,
    dashboard,
    devices,
    diagrams,
    discovery,
    hierarchy,
    ipam,
    monitoring,
    organizations,
    racks,
    ssh,
    troubleshooting,
    users,
    vlans,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(organizations.router)
api_router.include_router(hierarchy.router)
api_router.include_router(users.router)
api_router.include_router(devices.router)
api_router.include_router(diagrams.router)
api_router.include_router(racks.router)
api_router.include_router(assets.router)
api_router.include_router(ipam.router)
api_router.include_router(vlans.router)
api_router.include_router(collectors.router)
api_router.include_router(discovery.router)
api_router.include_router(troubleshooting.router)
api_router.include_router(ssh.router)
api_router.include_router(monitoring.router)
api_router.include_router(alerts_incidents.router)
api_router.include_router(backups_changes.router)
api_router.include_router(ai_twin_reports.router)
api_router.include_router(dashboard.router)
