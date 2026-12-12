import statistics
import uuid

import httpx
import networkx as nx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import decrypt_secret
from app.models.device import Device, DeviceConfig, DeviceConnection, DeviceInterface
from app.models.infrastructure import IpAddress, Subnet, Vlan
from app.models.monitoring_config import Alert, Incident, MetricSnapshot
from app.models.organization import Branch, Department, Organization
from app.services.topology_graph import analyze_device_impact, build_org_graph


def detect_network_anomalies(db: Session, org_id: uuid.UUID) -> list[dict]:
    """Detect statistical telemetry anomalies and configuration/IP conflicts from real DB records."""
    anomalies: list[dict] = []
    devices = {d.id: d for d in db.scalars(select(Device).where(Device.organization_id == org_id)).all()}
    snapshots = list(
        db.scalars(
            select(MetricSnapshot)
            .where(MetricSnapshot.organization_id == org_id)
            .order_by(MetricSnapshot.recorded_at.desc())
            .limit(300)
        ).all()
    )

    by_device: dict[uuid.UUID, list[MetricSnapshot]] = {}
    for snap in snapshots:
        by_device.setdefault(snap.device_id, []).append(snap)

    for dev_id, snaps in by_device.items():
        dev = devices.get(dev_id)
        if not dev:
            continue
        cpus = [s.cpu_percent for s in snaps if s.cpu_percent is not None]
        if len(cpus) >= 3:
            mean_cpu = statistics.mean(cpus)
            stdev_cpu = statistics.pstdev(cpus)
            latest_cpu = cpus[0]
            if stdev_cpu > 0 and latest_cpu > mean_cpu + 2 * stdev_cpu:
                anomalies.append(
                    {
                        "type": "cpu_spike_anomaly",
                        "device": dev.name,
                        "detail": f"Latest CPU {latest_cpu}% exceeds baseline mean {mean_cpu:.1f}% (+2σ).",
                    }
                )
        latencies = [s.latency_ms for s in snaps if s.latency_ms is not None]
        if latencies and latencies[0] > 100.0:
            anomalies.append(
                {
                    "type": "high_latency",
                    "device": dev.name,
                    "detail": f"Observed latency {latencies[0]} ms exceeds 100 ms threshold.",
                }
            )

    # Duplicate IP detection
    ips = list(
        db.scalars(
            select(IpAddress).where(
                IpAddress.organization_id == org_id,
                IpAddress.status.in_(["assigned", "reserved", "observed"]),
            )
        ).all()
    )
    ip_counts: dict[str, int] = {}
    for row in ips:
        ip_counts[row.ip_address] = ip_counts.get(row.ip_address, 0) + 1
    for ip, cnt in ip_counts.items():
        if cnt > 1:
            anomalies.append(
                {
                    "type": "duplicate_ip",
                    "device": ip,
                    "detail": f"IP address {ip} appears {cnt} times across IPAM allocations.",
                }
            )
    return anomalies


def predictive_maintenance_recommendations(db: Session, org_id: uuid.UUID) -> list[dict]:
    """Generate predictive recommendations ONLY when sufficient historical snapshots (>=5) exist."""
    devices = {d.id: d for d in db.scalars(select(Device).where(Device.organization_id == org_id)).all()}
    snapshots = list(
        db.scalars(
            select(MetricSnapshot)
            .where(MetricSnapshot.organization_id == org_id)
            .order_by(MetricSnapshot.recorded_at.asc())
            .limit(600)
        ).all()
    )
    by_dev: dict[uuid.UUID, list[MetricSnapshot]] = {}
    for s in snapshots:
        by_dev.setdefault(s.device_id, []).append(s)

    recs: list[dict] = []
    for dev_id, snaps in by_dev.items():
        dev = devices.get(dev_id)
        if not dev:
            continue
        if len(snaps) < 5:
            continue
        cpus = [s.cpu_percent for s in snaps if s.cpu_percent is not None]
        if len(cpus) >= 5 and cpus[-1] > cpus[0] + 15.0 and cpus[-1] >= 75.0:
            recs.append(
                {
                    "device": dev.name,
                    "confidence": "historical_trend",
                    "recommendation": f"CPU rose from {cpus[0]}% to {cpus[-1]}% across {len(cpus)} samples; schedule capacity/process audit.",
                }
            )
        errs = [s.interface_errors for s in snaps]
        if len(errs) >= 5 and errs[-1] > errs[0] + 10:
            recs.append(
                {
                    "device": dev.name,
                    "confidence": "historical_trend",
                    "recommendation": f"Interface errors climbed from {errs[0]} to {errs[-1]}; inspect SFP optics or patch cabling.",
                }
            )
    return recs


