def _setup_org(client):
    reg = client.post(
        "/api/v1/auth/register-organization",
        json={
            "organization_name": "InfraCorp",
            "admin_full_name": "Infra Admin",
            "admin_email": "admin@infracorp.io",
            "password": "StrongPassword!123",
        },
    )
    assert reg.status_code == 201
    return {"Authorization": f"Bearer {reg.json()['access_token']}"}


def test_racks_collision_and_front_rear_views(client):
    headers = _setup_org(client)

    rack = client.post(
        "/api/v1/racks",
        headers=headers,
        json={"name": "DC-Rack-A1", "code": "R-A1", "total_units": 42, "power_capacity_watts": 8000},
    ).json()
    assert rack["available_units"] == 42

    # Mount 2U core switch on front U40-U41
    item1 = client.post(
        f"/api/v1/racks/{rack['id']}/items",
        headers=headers,
        json={
            "label": "Core-SW-1",
            "item_type": "l3_switch",
            "u_start": 40,
            "u_height": 2,
            "mounting_side": "front",
            "power_draw_watts": 450,
        },
    )
    assert item1.status_code == 201

    # Overlapping front slot U41 must conflict (409)
    collision = client.post(
        f"/api/v1/racks/{rack['id']}/items",
        headers=headers,
        json={"label": "Blocked-Patch", "item_type": "patch_panel", "u_start": 41, "u_height": 1, "mounting_side": "front"},
    )
    assert collision.status_code == 409

    # Rear PDU on U40-U41 is allowed when front is occupied (opposite side)
    rear_ok = client.post(
        f"/api/v1/racks/{rack['id']}/items",
        headers=headers,
        json={"label": "Rear-PDU-1", "item_type": "pdu", "u_start": 40, "u_height": 2, "mounting_side": "rear", "power_draw_watts": 50},
    )
    assert rear_ok.status_code == 201

    fetched = client.get(f"/api/v1/racks/{rack['id']}", headers=headers).json()
    assert fetched["used_units"] == 2
    assert fetched["available_units"] == 40
    assert fetched["total_power_draw_watts"] == 500


def test_assets_qr_scan_and_maintenance_history(client):
    headers = _setup_org(client)

    dev = client.post(
        "/api/v1/devices",
        headers=headers,
        json={"name": "Edge-FW-01", "device_type": "firewall", "management_ip": "10.1.0.1"},
    ).json()

    asset = client.post(
        "/api/v1/assets",
        headers=headers,
        json={
            "asset_tag": "AST-FW-001",
            "device_id": dev["id"],
            "device_name": "Edge-FW-01",
            "device_type": "firewall",
            "manufacturer": "Fortinet",
            "model_number": "FG-100F",
            "serial_number": "FG100F-998877",
            "purchase_cost": 3200.0,
            "lifecycle_status": "deployed",
        },
    )
    assert asset.status_code == 201
    asset_data = asset.json()
    qr_token = asset_data["qr_token"]
    assert qr_token.startswith("NXA-")

    hist = client.post(
        f"/api/v1/assets/{asset_data['id']}/history",
        headers=headers,
        json={"record_type": "maintenance", "summary": "Replaced redundant PSU fan", "cost": 150.0},
    )
    assert hist.status_code == 201

    scanned = client.get(f"/api/v1/assets/scan/{qr_token}", headers=headers)
    assert scanned.status_code == 200
    body = scanned.json()
    assert body["asset"]["asset_tag"] == "AST-FW-001"
    assert body["device"]["id"] == dev["id"]
    assert len(body["asset"]["history_records"]) == 1


