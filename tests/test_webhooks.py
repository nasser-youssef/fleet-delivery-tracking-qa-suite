"""Webhook subscriptions and delivery retries."""

import pytest

from conftest import create


def test_subscribe_returns_201(client, admin):
    response = client.post("/webhooks/subscriptions", json={"url": "https://hooks.example.com/fleet"}, headers=admin)
    assert response.status_code == 201
    assert response.json()["id"].startswith("WH-")


def test_plain_http_url_is_rejected(client, admin):
    response = client.post("/webhooks/subscriptions", json={"url": "http://hooks.example.com/fleet"}, headers=admin)
    assert response.status_code == 422


def test_customer_cannot_subscribe(client, customer):
    response = client.post("/webhooks/subscriptions", json={"url": "https://hooks.example.com/x"}, headers=customer)
    assert response.status_code == 403


def test_status_change_is_dispatched(client, admin, customer):
    client.post("/webhooks/subscriptions", json={"url": "https://hooks.example.com/fleet"}, headers=admin)
    shipment = create(client, customer)
    client.patch(f"/shipments/{shipment['id']}/status", json={"status": "picked_up"}, headers=customer)
    body = client.get("/webhooks/deliveries", headers=admin).json()
    assert body["count"] >= 1
    assert body["items"][0]["event"] == "shipment.picked_up"


def test_unsubscribe_stops_deliveries(client, admin, customer):
    created = client.post("/webhooks/subscriptions", json={"url": "https://hooks.example.com/fleet"}, headers=admin).json()
    client.delete(f"/webhooks/subscriptions/{created['id']}", headers=admin)
    shipment = create(client, customer)
    client.patch(f"/shipments/{shipment['id']}/status", json={"status": "picked_up"}, headers=customer)
    assert client.get("/webhooks/deliveries", headers=admin).json()["count"] == 0


@pytest.mark.xfail(strict=True, reason="BUG-014: retries continue after a successful delivery")
def test_retries_stop_after_the_first_success(client, admin, customer):
    client.post("/webhooks/subscriptions", json={"url": "https://hooks.example.com/fleet"}, headers=admin)
    shipment = create(client, customer)
    client.patch(f"/shipments/{shipment['id']}/status", json={"status": "picked_up"}, headers=customer)
    items = client.get("/webhooks/deliveries", headers=admin).json()["items"]
    assert max(item["attempt"] for item in items) == 3, items
