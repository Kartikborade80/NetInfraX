import asyncio
import uuid
from datetime import UTC, datetime, timedelta

import jwt
from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.v1.collectors import authenticate_collector
from app.core.rbac import require_permission, resolve_organization_id
from app.core.security import decode_token
from app.db.session import SessionLocal, get_db
from app.models.device import Device
from app.models.monitoring_config import MetricSnapshot
from app.models.operations import NetworkCollector
from app.models.organization import Organization
from app.models.user import User
from app.schemas.monitoring_config import MetricIngestBatch, MetricSnapshotOut
from app.services.alert_engine import evaluate_metric_sample

router = APIRouter(tags=["Real-Time Network Monitoring"])


class MonitoringBroadcaster:
    def __init__(self) -> None:
        self._connections: dict[str, set[WebSocket]] = {}

    async def connect(self, org_id: str, ws: WebSocket) -> None:
        await ws.accept()
        self._connections.setdefault(org_id, set()).add(ws)

    def disconnect(self, org_id: str, ws: WebSocket) -> None:
        if org_id in self._connections:
            self._connections[org_id].discard(ws)

    async def broadcast(self, org_id: str, payload: dict) -> None:
        peers = list(self._connections.get(org_id, set()))
        for ws in peers:
            try:
                await ws.send_json(payload)
            except Exception:
                self.disconnect(org_id, ws)


broadcaster = MonitoringBroadcaster()


@router.post("/collectors/agent/metrics")
async def ingest_collector_metrics(
    payload: MetricIngestBatch,
    collector: NetworkCollector = Depends(authenticate_collector),
    db: Session = Depends(get_db),
):
    ingested = 0
    alerts_triggered = 0
    updates = []

    for item in payload.metrics:
        device = db.scalar(
            select(Device).where(
                Device.id == item.device_id,
                Device.organization_id == collector.organization_id,
            )
        )
        if not device:
            continue

        if device.status != "maintenance":
            device.status = item.status
        device.uptime_seconds = item.uptime_seconds

        snap = MetricSnapshot(
            organization_id=collector.organization_id,
            device_id=device.id,
            collector_id=collector.id,
            status=device.status,
            cpu_percent=item.cpu_percent,
            memory_percent=item.memory_percent,
            bandwidth_in_bps=item.bandwidth_in_bps,
            bandwidth_out_bps=item.bandwidth_out_bps,
            latency_ms=item.latency_ms,
            packet_loss_percent=item.packet_loss_percent,
            temperature_c=item.temperature_c,
            interface_errors=item.interface_errors,
            uptime_seconds=item.uptime_seconds,
            is_demo=collector.is_demo,
        )
        db.add(snap)
        db.flush()

        alerts = evaluate_metric_sample(
            db,
            org_id=collector.organization_id,
            device=device,
            sample=snap,
            collector_id=collector.id,
        )
        ingested += 1
        alerts_triggered += len(alerts)
        updates.append(
            {
                "device_id": str(device.id),
                "device_name": device.name,
                "status": device.status,
                "cpu_percent": snap.cpu_percent,
                "memory_percent": snap.memory_percent,
                "latency_ms": snap.latency_ms,
                "bandwidth_in_bps": snap.bandwidth_in_bps,
                "bandwidth_out_bps": snap.bandwidth_out_bps,
            }
        )

    db.commit()
    if updates:
        await broadcaster.broadcast(
            str(collector.organization_id),
            {"type": "metrics_update", "devices": updates, "alerts_triggered": alerts_triggered},
        )
    return {"ingested": ingested, "alerts_triggered": alerts_triggered}


@router.post("/monitoring/lab/sample")
async def record_isolated_lab_telemetry(
    payload: MetricIngestBatch,
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:write")),
    db: Session = Depends(get_db),
):
    org = db.get(Organization, org_id)
    if not org or org.environment_mode != "lab":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Synthetic telemetry samples are strictly restricted to Isolated Lab workspaces",
        )
    ingested = 0
    alerts_triggered = 0
    for item in payload.metrics:
        device = db.scalar(select(Device).where(Device.id == item.device_id, Device.organization_id == org_id))
        if not device:
            continue
        if device.status != "maintenance":
            device.status = item.status
        device.uptime_seconds = item.uptime_seconds
        snap = MetricSnapshot(
            organization_id=org_id,
            device_id=device.id,
            status=device.status,
            cpu_percent=item.cpu_percent,
            memory_percent=item.memory_percent,
            bandwidth_in_bps=item.bandwidth_in_bps,
            bandwidth_out_bps=item.bandwidth_out_bps,
            latency_ms=item.latency_ms,
            packet_loss_percent=item.packet_loss_percent,
            temperature_c=item.temperature_c,
            interface_errors=item.interface_errors,
            uptime_seconds=item.uptime_seconds,
            is_demo=True,
        )
        db.add(snap)
        db.flush()
        alerts_triggered += len(
            evaluate_metric_sample(db, org_id=org_id, device=device, sample=snap)
        )
        ingested += 1
    db.commit()
    return {"ingested": ingested, "alerts_triggered": alerts_triggered}


