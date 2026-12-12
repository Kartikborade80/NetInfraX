def _setup_org(client, environment_mode="production"):
    reg = client.post(
        "/api/v1/auth/register-organization",
        json={
            "organization_name": f"NetOps-{environment_mode}",
            "admin_full_name": "Ops Admin",
            "admin_email": f"ops-{environment_mode}@netops.io",
            "password": "StrongPassword!123",
            "environment_mode": environment_mode,
        },
    )
    assert reg.status_code == 201
    return {"Authorization": f"Bearer {reg.json()['access_token']}"}


def test_collector_registration_agent_ingest_topology_and_diff(client):
    headers = _setup_org(client, "production")

    # Register Local Collector -> receives token once
    col = client.post(
        "/api/v1/collectors",
        headers=headers,
        json={"name": "HQ-Branch-Collector"},
    )
    assert col.status_code == 201
    col_data = col.json()
    agent_headers = {
        "X-Collector-Id": col_data["agent_identifier"],
        "X-Collector-Token": col_data["plaintext_token"],
    }

    # Agent sends heartbeat -> online
    hb = client.post(
        "/api/v1/collectors/agent/heartbeat",
        headers=agent_headers,
        json={"host_ip": "10.0.0.50", "host_os": "Linux 6.8", "queued_offline_events": 0},
    )
    assert hb.status_code == 200
    assert hb.json()["status"] == "online"

    summary = client.get("/api/v1/dashboard/summary", headers=headers).json()
    assert summary["active_collectors"] == 1

    # Create authorized CIDR scope & queue discovery run
    scope = client.post(
        "/api/v1/discovery/scopes",
        headers=headers,
        json={"name": "HQ LAN", "collector_id": col_data["id"], "cidr_ranges": ["10.10.0.0/24"]},
    ).json()
    run = client.post(f"/api/v1/discovery/scopes/{scope['id']}/run", headers=headers).json()
    assert run["status"] == "queued"

    # Collector polls tasks & ingests discovered devices + 1 uncertain LLDP link
    tasks = client.get("/api/v1/collectors/agent/tasks", headers=agent_headers).json()
    assert len(tasks["discovery_runs"]) == 1

    ingest = client.post(
        f"/api/v1/collectors/agent/discovery/{run['id']}/ingest",
        headers=agent_headers,
        json={
            "devices": [
                {
                    "name": "HQ-RTR-01",
                    "hostname": "hq-rtr-01",
                    "device_type": "router",
                    "manufacturer": "Cisco",
                    "management_ip": "10.10.0.1",
                    "status": "online",
                    "interfaces": [{"port_number": 1, "port_name": "Gi0/1", "status": "up"}],
                },
                {
                    "name": "HQ-SW-01",
                    "hostname": "hq-sw-01",
                    "device_type": "l3_switch",
                    "manufacturer": "Juniper",
                    "management_ip": "10.10.0.2",
                    "status": "online",
                    "interfaces": [{"port_number": 24, "port_name": "ge-0/0/24", "status": "up"}],
                },
            ],
            "neighbors": [
                {
                    "local_hostname": "hq-rtr-01",
                    "local_port": "Gi0/1",
                    "remote_hostname": "hq-sw-01",
                    "remote_ip": "10.10.0.2",
                    "remote_port": None,
                    "protocol": "lldp",
                    "verified": False,
                }
            ],
        },
    )
    assert ingest.status_code == 200
    assert ingest.json()["new_devices"] == 2
    assert ingest.json()["unverified_links"] == 1

    runs = client.get("/api/v1/discovery/runs", headers=headers).json()
    neighbor_id = runs[0]["neighbors"][0]["id"]

    # Engineer verifies uncertain link -> creates real connection
    ver = client.post(
        f"/api/v1/discovery/neighbors/{neighbor_id}/verify?decision=verified",
        headers=headers,
    )
    assert ver.status_code == 200

    # Generate topology diagram & compare with empty manual diagram
    diag = client.post(f"/api/v1/discovery/runs/{run['id']}/generate-topology", headers=headers).json()
    assert len(diag["nodes_json"]) == 2
    assert len(diag["edges_json"]) == 1

    manual_diag = client.post(
        "/api/v1/diagrams",
        headers=headers,
        json={"name": "Empty Manual", "diagram_type": "logical"},
    ).json()
    diff = client.get(
        f"/api/v1/discovery/runs/{run['id']}/compare-diagram/{manual_diag['id']}",
        headers=headers,
    ).json()
    assert len(diff["missing_from_diagram_device_ids"]) == 2


