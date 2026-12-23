"""Tracking events on a shipment."""

from datetime import datetime, timedelta, timezone

import pytest

from conftest import advance, create


def event_payload(**overrides):
    data = {
        "code": "scan",
        "description": "arrived at the Cairo hub",
        "occurred_at": "2026-01-06T09:30:00Z",
        "location": "Cairo hub",
    }
    data.update(overrides)
    return data


def test_event_is_recorded(client, customer):
    shipment = create(client, customer)
    response = client.post(f"/shipments/{shipment['id']}/events", json=event_payload(), headers=customer)
    assert response.status_code == 201
    body = response.json()
    assert body["code"] == "scan"
    assert body["id"]


def test_events_come_back_in_chronological_order(client, customer):
    shipment = create(client, customer)
    client.post(f"/shipments/{shipment['id']}/events", json=event_payload(occurred_at="2026-01-07T08:00:00Z"), headers=customer)
    client.post(f"/shipments/{shipment['id']}/events", json=event_payload(occurred_at="2026-01-06T08:00:00Z"), headers=customer)
    body = client.get(f"/shipments/{shipment['id']}/events", headers=customer).json()
    assert body["count"] == 2
    assert [item["occurred_at"] for item in body["items"]] == ["2026-01-06T08:00:00Z", "2026-01-07T08:00:00Z"]


def test_unknown_event_code_is_rejected(client, customer):
    shipment = create(client, customer)
    response = client.post(f"/shipments/{shipment['id']}/events", json=event_payload(code="teleported"), headers=customer)
    assert response.status_code == 422


def test_event_on_a_delivered_shipment_is_rejected(client, customer):
    shipment = create(client, customer)
    advance(client, customer, shipment["id"], "picked_up", "in_transit", "out_for_delivery", "delivered")
    response = client.post(f"/shipments/{shipment['id']}/events", json=event_payload(), headers=customer)
    assert response.status_code == 409


def test_event_records_when_it_was_written(client, customer):
    shipment = create(client, customer)
    body = client.post(f"/shipments/{shipment['id']}/events", json=event_payload(), headers=customer).json()
    assert body["recorded_at"]


@pytest.mark.xfail(strict=True, reason="BUG-009: a tracking event dated in the future is accepted")
def test_future_event_timestamp_is_rejected(client, customer):
    shipment = create(client, customer)
    future = (datetime.now(timezone.utc) + timedelta(days=30)).isoformat()
    response = client.post(f"/shipments/{shipment['id']}/events", json=event_payload(occurred_at=future), headers=customer)
    assert response.status_code == 422, response.text
