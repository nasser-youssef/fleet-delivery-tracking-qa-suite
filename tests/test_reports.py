"""Delivery performance report."""

def test_report_returns_counts_and_rate(client, admin):
    body = client.get("/reports/delivery-performance?date_from=2020-01-01&date_to=2030-01-01", headers=admin).json()
    assert body["delivered"] >= 1
    assert 0 <= body["on_time_rate"] <= 1


def test_report_rejects_an_inverted_range(client, admin):
    assert client.get("/reports/delivery-performance?date_from=2026-02-01&date_to=2026-01-01", headers=admin).status_code == 422


def test_report_for_an_empty_window(client, admin):
    body = client.get("/reports/delivery-performance?date_from=1990-01-01&date_to=1990-12-31", headers=admin).json()
    assert body["delivered"] == 0
    assert body["on_time_rate"] is None


def test_report_is_admin_only(client, customer):
    assert client.get("/reports/delivery-performance?date_from=2020-01-01&date_to=2030-01-01", headers=customer).status_code == 403


def test_report_echoes_the_window(client, admin):
    body = client.get("/reports/delivery-performance?date_from=2026-01-01&date_to=2026-12-31", headers=admin).json()
    assert body["date_from"] == "2026-01-01"
    assert body["date_to"] == "2026-12-31"
