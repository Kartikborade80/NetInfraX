import uuid

import networkx as nx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.device import Device, DeviceConfig, DeviceConnection, DeviceInterface
from app.models.infrastructure import Subnet, Vlan
from app.models.organization import Branch, Building, Department
from app.services.topology_graph import build_org_graph


def get_digital_twin_state(db: Session, org_id: uuid.UUID) -> dict:
    graph, device_map = build_org_graph(db, org_id)
    connections = list(
        db.scalars(select(DeviceConnection).where(DeviceConnection.organization_id == org_id)).all()
    )
    interfaces = list(
        db.scalars(select(DeviceInterface).where(DeviceInterface.organization_id == org_id)).all()
    )
    vlans = list(db.scalars(select(Vlan).where(Vlan.organization_id == org_id)).all())
    subnets = list(db.scalars(select(Subnet).where(Subnet.organization_id == org_id)).all())
    config_count = len(
        list(db.scalars(select(DeviceConfig.id).where(DeviceConfig.organization_id == org_id)).all())
    )

    articulation_ids = list(nx.articulation_points(graph)) if graph.number_of_nodes() > 2 else []
    bridge_edges = list(nx.bridges(graph)) if graph.number_of_edges() > 0 else []

    return {
        "verified_baseline": {
            "total_nodes": graph.number_of_nodes(),
            "total_links": graph.number_of_edges(),
            "connected_components": nx.number_connected_components(graph) if graph.number_of_nodes() > 0 else 0,
            "total_interfaces": len(interfaces),
            "total_vlans": len(vlans),
            "total_subnets": len(subnets),
            "stored_config_snapshots": config_count,
            "single_points_of_failure": [
                {"id": nid, "name": device_map[nid].name, "device_type": device_map[nid].device_type}
                for nid in articulation_ids
                if nid in device_map
            ],
            "critical_bridge_links": [
                {
                    "source": device_map[u].name if u in device_map else u,
                    "target": device_map[v].name if v in device_map else v,
                }
                for u, v in bridge_edges
            ],
        },
        "nodes": [
            {
                "id": nid,
                "name": dev.name,
                "device_type": dev.device_type,
                "management_ip": dev.management_ip,
                "status": dev.status,
                "is_spof": nid in articulation_ids,
            }
            for nid, dev in device_map.items()
        ],
        "links": [
            {
                "id": str(c.id),
                "source_id": str(c.source_device_id),
                "target_id": str(c.target_device_id),
                "source_name": device_map[str(c.source_device_id)].name if str(c.source_device_id) in device_map else "",
                "target_name": device_map[str(c.target_device_id)].name if str(c.target_device_id) in device_map else "",
                "connection_type": c.connection_type,
                "speed_mbps": c.speed_mbps,
            }
            for c in connections
        ],
    }


def simulate_what_if(
    db: Session,
    org_id: uuid.UUID,
    *,
    failed_device_ids: list[uuid.UUID],
    failed_link_pairs: list[tuple[str, str]] | None = None,
    added_redundant_links: list[tuple[str, str]] | None = None,
) -> dict:
    """Run non-destructive What-If simulation on the Network Digital Twin."""
    graph, device_map = build_org_graph(db, org_id)
    sim_graph = graph.copy()

    for src, dst in added_redundant_links or []:
        if src in sim_graph and dst in sim_graph:
            sim_graph.add_edge(src, dst, simulated=True)

    for src, dst in failed_link_pairs or []:
        if sim_graph.has_edge(src, dst):
            sim_graph.remove_edge(src, dst)

    removed_names = []
    failed_set = {str(x) for x in failed_device_ids}
    for fid in failed_set:
        if fid in sim_graph:
            removed_names.append(device_map[fid].name)
            sim_graph.remove_node(fid)

    anchors = [
        nid
        for nid, dev in device_map.items()
        if nid not in failed_set and dev.device_type in ("isp", "cloud", "firewall", "router")
    ]

    impacted_devices: list[Device] = []
    if anchors:
        reachable_after: set[str] = set()
        for a in anchors:
            if a in sim_graph:
                reachable_after |= nx.node_connected_component(sim_graph, a)
        for nid, dev in device_map.items():
            if nid in failed_set:
                continue
            was_connected = any(nx.has_path(graph, nid, a) for a in anchors)
            if was_connected and nid not in reachable_after:
                impacted_devices.append(dev)

    impacted_ids = {uuid.UUID(str(d.id)) for d in impacted_devices} | {
        uuid.UUID(fid) for fid in failed_set if fid in device_map
    }
    affected_vlans = sorted(
        {
            i.vlan_id
            for i in db.scalars(
                select(DeviceInterface).where(
                    DeviceInterface.organization_id == org_id,
                    DeviceInterface.device_id.in_(impacted_ids) if impacted_ids else False,
                    DeviceInterface.vlan_id.is_not(None),
                )
            ).all()
        }
    )

    branch_ids = {d.branch_id for d in impacted_devices if d.branch_id}
    building_ids = {d.building_id for d in impacted_devices if d.building_id}
    dept_ids = {d.department_id for d in impacted_devices if d.department_id}

    return {
        "is_estimated": True,
        "result_classification": "ESTIMATED — DIGITAL TWIN SIMULATION",
        "disclaimer": "Estimated impact derived from Digital Twin graph connectivity. Dynamic routing protocols (OSPF/BGP) and STP failover paths must be verified before production changes.",
        "simulated_failures": removed_names,
        "estimated_impacted_devices": [
            {"id": str(d.id), "name": d.name, "device_type": d.device_type, "management_ip": d.management_ip}
            for d in impacted_devices
        ],
        "estimated_affected_branches": [
            b.name for b in db.scalars(select(Branch).where(Branch.id.in_(branch_ids))).all()
        ] if branch_ids else [],
        "estimated_affected_buildings": [
            b.name for b in db.scalars(select(Building).where(Building.id.in_(building_ids))).all()
        ] if building_ids else [],
        "estimated_affected_departments": [
            d.name for d in db.scalars(select(Department).where(Department.id.in_(dept_ids))).all()
        ] if dept_ids else [],
        "estimated_affected_vlans": affected_vlans,
        "simulated_components_count": nx.number_connected_components(sim_graph) if sim_graph.number_of_nodes() > 0 else 0,
    }