def test_ipam_ipv4_ipv6_duplicates_dhcp_and_csv_export(client):
    headers = _setup_org(client)

    subnet = client.post(
        "/api/v1/ipam/subnets",
        headers=headers,
        json={"name": "Corp LAN", "cidr": "192.168.10.0/24", "gateway": "192.168.10.1", "vlan_number": 10},
    ).json()
    assert subnet["total_hosts"] == 254

    v6 = client.post(
        "/api/v1/ipam/subnets",
        headers=headers,
        json={"name": "Corp IPv6", "cidr": "2001:db8:10::/64"},
    ).json()
    assert v6["ip_version"] == 6

    # Reject out-of-range IP
    bad_ip = client.post(
        "/api/v1/ipam/ips",
        headers=headers,
        json={"subnet_id": subnet["id"], "ip_address": "10.0.0.5", "status": "assigned"},
    )
    assert bad_ip.status_code == 400

    # Allocate & trigger duplicate detection
    ip1 = client.post(
        "/api/v1/ipam/ips",
        headers=headers,
        json={"subnet_id": subnet["id"], "ip_address": "192.168.10.20", "status": "assigned", "hostname": "srv-1"},
    )
    assert ip1.status_code == 201

    ip_dup = client.post(
        "/api/v1/ipam/ips",
        headers=headers,
        json={"subnet_id": subnet["id"], "ip_address": "192.168.10.20", "status": "observed", "hostname": "rogue-1"},
    )
    assert ip_dup.status_code == 201
    assert ip_dup.json()["is_duplicate"] is True

    dups = client.get("/api/v1/ipam/duplicates", headers=headers).json()
    assert "192.168.10.20" in dups["duplicate_ipam_ips"]

    avail = client.get(f"/api/v1/ipam/subnets/{subnet['id']}/available", headers=headers).json()
    assert "192.168.10.2" in avail["available_ips"]
    assert "192.168.10.1" not in avail["available_ips"]

    dhcp = client.post(
        "/api/v1/ipam/dhcp",
        headers=headers,
        json={
            "subnet_id": subnet["id"],
            "scope_name": "Corp-Scope-10",
            "range_start": "192.168.10.100",
            "range_end": "192.168.10.200",
        },
    )
    assert dhcp.status_code == 201

    csv_res = client.get("/api/v1/ipam/export", headers=headers)
    assert csv_res.status_code == 200
    assert "192.168.10.20" in csv_res.text


def test_vlans_ports_diff_and_dashboard_metrics(client):
    headers = _setup_org(client)

    sw = client.post(
        "/api/v1/devices",
        headers=headers,
        json={"name": "Dist-SW-1", "device_type": "l2_switch", "status": "online"},
    ).json()

    # Create access port on VLAN 20 and trunk port allowing VLANs 20, 30
    client.post(
        f"/api/v1/devices/{sw['id']}/interfaces",
        headers=headers,
        json={"port_number": 1, "port_name": "Gi1/0/1", "mode": "access", "vlan_id": 20, "status": "up"},
    )
    client.post(
        f"/api/v1/devices/{sw['id']}/interfaces",
        headers=headers,
        json={"port_number": 24, "port_name": "Gi1/0/24", "mode": "trunk", "vlan_id": 1, "allowed_vlans": [20, 30], "status": "up"},
    )

    vlan20 = client.post(
        "/api/v1/vlans",
        headers=headers,
        json={"vlan_id": 20, "name": "Engineering-Lab", "status": "active"},
    ).json()

    detail = client.get(f"/api/v1/vlans/{vlan20['id']}", headers=headers).json()
    assert len(detail["access_ports"]) == 1
    assert len(detail["trunk_ports"]) == 1
    assert len(detail["diagram"]["nodes"]) == 1

    # Compare documented vs actual: VLAN 20 matched, VLAN 30 undocumented_observed
    diff = client.get("/api/v1/vlans/compare/diff", headers=headers).json()["items"]
    by_vid = {item["vlan_id"]: item for item in diff}
    assert by_vid[20]["state"] == "matched"
    assert by_vid[30]["state"] == "undocumented_observed"

    # Propose & approve VLAN change
    prop = client.post(
        f"/api/v1/vlans/{vlan20['id']}/proposals",
        headers=headers,
        json={
            "device_id": sw["id"],
            "change_summary": "Add VLAN 20 to Gi1/0/2",
            "proposed_commands": "interface Gi1/0/2\n switchport mode access\n switchport access vlan 20",
        },
    ).json()
    approved = client.patch(
        f"/api/v1/vlans/proposals/{prop['id']}?decision=approved",
        headers=headers,
    ).json()
    assert approved["status"] == "approved"

    summary = client.get("/api/v1/dashboard/summary", headers=headers).json()
    assert summary["total_vlans"] == 1
