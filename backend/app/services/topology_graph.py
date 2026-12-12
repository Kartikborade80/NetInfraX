import uuid

import networkx as nx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.device import Device, DeviceConnection
from app.models.organization import Branch, Building, Department, Floor


def build_org_graph(db: Session, org_id: uuid.UUID) -> tuple[nx.Graph, dict[str, Device]]:
    """Build a NetworkX graph of an organization's devices and connections."""
    devices = list(db.scalars(select(Device).where(Device.organization_id == org_id)).all())
    connections = list(
        db.scalars(select(DeviceConnection).where(DeviceConnection.organization_id == org_id)).all()
    )

    graph = nx.Graph()
    device_map: dict[str, Device] = {}
    for d in devices:
        did = str(d.id)
        device_map[did] = d
        graph.add_node(
            did,
            name=d.name,
            device_type=d.device_type,
            status=d.status,
            management_ip=d.management_ip,
        )

    for c in connections:
        src = str(c.source_device_id)
        dst = str(c.target_device_id)
        if src in device_map and dst in device_map:
            graph.add_edge(
                src,
                dst,
                connection_id=str(c.id),
                connection_type=c.connection_type,
                speed_mbps=c.speed_mbps or 1000,
                label=c.label,
            )
    return graph, device_map


def find_network_path(
    db: Session,
    org_id: uuid.UUID,
    source_device_id: uuid.UUID,
    target_device_id: uuid.UUID,
) -> dict:
    graph, device_map = build_org_graph(db, org_id)
    src = str(source_device_id)
    dst = str(target_device_id)

    if src not in device_map or dst not in device_map:
        return {"reachable": False, "reason": "Source or target device not found", "shortest_path": [], "all_paths": []}

    if not nx.has_path(graph, src, dst):
        return {"reachable": False, "reason": "No documented path between devices", "shortest_path": [], "all_paths": []}

    shortest = nx.shortest_path(graph, src, dst)
    all_paths = list(nx.all_simple_paths(graph, src, dst, cutoff=8))[:5]

    def _hydrate(path_ids: list[str]) -> list[dict]:
        return [
            {
                "id": nid,
                "name": device_map[nid].name,
                "device_type": device_map[nid].device_type,
                "management_ip": device_map[nid].management_ip,
                "status": device_map[nid].status,
            }
            for nid in path_ids
        ]

    return {
        "reachable": True,
        "hop_count": max(len(shortest) - 1, 0),
        "shortest_path": _hydrate(shortest),
        "all_paths": [_hydrate(p) for p in all_paths],
    }


def analyze_device_impact(
    db: Session,
    org_id: uuid.UUID,
    failed_device_id: uuid.UUID,
) -> dict:
    """Estimate which devices, branches, buildings, and departments lose upstream reachability if a device fails."""
    graph, device_map = build_org_graph(db, org_id)
    target = str(failed_device_id)
    if target not in device_map:
        return {"found": False}

    direct_neighbors = [
        {
            "id": nid,
            "name": device_map[nid].name,
            "device_type": device_map[nid].device_type,
            "management_ip": device_map[nid].management_ip,
        }
        for nid in graph.neighbors(target)
    ]

    # Identify upstream anchor nodes (routers / firewalls / ISPs / clouds) excluding the failed device
    anchors = [
        nid
        for nid, dev in device_map.items()
        if nid != target and dev.device_type in ("isp", "cloud", "firewall", "router")
    ]

    graph_without = graph.copy()
    graph_without.remove_node(target)

    unreachable_devices: list[Device] = []
    if anchors:
        reachable_after: set[str] = set()
        for anchor in anchors:
            if anchor in graph_without:
                reachable_after |= nx.node_connected_component(graph_without, anchor)

        # Devices previously connected to at least one anchor that are now isolated
        for nid, dev in device_map.items():
            if nid == target:
                continue
            was_connected_to_anchor = any(nx.has_path(graph, nid, a) for a in anchors)
            if was_connected_to_anchor and nid not in reachable_after:
                unreachable_devices.append(dev)
    else:
        # Fallback: direct leaf neighbors with degree 1 in original graph
        for nid in graph.neighbors(target):
            if graph.degree(nid) == 1:
                unreachable_devices.append(device_map[nid])

    branch_ids = {d.branch_id for d in unreachable_devices if d.branch_id}
    building_ids = {d.building_id for d in unreachable_devices if d.building_id}
    floor_ids = {d.floor_id for d in unreachable_devices if d.floor_id}
    dept_ids = {d.department_id for d in unreachable_devices if d.department_id}

    branches = [b.name for b in db.scalars(select(Branch).where(Branch.id.in_(branch_ids))).all()] if branch_ids else []
    buildings = [b.name for b in db.scalars(select(Building).where(Building.id.in_(building_ids))).all()] if building_ids else []
    floors = [f.name for f in db.scalars(select(Floor).where(Floor.id.in_(floor_ids))).all()] if floor_ids else []
    departments = [d.name for d in db.scalars(select(Department).where(Department.id.in_(dept_ids))).all()] if dept_ids else []

    return {
        "found": True,
        "target_device": {"id": target, "name": device_map[target].name, "device_type": device_map[target].device_type},
        "direct_neighbors": direct_neighbors,
        "impacted_devices": [
            {
                "id": str(d.id),
                "name": d.name,
                "device_type": d.device_type,
                "management_ip": d.management_ip,
            }
            for d in unreachable_devices
        ],
        "affected_branches": branches,
        "affected_buildings": buildings,
        "affected_floors": floors,
        "affected_departments": departments,
        "analysis_type": "estimated_graph_dependency",
    }


def generate_layout_positions(device_ids: list[str], links: list[tuple[str, str]]) -> dict[str, dict[str, float]]:
    """Compute clean deterministic hierarchical (BFS-layered) layout positions without external numeric dependencies."""
    graph = nx.Graph()
    for did in device_ids:
        graph.add_node(did)
    for src, dst in links:
        if src in graph and dst in graph:
            graph.add_edge(src, dst)

    if len(device_ids) == 0:
        return {}
    if len(device_ids) == 1:
        return {device_ids[0]: {"x": 280.0, "y": 160.0}}

    # Assign levels by BFS distance from highest-degree root per connected component
    levels: dict[str, int] = {}
    for comp in nx.connected_components(graph):
        root = max(comp, key=lambda n: graph.degree(n))
        lengths = nx.single_source_shortest_path_length(graph, root)
        for nid, depth in lengths.items():
            levels[nid] = depth

    by_level: dict[int, list[str]] = {}
    for did in device_ids:
        by_level.setdefault(levels.get(did, 0), []).append(did)

    positions: dict[str, dict[str, float]] = {}
    for lvl, nodes_in_lvl in sorted(by_level.items()):
        for idx, nid in enumerate(nodes_in_lvl):
            positions[nid] = {
                "x": float(120 + idx * 240),
                "y": float(90 + lvl * 170),
            }
    return positions
