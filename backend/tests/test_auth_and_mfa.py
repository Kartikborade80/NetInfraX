import pyotp


def test_register_production_org_has_zero_dummy_devices(client):
    res = client.post(
        "/api/v1/auth/register-organization",
        json={
            "organization_name": "Acme Corp",
            "industry": "Technology",
            "admin_full_name": "Alice Admin",
            "admin_email": "alice@acme.io",
            "password": "StrongPassword!123",
            "environment_mode": "production",
            "seed_lab_topology": False,
        },
    )
    assert res.status_code == 201, res.text
    data = res.json()
    assert data["access_token"]
    assert data["user"]["role"]["name"] == "org_admin"
    assert data["user"]["organization"]["environment_mode"] == "production"
    assert data["user"]["organization"]["is_demo"] is False

    headers = {"Authorization": f"Bearer {data['access_token']}"}
    summary = client.get("/api/v1/dashboard/summary", headers=headers).json()
    assert summary["total_devices"] == 0
    assert summary["total_diagrams"] == 0
    assert summary["is_demo"] is False


def test_register_lab_org_seeds_clearly_marked_demo_topology(client):
    res = client.post(
        "/api/v1/auth/register-organization",
        json={
            "organization_name": "University NetLab",
            "admin_full_name": "Bob Lab",
            "admin_email": "bob@netlab.edu",
            "password": "StrongPassword!123",
            "environment_mode": "lab",
            "seed_lab_topology": True,
        },
    )
    assert res.status_code == 201
    token = res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    summary = client.get("/api/v1/dashboard/summary", headers=headers).json()
    assert summary["environment_mode"] == "lab"
    assert summary["is_demo"] is True
    assert summary["total_devices"] == 4
    assert summary["total_diagrams"] == 1


def test_login_refresh_logout_and_mfa_flow(client):
    reg = client.post(
        "/api/v1/auth/register-organization",
        json={
            "organization_name": "SecNet Inc",
            "admin_full_name": "Cara Admin",
            "admin_email": "cara@secnet.io",
            "password": "StrongPassword!123",
        },
    ).json()
    headers = {"Authorization": f"Bearer {reg['access_token']}"}

    setup = client.post("/api/v1/auth/mfa/setup", headers=headers).json()
    code = pyotp.TOTP(setup["secret"]).now()
    enable = client.post(
        "/api/v1/auth/mfa/enable",
        headers=headers,
        json={"secret": setup["secret"], "code": code},
    )
    assert enable.status_code == 200
    assert enable.json()["mfa_enabled"] is True

    login_step1 = client.post(
        "/api/v1/auth/login",
        json={"email": "cara@secnet.io", "password": "StrongPassword!123"},
    )
    assert login_step1.status_code == 200
    assert login_step1.json()["mfa_required"] is True
    mfa_token = login_step1.json()["mfa_token"]

    bad_mfa = client.post(
        "/api/v1/auth/mfa/verify",
        json={"mfa_token": mfa_token, "code": "000000"},
    )
    assert bad_mfa.status_code == 401

    good_mfa = client.post(
        "/api/v1/auth/mfa/verify",
        json={"mfa_token": mfa_token, "code": pyotp.TOTP(setup["secret"]).now()},
    )
    assert good_mfa.status_code == 200
    refresh_token = good_mfa.json()["refresh_token"]
    new_access = good_mfa.json()["access_token"]

    rotated = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert rotated.status_code == 200
    rotated_refresh = rotated.json()["refresh_token"]

    # Reusing rotated refresh token must fail
    reused = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh_token})
    assert reused.status_code == 401

    logout = client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {new_access}"},
        json={"refresh_token": rotated_refresh},
    )
    assert logout.status_code == 200

    after_logout = client.post("/api/v1/auth/refresh", json={"refresh_token": rotated_refresh})
    assert after_logout.status_code == 401
