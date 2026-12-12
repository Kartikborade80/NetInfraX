def _setup_topology(client):
    reg = client.post(
        "/api/v1/auth/register-organization",
        json={
            "organization_name": "TwinTech Corp",
            "admin_full_name": "Twin Admin",
            "admin_email": "twin@twintech.io",
            "password": "StrongPassword!123",
            "environment_mode": "lab",
        },
    ).json()
    headers = {"Authorization": f"Bearer {reg['access_token']}"}

    rtr = client.post(
        "/api/v1/devices",
        headers=headers,
        json={"name": "Main-Router", "device_type": "router", "management_ip": "10.90.0.1", "status": "online"},
    ).json()
    sw = client.post(
        "/api/v1/devices",
        headers=headers,
        json={"name": "Core-Switch", "device_type": "l3_switch", "management_ip": "10.90.0.2", "status": "online"},
    ).json()
    lab_pc = client.post(
        "/api/v1/devices",
        headers=headers,
        json={"name": "Lab-Server", "device_type": "server", "management_ip": "10.90.0.10", "status": "offline"},
    ).json()

    client.post(
        f"/api/v1/devices/{sw['id']}/interfaces",
        headers=headers,
        json={"port_number": 10, "port_name": "Gi1/0/10", "mode": "access", "vlan_id": 20, "status": "up"},
    )
    client.post(
        "/api/v1/connections",
        headers=headers,
        json={"source_device_id": rtr["id"], "target_device_id": sw["id"], "connection_type": "fiber"},
    )
    client.post(
        "/api/v1/connections",
        headers=headers,
        json={"source_device_id": sw["id"], "target_device_id": lab_pc["id"], "connection_type": "ethernet"},
    )
    client.post(
        "/api/v1/devices/" + rtr["id"] + "/configs",
        headers=headers,
        json={"config_type": "running", "content": "hostname Main-Router\ninterface Gi0/1\n ip address 10.90.0.1 255.255.255.0"},
    )
    return headers, rtr, sw, lab_pc


def test_ai_rag_assistant_grounded_queries(client):
    headers, rtr, sw, lab_pc = _setup_topology(client)

    q_offline = client.post(
        "/api/v1/ai/ask",
        headers=headers,
        json={"question": "Show all offline network devices"},
    )
    assert q_offline.status_code == 200
    assert "Lab-Server" in q_offline.json()["answer"]
    conv_id = q_offline.json()["conversation_id"]

    q_vlan = client.post(
        "/api/v1/ai/ask",
        headers=headers,
        json={"question": "Show all devices connected to VLAN 20", "conversation_id": conv_id},
    )
    assert "Core-Switch" in q_vlan.json()["answer"]

    q_cfg = client.post(
        "/api/v1/ai/ask",
        headers=headers,
        json={"question": "Explain the configuration of the Main-Router"},
    )
    assert "Main-Router" in q_cfg.json()["answer"]

    convs = client.get("/api/v1/ai/conversations", headers=headers).json()
    assert len(convs) >= 1
    assert len(convs[0]["messages"]) >= 2


def test_digital_twin_what_if_and_reports_pdf_xlsx_csv(client):
    headers, rtr, sw, lab_pc = _setup_topology(client)

    state = client.get("/api/v1/digital-twin/state", headers=headers).json()
    assert state["verified_baseline"]["total_nodes"] == 3
    spof_names = [s["name"] for s in state["verified_baseline"]["single_points_of_failure"]]
    assert "Core-Switch" in spof_names

    # Simulate Core-Switch failing -> Lab-Server impacted (clearly labeled ESTIMATED)
    sim1 = client.post(
        "/api/v1/digital-twin/simulate",
        headers=headers,
        json={"failed_device_ids": [sw["id"]]},
    ).json()
    assert sim1["is_estimated"] is True
    assert "ESTIMATED" in sim1["result_classification"]
    assert any(d["name"] == "Lab-Server" for d in sim1["estimated_impacted_devices"])

    # Add redundant link Main-Router -> Lab-Server in What-If -> Lab-Server stays reachable!
    sim2 = client.post(
        "/api/v1/digital-twin/simulate",
        headers=headers,
        json={
            "failed_device_ids": [sw["id"]],
            "added_redundant_links": [[rtr["id"], lab_pc["id"]]],
        },
    ).json()
    assert len(sim2["estimated_impacted_devices"]) == 0

    # Reports: 14 types, PDF, XLSX, CSV + schedules
    types = client.get("/api/v1/reports/types", headers=headers).json()["types"]
    assert len(types) == 14

    for fmt, prefix in [("csv", b"Name,"), ("xlsx", b"PK"), ("pdf", b"%PDF")]:
        rep = client.post(
            "/api/v1/reports/generate",
            headers=headers,
            json={"report_type": "device_inventory", "export_format": fmt},
        )
        assert rep.status_code == 201
        dl = client.get(f"/api/v1/reports/{rep.json()['id']}/download", headers=headers)
        assert dl.status_code == 200
        assert dl.content.startswith(prefix)

    sched = client.post(
        "/api/v1/reports/schedules",
        headers=headers,
        json={
            "name": "Weekly Handover",
            "report_type": "engineer_handover",
            "export_format": "pdf",
            "cadence": "weekly",
            "recipient_emails": ["lead@twintech.io"],
        },
    )
    assert sched.status_code == 201