def build_org_rag_context(db: Session, org_id: uuid.UUID, include_configs: bool = False) -> dict:
    org = db.get(Organization, org_id)
    devices = list(db.scalars(select(Device).where(Device.organization_id == org_id)).all())
    interfaces = list(db.scalars(select(DeviceInterface).where(DeviceInterface.organization_id == org_id)).all())
    connections = list(db.scalars(select(DeviceConnection).where(DeviceConnection.organization_id == org_id)).all())
    vlans = list(db.scalars(select(Vlan).where(Vlan.organization_id == org_id)).all())
    subnets = list(db.scalars(select(Subnet).where(Subnet.organization_id == org_id)).all())
    departments = list(db.scalars(select(Department).where(Department.organization_id == org_id)).all())
    branches = list(db.scalars(select(Branch).where(Branch.organization_id == org_id)).all())
    open_alerts = list(
        db.scalars(
            select(Alert).where(Alert.organization_id == org_id, Alert.status == "open")
        ).all()
    )
    active_incidents = list(
        db.scalars(
            select(Incident).where(
                Incident.organization_id == org_id,
                Incident.status.in_(["open", "investigating", "escalated"]),
            )
        ).all()
    )

    dev_by_id = {d.id: d for d in devices}
    dept_by_id = {d.id: d for d in departments}
    branch_by_id = {b.id: b for b in branches}

    configs_summary = []
    if include_configs:
        cfgs = list(
            db.scalars(
                select(DeviceConfig)
                .where(DeviceConfig.organization_id == org_id)
                .order_by(DeviceConfig.created_at.desc())
                .limit(20)
            ).all()
        )
        for c in cfgs:
            try:
                text = decrypt_secret(c.encrypted_content)
            except ValueError:
                continue
            configs_summary.append(
                {
                    "device_name": dev_by_id[c.device_id].name if c.device_id in dev_by_id else str(c.device_id),
                    "config_type": c.config_type,
                    "snippet": text[:800],
                }
            )

    return {
        "organization": org.name if org else "Organization",
        "environment_mode": org.environment_mode if org else "production",
        "devices": [
            {
                "id": str(d.id),
                "name": d.name,
                "hostname": d.hostname,
                "device_type": d.device_type,
                "status": d.status,
                "management_ip": d.management_ip,
                "manufacturer": d.manufacturer,
                "model_number": d.model_number,
                "branch": branch_by_id[d.branch_id].name if d.branch_id in branch_by_id else None,
                "department": dept_by_id[d.department_id].name if d.department_id in dept_by_id else None,
            }
            for d in devices
        ],
        "connections": [
            {
                "source": dev_by_id[c.source_device_id].name if c.source_device_id in dev_by_id else str(c.source_device_id),
                "target": dev_by_id[c.target_device_id].name if c.target_device_id in dev_by_id else str(c.target_device_id),
                "type": c.connection_type,
                "speed_mbps": c.speed_mbps,
                "label": c.label,
            }
            for c in connections
        ],
        "interfaces": [
            {
                "device": dev_by_id[i.device_id].name if i.device_id in dev_by_id else str(i.device_id),
                "port_name": i.port_name,
                "status": i.status,
                "vlan_id": i.vlan_id,
                "allowed_vlans": i.allowed_vlans,
                "mode": i.mode,
            }
            for i in interfaces
        ],
        "vlans": [{"vlan_id": v.vlan_id, "name": v.name, "status": v.status} for v in vlans],
        "subnets": [{"name": s.name, "cidr": s.cidr, "vlan_number": s.vlan_number} for s in subnets],
        "open_alerts": [{"title": a.title, "severity": a.severity, "type": a.alert_type} for a in open_alerts],
        "active_incidents": [{"ticket": i.ticket_number, "title": i.title, "status": i.status} for i in active_incidents],
        "anomalies": detect_network_anomalies(db, org_id),
        "predictive_recommendations": predictive_maintenance_recommendations(db, org_id),
        "configs": configs_summary,
    }