def test_troubleshooting_path_impact_and_ssh_approval_gate(client):
    headers = _setup_org(client, "lab")

    rtr = client.post(
        "/api/v1/devices",
        headers=headers,
        json={"name": "Edge-Router", "device_type": "router", "management_ip": "10.250.0.1", "status": "online"},
    ).json()
    sw = client.post(
        "/api/v1/devices",
        headers=headers,
        json={"name": "Lab-Switch", "device_type": "l2_switch", "management_ip": "10.250.0.2", "status": "online"},
    ).json()
    ap = client.post(
        "/api/v1/devices",
        headers=headers,
        json={"name": "Lab-AP", "device_type": "wireless_ap", "management_ip": "10.250.0.3", "status": "online"},
    ).json()

    client.post(
        "/api/v1/connections",
        headers=headers,
        json={"source_device_id": rtr["id"], "target_device_id": sw["id"], "connection_type": "fiber"},
    )
    client.post(
        "/api/v1/connections",
        headers=headers,
        json={"source_device_id": sw["id"], "target_device_id": ap["id"], "connection_type": "ethernet"},
    )

    # Path trace rtr -> ap
    path = client.get(
        f"/api/v1/troubleshooting/path?source_device_id={rtr['id']}&target_device_id={ap['id']}",
        headers=headers,
    ).json()
    assert path["reachable"] is True
    assert path["hop_count"] == 2

    # Impact analysis if switch fails -> ap loses upstream reachability
    impact = client.get(f"/api/v1/troubleshooting/impact/{sw['id']}", headers=headers).json()
    impacted_names = [d["name"] for d in impact["impacted_devices"]]
    assert "Lab-AP" in impacted_names

    # Vault stores credentials encrypted and never returns plaintext secrets
    cred = client.put(
        f"/api/v1/devices/{rtr['id']}/credentials",
        headers=headers,
        json={"username": "netops", "password": "SuperSecretPassword!", "ssh_port": 22},
    ).json()
    assert cred["configured"] is True
    assert cred["has_password"] is True
    assert "SuperSecretPassword" not in str(cred)

    # SSH session & critical command approval gate
    sess = client.post(
        "/api/v1/ssh/sessions",
        headers=headers,
        json={"device_id": rtr["id"], "timeout_minutes": 15, "read_only": False},
    ).json()
    show_res = client.post(
        f"/api/v1/ssh/sessions/{sess['id']}/command",
        headers=headers,
        json={"command": "show version"},
    ).json()
    assert show_res["blocked"] is False
    assert "ISOLATED LAB" in show_res["output"]

    # Critical command blocked without approval confirmation
    crit_blocked = client.post(
        f"/api/v1/ssh/sessions/{sess['id']}/command",
        headers=headers,
        json={"command": "configure terminal", "approval_confirmed": False},
    ).json()
    assert crit_blocked["blocked"] is True
    assert crit_blocked["requires_approval"] is True

    # Approved critical command allowed for org_admin (configs:approve)
    crit_ok = client.post(
        f"/api/v1/ssh/sessions/{sess['id']}/command",
        headers=headers,
        json={"command": "configure terminal", "approval_confirmed": True},
    ).json()
    assert crit_ok["blocked"] is False
    assert len(client.get("/api/v1/discovery/vendors", headers=headers).json()["vendors"]) == 10
