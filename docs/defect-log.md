# Defect log: FleetTrack delivery API

14 open defects, all reproduced by the automated suite on 2026-12-23. Severity is impact on a customer or on the business; priority is the order I would fix them in.

| Severity | Count |
| --- | --- |
| Critical | 1 |
| High | 5 |
| Medium | 6 |
| Low | 2 |

Every entry names the test that reproduces it. Those tests carry `xfail(strict=True, reason="BUG-xxx")`, so the build is green while the defect is open and red once it is fixed.

---

## BUG-010 - A customer can read another customer's shipment

**Severity:** Critical · **Priority:** P0 · **Area:** Access control · **Test:** `test_shipments_crud.py::test_customer_cannot_read_another_customers_shipment`

**Steps**
1. Sign in as `customer` and create a shipment. Note the id.
2. Sign in as `customer2`.
3. `GET /shipments/{id}` with `customer2`'s token.

**Expected:** `403`, the shipment belongs to another account.
**Actual:** `200` with the full shipment: recipient city, email, items, prices.

**Impact:** every shipment id is sequential (`SHP-000001`), so the whole order book can be read by walking ids. This is the first thing I would fix: one ownership check in `can_read`.

---

## BUG-003 - A delivered shipment can be moved back to in transit

**Severity:** High · **Priority:** P1 · **Area:** Status machine · **Test:** `test_status_machine.py::test_delivered_cannot_be_reopened`

**Steps**
1. Create a shipment and move it through `picked_up`, `in_transit`, `out_for_delivery`, `delivered`.
2. `PATCH /shipments/{id}/status` with `{"status": "in_transit"}`.

**Expected:** `409`, `delivered` is terminal.
**Actual:** `200`, the shipment is back in transit and `delivered_at` stays set, so the record now contradicts itself.

**Impact:** a delivered order can be pulled back into an active route, and the on-time report reads a `delivered_at` that no longer matches the status.

---

## BUG-004 - A shipment already out for delivery can be cancelled

**Severity:** High · **Priority:** P1 · **Area:** Status machine · **Test:** `test_status_machine.py::test_cancel_out_for_delivery_is_rejected`

**Steps**
1. Create a shipment, move it to `out_for_delivery`.
2. `POST /shipments/{id}/cancel`.

**Expected:** `409`, the parcel is on the van and cannot be cancelled by the customer.
**Actual:** `200`, status becomes `cancelled` while the driver still has the stop.

**Impact:** the customer is told the order is cancelled, the driver still delivers it, and the stock and refund logic downstream sees a cancelled order that physically arrived.

---

## BUG-006 - The driver capacity check is off by one

**Severity:** High · **Priority:** P1 · **Area:** Assignment · **Test:** `test_driver_assignment.py::test_ninth_active_shipment_is_rejected`

**Steps**
1. Create nine shipments for the north zone.
2. Assign each of them to `D-2001` (limit is 8 active shipments).

**Expected:** the first eight succeed, the ninth returns `409 driver at capacity`.
**Actual:** all nine succeed.

**Impact:** routes are overbooked and the ETA the customer was given is no longer achievable.

---

## BUG-007 - ETA counts calendar days, so weekends are promised as delivery days

**Severity:** High · **Priority:** P1 · **Area:** ETA · **Test:** `test_eta.py::test_eta_skips_the_weekend`

**Steps**
1. Create a standard shipment with `pickup_date: 2026-01-05` (a Monday).
2. Read `eta.eta_date`.

**Expected:** `2026-01-12`, five business days later.
**Actual:** `2026-01-10`, a Saturday.

**Impact:** every standard shipment picked up late in the week is promised a weekend date. This is the defect a customer complains about first.

---

## BUG-014 - Webhook retries continue after a successful delivery

**Severity:** High · **Priority:** P2 · **Area:** Webhooks · **Test:** `test_webhooks.py::test_retries_stop_after_the_first_success`

**Steps**
1. Subscribe a webhook URL.
2. Move a shipment to `picked_up`.
3. Read `GET /webhooks/deliveries`.

**Expected:** three attempts at most, stopping at the first success: `fail, fail, success`.
**Actual:** four attempts: `fail, fail, success, success`. The loop also runs one attempt past `MAX_WEBHOOK_ATTEMPTS`.

**Impact:** every subscriber receives each event twice. A partner that charges per event, or that acts on `shipment.delivered`, acts twice.