def answer_with_rag(
    db: Session,
    *,
    org_id: uuid.UUID,
    question: str,
    include_configs: bool = False,
) -> dict:
    ctx = build_org_rag_context(db, org_id, include_configs=include_configs)
    settings = get_settings()
    provider = settings.AI_PROVIDER.lower().strip()

    # Deterministic structured retrieval answer (used directly or as verified grounding)
    deterministic = _deterministic_rag_response(db, org_id, ctx, question)

    if provider in ("gemini", "openai", "ollama"):
        llm_text = _call_external_llm(settings, provider, ctx, question)
        if llm_text:
            return {
                "answer": llm_text,
                "citations": deterministic["citations"],
                "provider_used": provider,
            }

    return {
        "answer": deterministic["answer"],
        "citations": deterministic["citations"],
        "provider_used": "local_rag",
    }


def _deterministic_rag_response(db: Session, org_id: uuid.UUID, ctx: dict, question: str) -> dict:
    q = question.lower()
    devices = ctx["devices"]
    connections = ctx["connections"]
    interfaces = ctx["interfaces"]
    citations: list[str] = []

    if "offline" in q or "unavailable" in q or "down" in q:
        offline = [d for d in devices if d["status"] == "offline"]
        if not offline:
            return {
                "answer": f"All {len(devices)} documented devices in {ctx['organization']} currently report no offline status (open alerts: {len(ctx['open_alerts'])}).",
                "citations": ["devices", "open_alerts"],
            }
        names = ", ".join(f"{d['name']} ({d['management_ip'] or 'no IP'})" for d in offline)
        return {
            "answer": f"Offline devices detected ({len(offline)}): {names}. Check upstream collector reachability and open alerts ({len(ctx['open_alerts'])}).",
            "citations": [d["name"] for d in offline],
        }

    if "vlan" in q:
        import re

        m = re.search(r"vlan\s*(\d+)", q)
        if m:
            vid = int(m.group(1))
            matched_ports = [
                p for p in interfaces if p["vlan_id"] == vid or vid in (p.get("allowed_vlans") or [])
            ]
            devs = sorted({p["device"] for p in matched_ports})
            if not matched_ports:
                return {
                    "answer": f"No switch or router ports are currently mapped to VLAN {vid} in {ctx['organization']}.",
                    "citations": ["vlans", "interfaces"],
                }
            return {
                "answer": f"VLAN {vid} spans {len(devs)} device(s) ({', '.join(devs)}) across {len(matched_ports)} port(s).",
                "citations": devs,
            }

    if "affect" in q or "impact" in q or "fail" in q:
        target_dev = next((d for d in devices if d["name"].lower() in q), None)
        if not target_dev:
            target_dev = next((d for d in devices if "switch" in d["device_type"] or "router" in d["device_type"]), None)
        if target_dev:
            impact = analyze_device_impact(db, org_id, uuid.UUID(target_dev["id"]))
            impacted = [d["name"] for d in impact.get("impacted_devices", [])]
            depts = impact.get("affected_departments", [])
            return {
                "answer": (
                    f"Estimated impact if '{target_dev['name']}' fails: "
                    f"{len(impacted)} downstream device(s) ({', '.join(impacted) or 'none'}) and "
                    f"department(s) ({', '.join(depts) or 'none identified'}) may lose upstream reachability."
                ),
                "citations": [target_dev["name"], *impacted],
            }

    if "connected" in q or "switch" in q:
        target_dev = next((d for d in devices if d["name"].lower() in q), None)
        if not target_dev:
            target_dev = next((d for d in devices if d["device_type"] == "router"), None)
        if target_dev:
            linked = [
                c["target"] if c["source"] == target_dev["name"] else c["source"]
                for c in connections
                if c["source"] == target_dev["name"] or c["target"] == target_dev["name"]
            ]
            return {
                "answer": (
                    f"Devices directly connected to '{target_dev['name']}': {', '.join(linked) or 'none documented'}."
                ),
                "citations": [target_dev["name"], *linked],
            }

    if "config" in q or "explain" in q:
        if not ctx["configs"]:
            return {
                "answer": "No readable device configuration snapshots are stored (or your role lacks configs:read permission).",
                "citations": ["device_configs"],
            }
        cfg = next((c for c in ctx["configs"] if c["device_name"].lower() in q), ctx["configs"][0])
        lines = [line.strip() for line in cfg["snippet"].splitlines() if line.strip()][:8]
        return {
            "answer": f"Configuration summary for {cfg['device_name']} ({cfg['config_type']}): " + " | ".join(lines),
            "citations": [cfg["device_name"]],
        }

    if "anomal" in q or "security" in q or "predict" in q:
        anoms = ctx["anomalies"]
        preds = ctx["predictive_recommendations"]
        summary_parts = [
            f"Anomalies detected: {len(anoms)}" + (f" ({'; '.join(a['detail'] for a in anoms)})" if anoms else ""),
            f"Predictive maintenance alerts: {len(preds)}"
            + (f" ({'; '.join(p['recommendation'] for p in preds)})" if preds else " (requires >=5 historical metric snapshots per device)"),
        ]
        return {"answer": ". ".join(summary_parts), "citations": ["metric_snapshots", "ip_addresses"]}

    # General infrastructure summary / documentation
    graph, _ = build_org_graph(db, org_id)
    ap_count = len(list(nx.articulation_points(graph))) if graph.number_of_nodes() > 2 else 0
    citations = [d["name"] for d in devices[:6]]
    return {
        "answer": (
            f"Organization '{ctx['organization']}' ({ctx['environment_mode']} mode): "
            f"{len(devices)} device(s), {len(connections)} documented link(s), "
            f"{len(ctx['vlans'])} VLAN(s), {len(ctx['subnets'])} IPAM subnet(s), "
            f"{len(ctx['open_alerts'])} open alert(s), {len(ctx['active_incidents'])} active incident(s), "
            f"and {ap_count} single-point-of-failure node(s)."
        ),
        "citations": citations,
    }


