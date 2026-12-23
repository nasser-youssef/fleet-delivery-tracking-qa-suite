"""Creation, reading and listing of shipments."""

import pytest

from conftest import create, payload


def test_create_returns_201_and_created_status(client, customer):
    body = create(client, customer)
    assert body["status"] == "created"
    assert body["id"].startswith("SHP-")
    assert body["reference"] == "REF-5001"
    assert body["eta"]["service_level"] == "standard"


def test_created_shipment_is_readable(client, customer):
    created = create(client, customer)
    fetched = client.get(f"/shipments/{created['id']}", headers=customer).json()
    assert fetched["id"] == created["id"]
    assert fetched["customer_email"] == "buyer@example.com"


def test_unknown_shipment_returns_404(client, customer):
    assert client.get("/shipments/SHP-999999", headers=customer).status_code == 404


def test_admin_lists_every_shipment(client, admin):
    body = client.get("/shipments?per_page=100", headers=admin).json()
    assert len(body["items"]) >= 4


def test_customer_lists_only_own_shipments(client, customer):
    create(client, customer)
    body = client.get("/shipments?per_page=100", headers=customer).json()
    assert {item["customer_id"] for item in body["items"]} == {"C-1001"}


def test_admin_reads_any_shipment(client, admin):
    created = create(client, admin)
    assert client.get(f"/shipments/{created['id']}", headers=admin).status_code == 200


def test_status_filter(client, admin):
    body = client.get("/shipments?status=delivered&per_page=100", headers=admin).json()
    assert body["items"]
    assert {item["status"] for item in body["items"]} == {"delivered"}


def test_city_filter(client, admin):
    body = client.get("/shipments?city=Ismailia&per_page=100", headers=admin).json()
    assert body["items"]
    assert {item["destination"]["city"] for item in body["items"]} == {"Ismailia"}


@pytest.mark.security
@pytest.mark.xfail(strict=True, reason="BUG-010: a customer can read another customer's shipment")
def test_customer_cannot_read_another_customers_shipment(client, customer, customer2):
    created = create(client, customer)
    response = client.get(f"/shipments/{created['id']}", headers=customer2)
    assert response.status_code == 403, response.text


@pytest.mark.xfail(strict=True, reason="BUG-011: duplicate references are accepted")
def test_duplicate_reference_is_rejected(client, customer):
    create(client, customer)
    response = client.post("/shipments", json=payload(), headers=customer)
    assert response.status_code == 409, response.text
