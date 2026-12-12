from datetime import UTC, datetime, timedelta


def _setup_org(client, mode="production"):
    reg = client.post(
        "/api/v1/auth/register-organization",
        json={
            "organization_name": f"MonCorp-{mode}",
            "admin_full_name": "Mon Admin",
            "admin_email": f"mon-{mode}@corp.io",
            "password": "StrongPassword!123",
            "environment_mode": mode,
        },
    )
    assert reg.status_code == 201
    return {"Authorization": f"Bearer {reg.json()['access_token']}"}


def test_monitoring_alert_rules_maintenance_and_incidents(client):
    headers = _setup_org(client, "production")

    dev = client.post(
        "/api/v1/devices",
        headers=headers,
        json={"name": "Core-RTR-Mon", "device_type": "router", "management_ip": "10.50.0.1"},
    ).json()

    col = client.post("/api/v1/collectors", headers=headers, json={"name": "Mon-Collector"}).json()
    agent_headers = {
        "X-Collector-Id": col["agent_identifier"],
        "X-Collector-Token": col["plaintext_token"],
    }

    # Alert rule: CPU > 85% critical & auto-create incident
    rule = client.post(
        "/api/v1/alerts/rules",
        headers=headers,
        json={
            "name": "High Router CPU",
            "alert_type": "high_cpu",
            "metric_name": "cpu_percent",
            "operator": "gt",
            "threshold": 85.0,
            "severity": "critical",
            "auto_create_incident": True,
        },
    )
    assert rule.status_code == 201

    # Collector ingests CPU=94.5% -> triggers critical alert + auto-incident + notification
    ingest = client.post(
        "/api/v1/collectors/agent/metrics",
        headers=agent_headers,
        json={
            "metrics": [
                {
                    "device_id": dev["id"],
                    "status": "warning",
                    "cpu_percent": 94.5,
                    "memory_percent": 68.0,
                    "bandwidth_in_bps": 450_000_000,
                    "bandwidth_out_bps": 220_000_000,
                    "latency_ms": 12.4,
                    "packet_loss_percent": 0.0,
                    "temperature_c": 52.0,
                    "uptime_seconds": 9999,
                }
            ]
        },
    )
    assert ingest.status_code == 200
    assert ingest.json()["alerts_triggered"] == 1

    overview = client.get("/api/v1/monitoring/overview", headers=headers).json()
    assert overview["devices"][0]["cpu_percent"] == 94.5

    hist = client.get(f"/api/v1/monitoring/devices/{dev['id']}/history?window=daily", headers=headers).json()
    assert len(hist) == 1

    alerts = client.get("/api/v1/alerts", headers=headers).json()
    assert len(alerts) == 1
    assert alerts[0]["status"] == "open"

    incidents = client.get("/api/v1/incidents", headers=headers).json()
    assert len(incidents) == 1
    inc_id = incidents[0]["id"]

    # Add troubleshooting note and escalate incident
    client.post(
        f"/api/v1/incidents/{inc_id}/comments",
        headers=headers,
        json={"comment_type": "troubleshooting", "body": "Checking BGP churn on Gi0/1"},
    )
    esc = client.post(f"/api/v1/incidents/{inc_id}/escalate", headers=headers).json()
    assert esc["status"] == "escalated"
    assert esc["escalation_level"] == 1

    summary = client.get("/api/v1/dashboard/summary", headers=headers).json()
    assert summary["active_incidents"] == 1
    assert summary["critical_alerts"] == 1

    # Schedule maintenance window -> subsequent CPU spike must be suppressed!
    now = datetime.now(UTC)
    win = client.post(
        "/api/v1/alerts/maintenance",
        headers=headers,
        json={
            "device_id": dev["id"],
            "title": "IOS-XE Upgrade",
            "starts_at": (now - timedelta(minutes=5)).isoformat(),
            "ends_at": (now + timedelta(minutes=30)).isoformat(),
        },
    )
    assert win.status_code == 201

    client.post(
        "/api/v1/collectors/agent/metrics",
        headers=agent_headers,
        json={"metrics": [{"device_id": dev["id"], "status": "warning", "cpu_percent": 99.0}]},
    )
    all_alerts = client.get("/api/v1/alerts", headers=headers).json()
    assert any(a["status"] == "suppressed" for a in all_alerts)


def test_encrypted_backups_diff_approval_and_restore(client):
    headers = _setup_org(client, "production")

    dev = client.post(
        "/api/v1/devices",
        headers=headers,
        json={"name": "Dist-SW-Backup", "device_type": "l3_switch", "management_ip": "10.60.0.2"},
    ).json()

    b1 = client.post(
        "/api/v1/backups",
        headers=headers,
        json={
            "device_id": dev["id"],
            "config_type": "running",
            "content": "hostname Dist-SW\nvlan 10\n name Corp",
            "backup_method": "manual",
        },
    )
    assert b1.status_code == 201
    b1_data = b1.json()
    assert b1_data["version_number"] == 1

    b2 = client.post(
        "/api/v1/backups",
        headers=headers,
        json={
            "device_id": dev["id"],
            "config_type": "running",
            "content": "hostname Dist-SW\nvlan 10\n name Corp\nvlan 20\n name Lab",
            "backup_method": "scheduled",
        },
    )
    assert b2.status_code == 201
    b2_data = b2.json()
    assert b2_data["has_changes_from_previous"] is True

    # Scheduled drift triggers unexpected_config_change alert
    alerts = client.get("/api/v1/alerts", headers=headers).json()
    assert any(a["alert_type"] == "unexpected_config_change" for a in alerts)

    # Download & compare
    dl = client.get(f"/api/v1/backups/{b1_data['id']}/download", headers=headers)
    assert dl.status_code == 200
    assert "vlan 10" in dl.text

    diff = client.get(
        f"/api/v1/backups/compare?left_id={b1_data['id']}&right_id={b2_data['id']}",
        headers=headers,
    ).json()
    assert diff["has_differences"] is True
    assert "+vlan 20" in diff["diff"]

    # Submit restore change request -> must NOT apply before approval
    chg = client.post(
        "/api/v1/changes",
        headers=headers,
        json={
            "device_id": dev["id"],
            "request_type": "restore",
            "config_type": "running",
            "title": "Rollback to v1 config",
            "target_backup_id": b1_data["id"],
        },
    ).json()
    assert chg["status"] == "pending_approval"

    blocked_apply = client.post(f"/api/v1/changes/{chg['id']}/apply", headers=headers)
    assert blocked_apply.status_code == 403

    approved = client.post(
        f"/api/v1/changes/{chg['id']}/decide",
        headers=headers,
        json={"decision": "approved", "comment": "Approved for maintenance window"},
    ).json()
    assert approved["status"] == "approved"

    applied = client.post(f"/api/v1/changes/{chg['id']}/apply", headers=headers).json()
    assert applied["status"] == "applied"

    detail = client.get(f"/api/v1/devices/{dev['id']}", headers=headers).json()
    assert len(detail["configs"]) == 1
    assert "vlan 10" in detail["configs"][0]["content"]
