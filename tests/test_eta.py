"""Business-day ETA calculation."""

import pytest

from conftest import advance, create


def test_standard_is_five_business_days(client, customer):
    shipment = create(client, customer, pickup_date="2026-01-05", service_level="standard")
    assert shipment["eta"]["business_days"] == 5


def test_express_is_two_business_days(client, customer):
    shipment = create(client, customer, pickup_date="2026-01-05", service_level="express")
    assert shipment["eta"]["eta_date"] == "2026-01-07"


def test_same_day_ships_on_the_pickup_date(client, customer):
    shipment = create(client, customer, pickup_date="2026-01-05", service_level="same_day")
    assert shipment["eta"]["eta_date"] == "2026-01-05"


def test_bulky_shipment_adds_a_day(client, customer):
    shipment = create(client, customer, weight_kg=30, pickup_date="2026-01-05")
    assert shipment["eta"]["business_days"] == 6


def test_eta_endpoint_matches_the_shipment_payload(client, customer):
    shipment = create(client, customer)
    body = client.get(f"/shipments/{shipment['id']}/eta", headers=customer).json()
    assert body == shipment["eta"]


def test_eta_for_a_delivered_shipment_is_rejected(client, customer):
    shipment = create(client, customer)
    advance(client, customer, shipment["id"], "picked_up", "in_transit", "out_for_delivery", "delivered")
    assert client.get(f"/shipments/{shipment['id']}/eta", headers=customer).status_code == 409


@pytest.mark.xfail(strict=True, reason="BUG-007: ETA counts calendar days, weekends are not skipped")
def test_eta_skips_the_weekend(client, customer):
    shipment = create(client, customer, pickup_date="2026-01-05", service_level="standard")
    assert shipment["eta"]["eta_date"] == "2026-01-12", shipment["eta"]
