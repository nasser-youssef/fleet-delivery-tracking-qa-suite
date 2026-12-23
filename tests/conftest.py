"""Shared fixtures: a fresh service per test, plus token helpers."""

from __future__ import annotations

import pathlib
import sys

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "service"))

import app as fleettrack  # noqa: E402


@pytest.fixture()
def client():
    fleettrack.STORE = fleettrack.Store()
    with TestClient(fleettrack.app, raise_server_exceptions=False) as test_client:
        yield test_client


def auth_headers(client, username: str, password: str | None = None):
    password = password or {
        "admin": "admin123",
        "customer": "customer123",
        "customer2": "customer123",
        "driver": "driver123",
    }[username]
    response = client.post("/auth/token", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture()
def admin(client):
    return auth_headers(client, "admin")


@pytest.fixture()
def customer(client):
    return auth_headers(client, "customer")


@pytest.fixture()
def customer2(client):
    return auth_headers(client, "customer2")


@pytest.fixture()
def driver(client):
    return auth_headers(client, "driver")


def payload(**overrides):
    data = {
        "reference": "REF-5001",
        "origin": {"city": "Zagazig", "postal_code": "44511", "country": "EG"},
        "destination": {"city": "Cairo", "postal_code": "11511", "country": "EG"},
        "weight_kg": 6.5,
        "service_level": "standard",
        "customer_email": "buyer@example.com",
        "items": [{"sku": "SKU-1", "quantity": 2, "unit_price": 199.0}],
        "pickup_date": "2026-01-05",
    }
    data.update(overrides)
    return data


def create(client, headers, **overrides):
    response = client.post("/shipments", json=payload(**overrides), headers=headers)
    assert response.status_code == 201, response.text
    return response.json()


def advance(client, headers, shipment_id: str, *statuses: str):
    response = None
    for status in statuses:
        response = client.patch(f"/shipments/{shipment_id}/status", json={"status": status}, headers=headers)
        assert response.status_code == 200, response.text
    return response.json() if response else None