@router.get("/monitoring/overview")
def get_monitoring_overview(
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    devices = list(db.scalars(select(Device).where(Device.organization_id == org_id).order_by(Device.name)).all())
    collectors = list(db.scalars(select(NetworkCollector).where(NetworkCollector.organization_id == org_id)).all())

    recent_snaps = list(
        db.scalars(
            select(MetricSnapshot)
            .where(MetricSnapshot.organization_id == org_id)
            .order_by(MetricSnapshot.recorded_at.desc())
            .limit(400)
        ).all()
    )
    latest_by_device: dict[uuid.UUID, MetricSnapshot] = {}
    for snap in recent_snaps:
        if snap.device_id not in latest_by_device:
            latest_by_device[snap.device_id] = snap

    device_rows = []
    for d in devices:
        snap = latest_by_device.get(d.id)
        device_rows.append(
            {
                "id": str(d.id),
                "name": d.name,
                "device_type": d.device_type,
                "management_ip": d.management_ip,
                "status": d.status,
                "uptime_seconds": d.uptime_seconds,
                "is_demo": d.is_demo,
                "cpu_percent": snap.cpu_percent if snap else None,
                "memory_percent": snap.memory_percent if snap else None,
                "latency_ms": snap.latency_ms if snap else None,
                "packet_loss_percent": snap.packet_loss_percent if snap else None,
                "bandwidth_in_bps": snap.bandwidth_in_bps if snap else 0,
                "bandwidth_out_bps": snap.bandwidth_out_bps if snap else 0,
                "temperature_c": snap.temperature_c if snap else None,
                "interface_errors": snap.interface_errors if snap else 0,
                "last_sample_at": snap.recorded_at if snap else None,
            }
        )

    online = sum(1 for d in devices if d.status == "online")
    monitored = sum(1 for d in devices if d.status in ("online", "offline", "warning"))
    availability = round((online / monitored) * 100.0, 2) if monitored > 0 else 0.0

    return {
        "availability_percent": availability,
        "total_devices": len(devices),
        "online_devices": online,
        "offline_devices": sum(1 for d in devices if d.status == "offline"),
        "warning_devices": sum(1 for d in devices if d.status == "warning"),
        "maintenance_devices": sum(1 for d in devices if d.status == "maintenance"),
        "collectors": [
            {
                "id": str(c.id),
                "name": c.name,
                "status": c.status,
                "last_heartbeat_at": c.last_heartbeat_at,
                "queued_offline_events": c.queued_offline_events,
            }
            for c in collectors
        ],
        "devices": device_rows,
    }


@router.get("/monitoring/devices/{device_id}/history", response_model=list[MetricSnapshotOut])
def get_device_monitoring_history(
    device_id: uuid.UUID,
    window: str = "daily",
    org_id: uuid.UUID = Depends(resolve_organization_id),
    _: User = Depends(require_permission("devices:read")),
    db: Session = Depends(get_db),
):
    delta_map = {
        "daily": timedelta(days=1),
        "weekly": timedelta(days=7),
        "monthly": timedelta(days=30),
    }
    delta = delta_map.get(window, timedelta(days=1))
    cutoff = datetime.now(UTC) - delta

    return list(
        db.scalars(
            select(MetricSnapshot)
            .where(
                MetricSnapshot.organization_id == org_id,
                MetricSnapshot.device_id == device_id,
                MetricSnapshot.recorded_at >= cutoff,
            )
            .order_by(MetricSnapshot.recorded_at.asc())
            .limit(500)
        ).all()
    )


@router.websocket("/monitoring/ws")
async def monitoring_websocket(websocket: WebSocket, token: str):
    try:
        claims = decode_token(token, expected_type="access")
        user_id = uuid.UUID(claims["sub"])
    except (jwt.InvalidTokenError, KeyError, ValueError):
        await websocket.close(code=4401)
        return

    with SessionLocal() as db:
        user = db.scalar(select(User).options(joinedload(User.role)).where(User.id == user_id))
        if not user or not user.organization_id:
            await websocket.close(code=4403)
            return
        org_id = str(user.organization_id)

    await broadcaster.connect(org_id, websocket)
    try:
        while True:
            await asyncio.sleep(30)
            await websocket.send_json({"type": "heartbeat"})
    except WebSocketDisconnect:
        broadcaster.disconnect(org_id, websocket)
