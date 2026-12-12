import uuid
from datetime import UTC, date, datetime

from sqlalchemy.orm import Session

from app.models.device import Device, DeviceConnection, DeviceInterface
from app.models.diagram import DiagramVersion, NetworkDiagram
from app.models.organization import Branch, Building, Department, Floor, Organization
from app.models.user import User


def seed_isolated_lab_workspace(db: Session, org: Organization, admin_user: User) -> None:
    """Populate a clearly marked ISOLATED LAB topology when explicitly requested during Lab registration."""
    branch = Branch(
        organization_id=org.id,
        name="Lab HQ Campus",
        code="LAB-HQ",
        city="Virtual Lab",
        country="Isolated",
        timezone="UTC",
        description="Isolated lab branch for topology, diagram, and config testing.",
    )
    db.add(branch)
    db.flush()

    building = Building(
        organization_id=org.id,
        branch_id=branch.id,
        name="Lab Core Building",
        code="LAB-BLD-1",
        total_floors=2,
    )
    db.add(building)
    db.flush()

    floor_1 = Floor(
        organization_id=org.id,
        building_id=building.id,
        floor_number=1,
        name="Floor 1 — Server Room & Lab",
    )
    db.add(floor_1)
    db.flush()

    server_room = Department(
        organization_id=org.id,
        branch_id=branch.id,
        building_id=building.id,
        floor_id=floor_1.id,
        name="Core Server Room",
        code="LAB-SRV",
        location_type="server_room",
        head_name=admin_user.full_name,
    )
    comp_lab = Department(
        organization_id=org.id,
        branch_id=branch.id,
        building_id=building.id,
        floor_id=floor_1.id,
        name="Network Lab 101",
        code="LAB-101",
        location_type="computer_lab",
    )
    db.add_all([server_room, comp_lab])
    db.flush()

    now = datetime.now(UTC)
    core_router = Device(
        organization_id=org.id,
        branch_id=branch.id,
        building_id=building.id,
        floor_id=floor_1.id,
        department_id=server_room.id,
        assigned_engineer_id=admin_user.id,
        name="Lab Core Router",
        hostname="lab-rtr-core-01",
        device_type="router",
        manufacturer="Cisco",
        model_number="ISR 4431 (Lab)",
        serial_number="LAB-SN-RTR-001",
        management_ip="10.250.0.1",
        mac_address="00:50:56:AA:00:01",
        subnet_mask="255.255.255.0",
        default_gateway="10.250.0.254",
        dns_servers=["10.250.0.10"],
        firmware_version="IOS-XE 17.9 (Lab)",
        os_name="Cisco IOS-XE",
        location_description="Rack A1 - U40",
        rack_name="Lab-Rack-A1",
        rack_unit=40,
        installation_date=date.today(),
        status="online",
        uptime_seconds=86400,
        last_config_update=now,
        environment_mode="lab",
        is_demo=True,
    )
    firewall = Device(
        organization_id=org.id,
        branch_id=branch.id,
        building_id=building.id,
        floor_id=floor_1.id,
        department_id=server_room.id,
        assigned_engineer_id=admin_user.id,
        name="Lab Perimeter Firewall",
        hostname="lab-fw-edge-01",
        device_type="firewall",
        manufacturer="Fortinet",
        model_number="FortiGate 100F (Lab)",
        serial_number="LAB-SN-FW-001",
        management_ip="10.250.0.2",
        mac_address="00:50:56:AA:00:02",
        subnet_mask="255.255.255.0",
        default_gateway="10.250.0.1",
        dns_servers=["10.250.0.10"],
        firmware_version="FortiOS 7.4 (Lab)",
        os_name="FortiOS",
        location_description="Rack A1 - U38",
        rack_name="Lab-Rack-A1",
        rack_unit=38,
        installation_date=date.today(),
        status="online",
        uptime_seconds=84200,
        last_config_update=now,
        environment_mode="lab",
        is_demo=True,
    )
    core_switch = Device(
        organization_id=org.id,
        branch_id=branch.id,
        building_id=building.id,
        floor_id=floor_1.id,
        department_id=server_room.id,
        assigned_engineer_id=admin_user.id,
        name="Lab Core Switch",
        hostname="lab-sw-core-01",
        device_type="l3_switch",
        manufacturer="Cisco",
        model_number="Catalyst 9300-24P (Lab)",
        serial_number="LAB-SN-SW-001",
        management_ip="10.250.0.3",
        mac_address="00:50:56:AA:00:03",
        subnet_mask="255.255.255.0",
        default_gateway="10.250.0.1",
        dns_servers=["10.250.0.10"],
        firmware_version="IOS-XE 17.12 (Lab)",
        os_name="Cisco IOS-XE",
        location_description="Rack A1 - U34",
        rack_name="Lab-Rack-A1",
        rack_unit=34,
        installation_date=date.today(),
        status="online",
        uptime_seconds=83500,
        last_config_update=now,
        environment_mode="lab",
        is_demo=True,
    )
    lab_ap = Device(
        organization_id=org.id,
        branch_id=branch.id,
        building_id=building.id,
        floor_id=floor_1.id,
        department_id=comp_lab.id,
        assigned_engineer_id=admin_user.id,
        name="Lab Access Point",
        hostname="lab-ap-101",
        device_type="wireless_ap",
        manufacturer="Ubiquiti",
        model_number="U6-Pro (Lab)",
        serial_number="LAB-SN-AP-001",
        management_ip="10.250.10.11",
        mac_address="00:50:56:AA:00:04",
        subnet_mask="255.255.255.0",
        default_gateway="10.250.10.1",
        firmware_version="6.6.73 (Lab)",
        os_name="UniFi OS",
        location_description="Network Lab 101 Ceiling",
        installation_date=date.today(),
        status="warning",
        uptime_seconds=12000,
        environment_mode="lab",
        is_demo=True,
    )
    db.add_all([core_router, firewall, core_switch, lab_ap])
    db.flush()

    rtr_ge01 = DeviceInterface(
        organization_id=org.id,
        device_id=core_router.id,
        port_number=1,
        port_name="GigabitEthernet0/1",
        status="up",
        ip_address="10.250.0.1/30",
        mode="routed",
        speed_mbps=1000,
        cable_type="fiber",
        cable_id="LAB-FBR-01",
        description="Uplink to Core Switch",
    )
    sw_uplink = DeviceInterface(
        organization_id=org.id,
        device_id=core_switch.id,
        port_number=24,
        port_name="GigabitEthernet1/0/24",
        status="up",
        vlan_id=10,
        mode="trunk",
        speed_mbps=1000,
        cable_type="fiber",
        cable_id="LAB-FBR-01",
        description="Trunk to Lab Core Router",
    )
    sw_p1 = DeviceInterface(
        organization_id=org.id,
        device_id=core_switch.id,
        port_number=1,
        port_name="GigabitEthernet1/0/1",
        status="up",
        vlan_id=20,
        mode="trunk",
        speed_mbps=1000,
        cable_type="ethernet",
        cable_id="LAB-CAT6-01",
        description="PoE Uplink to Lab AP 101",
    )
    fw_lan = DeviceInterface(
        organization_id=org.id,
        device_id=firewall.id,
        port_number=1,
        port_name="port1",
        status="up",
        ip_address="10.250.0.2/24",
        mode="routed",
        speed_mbps=10000,
        cable_type="fiber",
        cable_id="LAB-FBR-02",
        description="Inside interface to Core Router",
    )
    rtr_wan = DeviceInterface(
        organization_id=org.id,
        device_id=core_router.id,
        port_number=0,
        port_name="GigabitEthernet0/0",
        status="up",
        ip_address="10.250.0.5/30",
        mode="routed",
        speed_mbps=10000,
        cable_type="fiber",
        cable_id="LAB-FBR-02",
        description="Link to Perimeter Firewall",
    )
    ap_eth0 = DeviceInterface(
        organization_id=org.id,
        device_id=lab_ap.id,
        port_number=1,
        port_name="eth0",
        status="up",
        vlan_id=20,
        mode="trunk",
        speed_mbps=1000,
        cable_type="ethernet",
        cable_id="LAB-CAT6-01",
    )
    db.add_all([rtr_ge01, sw_uplink, sw_p1, fw_lan, rtr_wan, ap_eth0])
    db.flush()

    conn_fw = DeviceConnection(
        organization_id=org.id,
        source_device_id=firewall.id,
        source_interface_id=fw_lan.id,
        target_device_id=core_router.id,
        target_interface_id=rtr_wan.id,
        connection_type="fiber",
        cable_type="OM4 Fiber",
        cable_id="LAB-FBR-02",
        speed_mbps=10000,
        label="10G Perimeter Trunk",
        verified=True,
    )
    conn_core = DeviceConnection(
        organization_id=org.id,
        source_device_id=core_router.id,
        source_interface_id=rtr_ge01.id,
        target_device_id=core_switch.id,
        target_interface_id=sw_uplink.id,
        connection_type="fiber",
        cable_type="OM4 Fiber",
        cable_id="LAB-FBR-01",
        speed_mbps=1000,
        label="1G Core Trunk",
        verified=True,
    )
    conn_ap = DeviceConnection(
        organization_id=org.id,
        source_device_id=core_switch.id,
        source_interface_id=sw_p1.id,
        target_device_id=lab_ap.id,
        target_interface_id=ap_eth0.id,
        connection_type="ethernet",
        cable_type="Cat6A",
        cable_id="LAB-CAT6-01",
        speed_mbps=1000,
        label="PoE+ Lab 101 AP",
        verified=True,
    )
    db.add_all([conn_fw, conn_core, conn_ap])
    db.flush()

    nodes = [
        {
            "id": str(firewall.id),
            "type": "networkDevice",
            "position": {"x": 280, "y": 60},
            "data": {
                "deviceId": str(firewall.id),
                "label": firewall.name,
                "hostname": firewall.hostname,
                "deviceType": firewall.device_type,
                "ip": firewall.management_ip,
                "status": firewall.status,
                "isDemo": True,
            },
        },
        {
            "id": str(core_router.id),
            "type": "networkDevice",
            "position": {"x": 280, "y": 230},
            "data": {
                "deviceId": str(core_router.id),
                "label": core_router.name,
                "hostname": core_router.hostname,
                "deviceType": core_router.device_type,
                "ip": core_router.management_ip,
                "status": core_router.status,
                "isDemo": True,
            },
        },
        {
            "id": str(core_switch.id),
            "type": "networkDevice",
            "position": {"x": 280, "y": 400},
            "data": {
                "deviceId": str(core_switch.id),
                "label": core_switch.name,
                "hostname": core_switch.hostname,
                "deviceType": core_switch.device_type,
                "ip": core_switch.management_ip,
                "status": core_switch.status,
                "isDemo": True,
            },
        },
        {
            "id": str(lab_ap.id),
            "type": "networkDevice",
            "position": {"x": 280, "y": 570},
            "data": {
                "deviceId": str(lab_ap.id),
                "label": lab_ap.name,
                "hostname": lab_ap.hostname,
                "deviceType": lab_ap.device_type,
                "ip": lab_ap.management_ip,
                "status": lab_ap.status,
                "isDemo": True,
            },
        },
    ]
    edges = [
        {
            "id": f"e-{uuid.uuid4().hex[:8]}",
            "source": str(firewall.id),
            "target": str(core_router.id),
            "type": "networkConnection",
            "data": {
                "connectionId": str(conn_fw.id),
                "connectionType": "fiber",
                "cableType": "OM4 Fiber",
                "speedMbps": 10000,
                "label": "10G Perimeter Trunk",
                "sourcePort": "port1",
                "targetPort": "GigabitEthernet0/0",
            },
        },
        {
            "id": f"e-{uuid.uuid4().hex[:8]}",
            "source": str(core_router.id),
            "target": str(core_switch.id),
            "type": "networkConnection",
            "data": {
                "connectionId": str(conn_core.id),
                "connectionType": "fiber",
                "cableType": "OM4 Fiber",
                "speedMbps": 1000,
                "label": "1G Core Trunk",
                "sourcePort": "GigabitEthernet0/1",
                "targetPort": "GigabitEthernet1/0/24",
            },
        },
        {
            "id": f"e-{uuid.uuid4().hex[:8]}",
            "source": str(core_switch.id),
            "target": str(lab_ap.id),
            "type": "networkConnection",
            "data": {
                "connectionId": str(conn_ap.id),
                "connectionType": "ethernet",
                "cableType": "Cat6A",
                "speedMbps": 1000,
                "label": "PoE+ Lab 101 AP",
                "sourcePort": "GigabitEthernet1/0/1",
                "targetPort": "eth0",
            },
        },
    ]
    diagram = NetworkDiagram(
        organization_id=org.id,
        branch_id=branch.id,
        building_id=building.id,
        floor_id=floor_1.id,
        created_by_id=admin_user.id,
        name="Lab HQ Core Topology (Isolated Demo)",
        description="Pre-seeded isolated lab topology for testing diagrams and port mappings.",
        diagram_type="logical",
        nodes_json=nodes,
        edges_json=edges,
        viewport_json={"x": 0, "y": 0, "zoom": 0.95},
        current_version=1,
        last_autosaved_at=now,
    )
    db.add(diagram)
    db.flush()

    db.add(
        DiagramVersion(
            organization_id=org.id,
            diagram_id=diagram.id,
            version_number=1,
            change_note="Initial isolated lab topology",
            nodes_json=nodes,
            edges_json=edges,
            viewport_json={"x": 0, "y": 0, "zoom": 0.95},
            created_by_id=admin_user.id,
        )
    )
