"""Idempotent shipment creation with the Idempotency-Key header."""

import pytest

from conftest import payload


def test_same_key_and_body_returns_the_same_shipment(client, customer):
    headers = {**customer, "Idempotency-Key": "abc-123"}
    first = client.post("/shipments", json=payload(), headers=headers)
    second = client.post("/shipments", json=payload(), headers=headers)
    assert first.status_code == 201
    assert second.status_code == 200
    assert first.json()["id"] == second.json()["id"]


def test_without_a_key_every_request_creates_a_shipment(client, customer):
    first = client.post("/shipments", json=payload(), headers=customer)
    second = client.post("/shipments", json=payload(), headers=customer)
    assert first.json()["id"] != second.json()["id"]


def test_key_is_scoped_to_the_customer(client, customer, customer2):
    first = client.post("/shipments", json=payload(), headers={**customer, "Idempotency-Key": "shared-1"})
    second = client.post("/shipments", json=payload(), headers={**customer2, "Idempotency-Key": "shared-1"})
    assert first.status_code == 201
    assert second.status_code == 201
    assert first.json()["id"] != second.json()["id"]


@pytest.mark.xfail(strict=True, reason="BUG-008: a reused key with a different body returns the first shipment")
def test_reused_key_with_a_different_body_is_a_conflict(client, customer):
    headers = {**customer, "Idempotency-Key": "abc-999"}
    client.post("/shipments", json=payload(), headers=headers)
    response = client.post("/shipments", json=payload(weight_kg=12.0), headers=headers)
    assert response.status_code == 409, response.text
