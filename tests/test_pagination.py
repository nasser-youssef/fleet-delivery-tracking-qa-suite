"""Paging, totals and sorting."""

import pytest

from conftest import create


def test_default_page_size(client, admin):
    assert client.get("/shipments", headers=admin).json()["per_page"] == 20


def test_page_size_is_applied(client, admin):
    body = client.get("/shipments?per_page=2", headers=admin).json()
    assert len(body["items"]) == 2


def test_page_beyond_last_returns_empty(client, admin):
    body = client.get("/shipments?page=99&per_page=20", headers=admin).json()
    assert body["items"] == []


def test_page_size_over_limit_is_rejected(client, admin):
    assert client.get("/shipments?per_page=101", headers=admin).status_code == 422


def test_unknown_sort_field_is_rejected(client, admin):
    assert client.get("/shipments?sort=eta", headers=admin).status_code == 422


def test_sort_by_weight_ascending(client, admin):
    weights = [item["weight_kg"] for item in client.get("/shipments?sort=weight_kg&per_page=100", headers=admin).json()["items"]]
    assert weights == sorted(weights)


@pytest.mark.xfail(strict=True, reason="BUG-012: total reports the page length, not the match count")
def test_total_counts_every_match(client, customer):
    create(client, customer)
    body = client.get("/shipments?per_page=2", headers=customer).json()
    assert body["total"] == 3, body


@pytest.mark.xfail(strict=True, reason="BUG-001: per_page=0 is accepted instead of rejected")
def test_zero_page_size_is_rejected(client, admin):
    assert client.get("/shipments?per_page=0", headers=admin).status_code == 422


@pytest.mark.xfail(strict=True, reason="BUG-001: a negative per_page is accepted instead of rejected")
def test_negative_page_size_is_rejected(client, admin):
    assert client.get("/shipments?per_page=-1", headers=admin).status_code == 422


@pytest.mark.xfail(strict=True, reason="BUG-002: descending sort is ignored for weight_kg")
def test_sort_by_weight_descending(client, admin):
    weights = [item["weight_kg"] for item in client.get("/shipments?sort=-weight_kg&per_page=100", headers=admin).json()["items"]]
    assert weights == sorted(weights, reverse=True), weights
