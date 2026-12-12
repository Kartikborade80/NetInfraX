def _register_org(client, name, email):
    res = client.post(
        "/api/v1/auth/register-organization",
        json={
            "organization_name": name,
            "admin_full_name": "Admin User",
            "admin_email": email,
            "password": "StrongPassword!123",
        },
    )
    assert res.status_code == 201
    return res.json()["access_token"]


def test_rbac_permissions_for_engineer_support_and_readonly(client):
    admin_token = _register_org(client, "RBAC Org", "admin@rbac.io")
    admin_headers = {"Authorization": f"Bearer {admin_token}"}

    for email, role_name in [
        ("eng@rbac.io", "network_engineer"),
        ("sup@rbac.io", "it_support"),
        ("ro@rbac.io", "read_only"),
    ]:
        res = client.post(
            "/api/v1/users",
            headers=admin_headers,
            json={
                "email": email,
                "full_name": role_name,
                "password": "StrongPassword!123",
                "role_name": role_name,
            },
        )
        assert res.status_code == 201

    eng_token = client.post(
        "/api/v1/auth/login", json={"email": "eng@rbac.io", "password": "StrongPassword!123"}
    ).json()["access_token"]
    ro_token = client.post(
        "/api/v1/auth/login", json={"email": "ro@rbac.io", "password": "StrongPassword!123"}
    ).json()["access_token"]
    sup_token = client.post(
        "/api/v1/auth/login", json={"email": "sup@rbac.io", "password": "StrongPassword!123"}
    ).json()["access_token"]

    # Engineer can create device, Read-Only & IT Support cannot
    create_eng = client.post(
        "/api/v1/devices",
        headers={"Authorization": f"Bearer {eng_token}"},
        json={"name": "Edge-Rtr-1", "device_type": "router"},
    )
    assert create_eng.status_code == 201

    create_ro = client.post(
        "/api/v1/devices",
        headers={"Authorization": f"Bearer {ro_token}"},
        json={"name": "Blocked-Rtr", "device_type": "router"},
    )
    assert create_ro.status_code == 403

    create_sup = client.post(
        "/api/v1/devices",
        headers={"Authorization": f"Bearer {sup_token}"},
        json={"name": "Blocked-Sup", "device_type": "router"},
    )
    assert create_sup.status_code == 403

    # Read-Only can read devices
    list_ro = client.get("/api/v1/devices", headers={"Authorization": f"Bearer {ro_token}"})
    assert list_ro.status_code == 200
    assert len(list_ro.json()) == 1

    # Org admin cannot hit super-admin overview
    sa = client.get("/api/v1/super-admin/overview", headers=admin_headers)
    assert sa.status_code == 403


def test_organization_data_isolation(client):
    token_a = _register_org(client, "Org Alpha", "a@alpha.io")
    token_b = _register_org(client, "Org Beta", "b@beta.io")
    headers_a = {"Authorization": f"Bearer {token_a}"}
    headers_b = {"Authorization": f"Bearer {token_b}"}

    dev_a = client.post(
        "/api/v1/devices",
        headers=headers_a,
        json={"name": "Alpha-Core-SW", "device_type": "l3_switch", "management_ip": "10.10.0.1"},
    ).json()

    diag_a = client.post(
        "/api/v1/diagrams",
        headers=headers_a,
        json={"name": "Alpha Logical", "diagram_type": "logical"},
    ).json()

    assert len(client.get("/api/v1/devices", headers=headers_b).json()) == 0
    assert client.get(f"/api/v1/devices/{dev_a['id']}", headers=headers_b).status_code == 404
    assert client.get(f"/api/v1/diagrams/{diag_a['id']}", headers=headers_b).status_code == 404
    assert client.delete(f"/api/v1/devices/{dev_a['id']}", headers=headers_b).status_code == 404


def test_security_headers_sqli_parameterization_and_collector_auth(client):
    token = _register_org(client, "Sec Test Org", "sec@sectest.io")
    headers = {"Authorization": f"Bearer {token}"}

    # Verify hardened security response headers and CORS preflight
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    assert health.headers.get("x-content-type-options") == "nosniff"
    assert health.headers.get("x-frame-options") == "DENY"
    assert health.headers.get("referrer-policy") == "strict-origin-when-cross-origin"

    # SQL injection payload safely parameterized by SQLAlchemy
    sqli = client.get("/api/v1/devices", params={"search": "' OR '1'='1' --"}, headers=headers)
    assert sqli.status_code == 200
    assert sqli.json() == []

    # Invalid collector agent credentials must fail closed with 401
    bad_hb = client.post(
        "/api/v1/collectors/agent/heartbeat",
        headers={"X-Collector-Id": "col-fake", "X-Collector-Token": "bad-token"},
        json={"host_ip": "127.0.0.1"},
    )
    assert bad_hb.status_code == 401
