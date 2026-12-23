"""Authentication and token handling."""

import app as fleettrack
from conftest import auth_headers


def test_health_reports_service_version(client):
    body = client.get("/health").json()
    assert body["status"] == "ok"
    assert body["shipments"] == 4


def test_token_issues_bearer_token(client):
    response = client.post("/auth/token", json={"username": "customer", "password": "customer123"})
    assert response.status_code == 200
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] == fleettrack.TOKEN_TTL_SECONDS
    assert body["access_token"].count(".") == 1


def test_token_rejects_wrong_password(client):
    response = client.post("/auth/token", json={"username": "customer", "password": "nope"})
    assert response.status_code == 401


def test_token_rejects_unknown_user(client):
    response = client.post("/auth/token", json={"username": "ghost", "password": "x"})
    assert response.status_code == 401


def test_request_without_token_is_rejected(client):
    assert client.get("/shipments").status_code == 401


def test_request_with_wrong_scheme_is_rejected(client):
    response = client.get("/shipments", headers={"Authorization": "Token abc.def"})
    assert response.status_code == 401


def test_tampered_signature_is_rejected(client):
    token = auth_headers(client, "customer")["Authorization"].split(" ")[1]
    raw, _, _signature = token.partition(".")
    response = client.get("/shipments", headers={"Authorization": f"Bearer {raw}.{'0' * 32}"})
    assert response.status_code == 401


def test_me_returns_role_and_scope(client):
    body = client.get("/me", headers=auth_headers(client, "driver")).json()
    assert body["role"] == "driver"
    assert body["driver_id"] == "D-2001"