def _call_external_llm(settings, provider: str, ctx: dict, question: str) -> str | None:
    system_prompt = (
        "You are the NetInfraX AI Network Assistant. Answer ONLY using facts in the verified organization JSON context. "
        "Do NOT fabricate devices, IPs, or interfaces. Never claim to execute configuration changes directly."
    )
    user_prompt = f"VERIFIED_CONTEXT:\n{ctx}\n\nQUESTION: {question}"

    try:
        if provider == "gemini" and settings.GEMINI_API_KEY:
            url = (
                f"https://generativelanguage.googleapis.com/v1beta/models/"
                f"{settings.GEMINI_MODEL}:generateContent?key={settings.GEMINI_API_KEY}"
            )
            res = httpx.post(
                url,
                json={
                    "contents": [{"parts": [{"text": f"{system_prompt}\n\n{user_prompt}"}]}],
                },
                timeout=20.0,
            )
            res.raise_for_status()
            return res.json()["candidates"][0]["content"]["parts"][0]["text"]

        if provider == "openai" and settings.OPENAI_API_KEY:
            res = httpx.post(
                f"{settings.OPENAI_BASE_URL.rstrip('/')}/chat/completions",
                headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                json={
                    "model": settings.OPENAI_MODEL,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
                timeout=20.0,
            )
            res.raise_for_status()
            return res.json()["choices"][0]["message"]["content"]

        if provider == "ollama" and settings.OLLAMA_BASE_URL:
            res = httpx.post(
                f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/chat",
                json={
                    "model": settings.OLLAMA_MODEL,
                    "stream": False,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                },
                timeout=20.0,
            )
            res.raise_for_status()
            return res.json()["message"]["content"]
    except Exception:
        return None
    return None
