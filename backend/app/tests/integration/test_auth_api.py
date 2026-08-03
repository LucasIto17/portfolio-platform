def _register_payload(email="pm@example.com"):
    return {
        "email": email,
        "password": "correct-horse-battery",
        "full_name": "Portfolio Manager",
        "organization_name": "Acme Capital",
    }


def test_register_creates_user_as_org_administrator(app_client):
    response = app_client.post("/api/v1/auth/register", json=_register_payload())
    assert response.status_code == 201
    body = response.json()
    assert body["email"] == "pm@example.com"
    assert body["role_name"] == "administrator"
    assert "hashed_password" not in body


def test_register_duplicate_email_rejected(app_client):
    app_client.post("/api/v1/auth/register", json=_register_payload())
    response = app_client.post("/api/v1/auth/register", json=_register_payload())
    assert response.status_code == 409


def test_login_returns_token_pair_and_me_works(app_client):
    app_client.post("/api/v1/auth/register", json=_register_payload())
    login_response = app_client.post(
        "/api/v1/auth/login", json={"email": "pm@example.com", "password": "correct-horse-battery"}
    )
    assert login_response.status_code == 200
    tokens = login_response.json()
    assert "access_token" in tokens and "refresh_token" in tokens

    me_response = app_client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {tokens['access_token']}"}
    )
    assert me_response.status_code == 200
    assert me_response.json()["email"] == "pm@example.com"


def test_login_wrong_password_rejected(app_client):
    app_client.post("/api/v1/auth/register", json=_register_payload())
    response = app_client.post(
        "/api/v1/auth/login", json={"email": "pm@example.com", "password": "wrong-password"}
    )
    assert response.status_code == 401


def test_me_without_token_rejected(app_client):
    response = app_client.get("/api/v1/auth/me")
    assert response.status_code == 401


def test_refresh_issues_new_access_token(app_client):
    app_client.post("/api/v1/auth/register", json=_register_payload())
    login_response = app_client.post(
        "/api/v1/auth/login", json={"email": "pm@example.com", "password": "correct-horse-battery"}
    )
    refresh_token = login_response.json()["refresh_token"]
    refresh_response = app_client.post(
        "/api/v1/auth/refresh", json={"refresh_token": refresh_token}
    )
    assert refresh_response.status_code == 200
    assert "access_token" in refresh_response.json()


def test_health_endpoints(app_client):
    assert app_client.get("/api/v1/health/live").status_code == 200
    assert app_client.get("/api/v1/health/ready").status_code == 200
