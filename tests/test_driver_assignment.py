"""Driver assignment, capacity and the driver route."""

import pytest

from conftest import advance, create


def test_assign_active_driver(client, admin):
    shipment = create(client, admin)
    response = client.post(f"/shipments/{shipment['id']}/assign", json={"driver_id": "D-2001"}, headers=admin)
    assert response.status_code == 200
    assert response.json()["driver_id"] == "D-2001"


def test_unknown_driver_is_rejected(client, admin):
    shipment = create(client, admin)
    response = client.post(f"/shipments/{shipment['id']}/assign", json={"driver_id": "D-9999"}, headers=admin)
    assert response.status_code == 404


def test_inactive_driver_is_rejected(client, admin):
    shipment = create(client, admin)
    response = client.post(f"/shipments/{shipment['id']}/assign", json={"driver_id": "D-2003"}, headers=admin)
    assert response.status_code == 409


def test_driver_outside_the_zone_is_rejected(client, admin):
    shipment = create(client, admin, destination={"city": "Ismailia", "postal_code": "41511", "country": "EG"})
    response = client.post(f"/shipments/{shipment['id']}/assign", json={"driver_id": "D-2001"}, headers=admin)
    assert response.status_code == 409


def test_eight_active_shipments_are_allowed(client, admin):
    for index in range(8):
        shipment = create(client, admin, reference=f"REF-70{index:02d}")
        response = client.post(f"/shipments/{shipment['id']}/assign", json={"driver_id": "D-2001"}, headers=admin)
        assert response.status_code == 200, f"assignment {index + 1} failed: {response.text}"


def test_driver_route_lists_assigned_stops(client, admin, driver):
    shipment = create(client, admin)
    client.post(f"/shipments/{shipment['id']}/assign", json={"driver_id": "D-2001"}, headers=admin)
    body = client.get("/drivers/D-2001/route", headers=driver).json()
    assert body["stops"] == 1
    assert body["items"][0]["shipment_id"] == shipment["id"]


def test_customer_cannot_read_a_route(client, customer):
    assert client.get("/drivers/D-2001/route", headers=customer).status_code == 403


def test_delivered_shipment_cannot_be_assigned(client, admin):
    shipment = create(client, admin)
    advance(client, admin, shipment["id"], "picked_up", "in_transit", "out_for_delivery", "delivered")
    response = client.post(f"/shipments/{shipment['id']}/assign", json={"driver_id": "D-2001"}, headers=admin)
    assert response.status_code == 409


@pytest.mark.xfail(strict=True, reason="BUG-006: the capacity check is off by one, a ninth shipment is accepted")
def test_ninth_active_shipment_is_rejected(client, admin):
    for index in range(9):
        shipment = create(client, admin, reference=f"REF-80{index:02d}")
        response = client.post(f"/shipments/{shipment['id']}/assign", json={"driver_id": "D-2001"}, headers=admin)
        if index == 8:
            assert response.status_code == 409, response.text
        else:
            assert response.status_code == 200, response.text
