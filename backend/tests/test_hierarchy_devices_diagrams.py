def test_hierarchy_devices_ports_connections_and_diagram_versioning(client):
    reg = client.post(
        "/api/v1/auth/register-organization",
        json={
            "organization_name": "Campus Net",
            "admin_full_name": "Net Admin",
            "admin_email": "net@campus.edu",
            "password": "StrongPassword!123",
        },
    ).json()
    headers = {"Authorization": f"Bearer {reg['access_token']}"}

    # Hierarchy: Branch -> Building -> Floor -> Computer Lab
    branch = client.post(
        "/api/v1/hierarchy/branches",
        headers=headers,
        json={"name": "Main Campus", "code": "MAIN", "city": "Pune"},
    ).json()
    building = client.post(
        "/api/v1/hierarchy/buildings",
        headers=headers,
        json={"branch_id": branch["id"], "name": "Engineering Block", "code": "ENG", "total_floors": 4},
    ).json()
    floor = client.post(
        "/api/v1/hierarchy/floors",
        headers=headers,
        json={"building_id": building["id"], "floor_number": 2, "name": "Second Floor"},
    ).json()
    lab = client.post(
        "/api/v1/hierarchy/departments",
        headers=headers,
        json={
            "branch_id": branch["id"],
            "building_id": building["id"],
            "floor_id": floor["id"],
            "name": "Networking Lab",
            "code": "NETLAB",
            "location_type": "computer_lab",
        },
    ).json()
    assert lab["location_type"] == "computer_lab"

    tree = client.get("/api/v1/hierarchy/tree", headers=headers).json()
    assert len(tree["branches"]) == 1
    assert tree["branches"][0]["buildings"][0]["floors"][0]["departments"][0]["name"] == "Networking Lab"

    # Devices + 24 switch ports
    router = client.post(
        "/api/v1/devices",
        headers=headers,
        json={
            "name": "Core Router",
            "hostname": "core-rtr-01",
            "device_type": "router",
            "management_ip": "10.0.0.1",
            "status": "online",
            "branch_id": branch["id"],
            "initial_port_count": 4,
        },
    ).json()
    switch = client.post(
        "/api/v1/devices",
        headers=headers,
        json={
            "name": "Core Switch",
            "hostname": "core-sw-01",
            "device_type": "l3_switch",
            "management_ip": "10.0.0.2",
            "status": "online",
            "branch_id": branch["id"],
            "department_id": lab["id"],
            "initial_port_count": 24,
        },
    ).json()

    rtr_ports = client.get(f"/api/v1/devices/{router['id']}/interfaces", headers=headers).json()
    sw_ports = client.get(f"/api/v1/devices/{switch['id']}/interfaces", headers=headers).json()
    assert len(rtr_ports) == 4
    assert len(sw_ports) == 24

    # Port-to-port connection trace
    conn = client.post(
        "/api/v1/connections",
        headers=headers,
        json={
            "source_device_id": router["id"],
            "source_interface_id": rtr_ports[0]["id"],
            "target_device_id": switch["id"],
            "target_interface_id": sw_ports[23]["id"],
            "connection_type": "fiber",
            "cable_type": "OM4",
            "cable_id": "FBR-101",
            "speed_mbps": 10000,
            "label": "10G Core Uplink",
        },
    ).json()
    assert "Core Router" in conn["path_display"]
    assert "Core Switch" in conn["path_display"]

    # Encrypted config snapshot + document upload
    cfg_res = client.post(
        f"/api/v1/devices/{router['id']}/configs",
        headers=headers,
        json={"config_type": "running", "content": "hostname core-rtr-01\ninterface Gi0/1", "version_tag": "v1.0"},
    )
    assert cfg_res.status_code == 201

    doc_res = client.post(
        f"/api/v1/devices/{router['id']}/documents",
        headers=headers,
        data={"title": "Rack Diagram Notes"},
        files={"file": ("rack.txt", b"U42 Core Router", "text/plain")},
    )
    assert doc_res.status_code == 201
    doc_id = doc_res.json()["id"]
    dl = client.get(f"/api/v1/devices/{router['id']}/documents/{doc_id}/download", headers=headers)
    assert dl.status_code == 200
    assert dl.content == b"U42 Core Router"

    detail = client.get(f"/api/v1/devices/{router['id']}", headers=headers).json()
    assert len(detail["configs"]) == 1
    assert "hostname core-rtr-01" in detail["configs"][0]["content"]
    assert len(detail["documents"]) == 1
    assert len(detail["connections"]) == 1

    # Diagram save, version history & restore
    diag = client.post(
        "/api/v1/diagrams",
        headers=headers,
        json={
            "name": "Campus Core",
            "diagram_type": "logical",
            "nodes_json": [{"id": router["id"], "position": {"x": 0, "y": 0}, "data": {"label": "Core Router"}}],
            "edges_json": [],
        },
    ).json()
    assert diag["current_version"] == 1

    v2 = client.patch(
        f"/api/v1/diagrams/{diag['id']}",
        headers=headers,
        json={
            "nodes_json": [
                {"id": router["id"], "position": {"x": 0, "y": 0}, "data": {"label": "Core Router"}},
                {"id": switch["id"], "position": {"x": 200, "y": 200}, "data": {"label": "Core Switch"}},
            ],
            "save_version": True,
            "change_note": "Added Core Switch",
        },
    ).json()
    assert v2["current_version"] == 2
    assert len(v2["nodes_json"]) == 2

    restored = client.post(
        f"/api/v1/diagrams/{diag['id']}/versions/1/restore",
        headers=headers,
    ).json()
    assert restored["current_version"] == 3
    assert len(restored["nodes_json"]) == 1

    versions = client.get(f"/api/v1/diagrams/{diag['id']}/versions", headers=headers).json()
    assert len(versions) == 3

    summary = client.get("/api/v1/dashboard/summary", headers=headers).json()
    assert summary["total_devices"] == 2
    assert summary["online_devices"] == 2
    assert summary["network_availability_percent"] == 100.0
    assert summary["total_branches"] == 1
    assert summary["total_buildings"] == 1
    assert summary["total_floors"] == 1
    assert summary["total_departments"] == 1
    assert summary["total_connections"] == 1
