"""Input validation: every rejected field must come back as 422, never a 500."""

import pytest

from conftest import payload


@pytest.mark.parametrize(
    "override",
    [
        {"weight_kg": 1001},
        {"items": []},
        {"items": [{"sku": "SKU-1", "quantity": 0, "unit_price": 10.0}]},
        {"destination": {"city": "Cairo", "postal_code": "ABCDE", "country": "EG"}},
        {"customer_email": "not-an-email"},
        {"service_level": "overnight"},
        {"reference": "abc"},
        {"origin": {"city": "Zagazig", "postal_code": "44511", "country": "EGY"}},
    ],
)
def test_invalid_payloads_are_rejected(client, customer, override):
    response = client.post("/shipments", json=payload(**override), headers=customer)
    assert response.status_code == 422, response.text


@pytest.mark.xfail(strict=True, reason="BUG-005: zero weight is accepted")
def test_zero_weight_is_rejected(client, customer):
    response = client.post("/shipments", json=payload(weight_kg=0), headers=customer)
    assert response.status_code == 422, response.text


@pytest.mark.xfail(strict=True, reason="BUG-005: negative weight is accepted")
def test_negative_weight_is_rejected(client, customer):
    response = client.post("/shipments", json=payload(weight_kg=-3), headers=customer)
    assert response.status_code == 422, response.text