---

## BUG-001 - `per_page` has no lower bound

**Severity:** Medium · **Priority:** P2 · **Area:** Paging · **Tests:** `test_pagination.py::test_zero_page_size_is_rejected`, `::test_negative_page_size_is_rejected`

**Steps**
1. `GET /shipments?per_page=0` and `GET /shipments?per_page=-1`.

**Expected:** `422` for both, the documented range is 1 to 100.
**Actual:** `200`. `per_page=0` returns an empty page with `total: 0`; `per_page=-1` returns every shipment except the last one.

**Impact:** a client that computes `per_page` from a screen size silently loses a record, and the wrong `total` hides it.

---

## BUG-005 - Zero and negative weights are accepted

**Severity:** Medium · **Priority:** P2 · **Area:** Validation · **Tests:** `test_validation.py::test_zero_weight_is_rejected`, `::test_negative_weight_is_rejected`

**Steps**
1. Create a shipment with `weight_kg: 0`.
2. Create another with `weight_kg: -3`.

**Expected:** `422`, a shipment has a positive weight.
**Actual:** `201` for both. The field is declared `gt=-1000`.

**Impact:** weight drives the bulky surcharge and the vehicle plan; a negative weight quietly reduces the route's load.

---

## BUG-008 - A reused idempotency key ignores the new body

**Severity:** Medium · **Priority:** P2 · **Area:** Idempotency · **Test:** `test_idempotency.py::test_reused_key_with_a_different_body_is_a_conflict`

**Steps**
1. `POST /shipments` with `Idempotency-Key: abc-999` and a 6.5 kg body.
2. Repeat with the same key and a 12 kg body.

**Expected:** `409`, the key was already used for a different request.
**Actual:** `200` with the first shipment, and no sign that the second body was ignored.

**Impact:** a client that retries after editing the request gets a success for a shipment it did not create.

---

## BUG-011 - Duplicate references are accepted

**Severity:** Medium · **Priority:** P2 · **Area:** Creation · **Test:** `test_shipments_crud.py::test_duplicate_reference_is_rejected`

**Steps**
1. Create a shipment with reference `REF-5001`.
2. Create the same shipment again with the same reference.

**Expected:** `409`.
**Actual:** `201`, two shipments with the same reference.

**Impact:** the reference is what operations staff use to find an order; two shipments answer to it.

---

## BUG-012 - `total` reports the page length, not the number of matches

**Severity:** Medium · **Priority:** P3 · **Area:** Paging · **Test:** `test_pagination.py::test_total_counts_every_match`

**Steps**
1. As `customer`, who owns three shipments, call `GET /shipments?per_page=2`.

**Expected:** `total: 3`.
**Actual:** `total: 2`.

**Impact:** pagination controls show one page where there are two, and the last shipment is never seen.

---

## BUG-013 - An unknown status returns 500 instead of 422

**Severity:** Medium · **Priority:** P3 · **Area:** Status machine · **Test:** `test_status_machine.py::test_unknown_status_returns_422`

**Steps**
1. `PATCH /shipments/{id}/status` with `{"status": "shipped"}`.

**Expected:** `422` with the list of valid statuses.
**Actual:** `500 Internal Server Error`. The status is used as a dictionary key before it is validated.

**Impact:** a client typo looks like a server outage, and the error page carries no clue about the valid values.

---

## BUG-002 - Descending sort is ignored for weight

**Severity:** Low · **Priority:** P3 · **Area:** Sorting · **Test:** `test_pagination.py::test_sort_by_weight_descending`

**Steps**
1. `GET /shipments?sort=-weight_kg`.

**Expected:** heaviest first.
**Actual:** lightest first, identical to `sort=weight_kg`.

**Impact:** the operations screen that orders by weight to load the van loads it wrong.

---

## BUG-009 - A tracking event dated in the future is accepted

**Severity:** Low · **Priority:** P4 · **Area:** Tracking events · **Test:** `test_events.py::test_future_event_timestamp_is_rejected`

**Steps**
1. `POST /shipments/{id}/events` with `occurred_at` 30 days ahead.

**Expected:** `422`, a scan cannot happen in the future.
**Actual:** `201`, the event is stored and sorts to the top of the timeline.

**Impact:** the customer timeline shows a scan that has not happened, ahead of the real ones.
