"""The shipment status state machine."""

import pytest

from conftest import advance, create


def test_created_to_picked_up(client, customer):
    shipment = create(client, customer)
    body = advance(client, customer, shipment["id"], "picked_up")
    assert body["status"] == "picked_up"
    assert body["picked_up_at"]
    assert [entry["status"] for entry in body["history"]] == ["created", "picked_up"]


def test_full_happy_path_to_delivered(client, customer):
    shipment = create(client, customer)
    body = advance(client, customer, shipment["id"], "picked_up", "in_transit", "out_for_delivery", "delivered")
    assert body["status"] == "delivered"
    assert body["delivered_at"]
    assert len(body["history"]) == 5


def test_skipping_a_step_is_rejected(client, customer):
    shipment = create(client, customer)
    response = client.patch(f"/shipments/{shipment['id']}/status", json={"status": "in_transit"}, headers=customer)
    assert response.status_code == 409
    assert "created" in response.json()["detail"]


def test_note_is_kept_in_history(client, customer):
    shipment = create(client, customer)
    response = client.patch(
        f"/shipments/{shipment['id']}/status",
        json={"status": "picked_up", "note": "collected by courier"},
        headers=customer,
    )
    assert response.json()["history"][-1]["note"] == "collected by courier"


def test_exception_can_resume_to_in_transit(client, customer):
    shipment = create(client, customer)
    advance(client, customer, shipment["id"], "picked_up", "in_transit", "exception")
    body = advance(client, customer, shipment["id"], "in_transit")
    assert body["status"] == "in_transit"


def test_cancel_from_created(client, customer):
    shipment = create(client, customer)
    body = client.post(f"/shipments/{shipment['id']}/cancel", headers=customer).json()
    assert body["status"] == "cancelled"
    assert body["cancelled_at"]


def test_cancel_delivered_is_rejected(client, customer):
    shipment = create(client, customer)
    advance(client, customer, shipment["id"], "picked_up", "in_transit", "out_for_delivery", "delivered")
    assert client.post(f"/shipments/{shipment['id']}/cancel", headers=customer).status_code == 409


def test_other_customer_cannot_change_status(client, customer, customer2):
    shipment = create(client, customer)
    response = client.patch(f"/shipments/{shipment['id']}/status", json={"status": "picked_up"}, headers=customer2)
    assert response.status_code == 403


@pytest.mark.xfail(strict=True, reason="BUG-003: a delivered shipment can be moved back to in_transit")
def test_delivered_cannot_be_reopened(client, customer):
    shipment = create(client, customer)
    advance(client, customer, shipment["id"], "picked_up", "in_transit", "out_for_delivery", "delivered")
    response = client.patch(f"/shipments/{shipment['id']}/status", json={"status": "in_transit"}, headers=customer)
    assert response.status_code == 409, response.text


@pytest.mark.xfail(strict=True, reason="BUG-004: a shipment out for delivery can still be cancelled")
def test_cancel_out_for_delivery_is_rejected(client, customer):
    shipment = create(client, customer)
    advance(client, customer, shipment["id"], "picked_up", "in_transit", "out_for_delivery")
    response = client.post(f"/shipments/{shipment['id']}/cancel", headers=customer)
    assert response.status_code == 409, response.text


@pytest.mark.xfail(strict=True, reason="BUG-013: an unknown status returns 500 instead of 422")
def test_unknown_status_returns_422(client, customer):
    shipment = create(client, customer)
    response = client.patch(f"/shipments/{shipment['id']}/status", json={"status": "shipped"}, headers=customer)
    assert response.status_code == 422, response.text
