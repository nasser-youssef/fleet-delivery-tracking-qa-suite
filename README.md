# Fleet and delivery tracking QA suite

![Python](https://img.shields.io/badge/Python-0D1117?style=flat-square&logo=python&logoColor=00E5FF) ![FastAPI](https://img.shields.io/badge/FastAPI-0D1117?style=flat-square&logo=fastapi&logoColor=00E5FF) ![pytest](https://img.shields.io/badge/pytest-0D1117?style=flat-square&logo=pytest&logoColor=00E5FF) ![cases](https://img.shields.io/badge/cases-86-0D1117?style=flat-square) ![defects](https://img.shields.io/badge/defects-14-0D1117?style=flat-square)

API test suite for a delivery-tracking platform: shipments, a status state machine, driver assignment with capacity rules, business-day ETA, tracking events, idempotent creation, webhooks and a delivery performance report.

The service under test ships in this repository, so the whole thing runs with one command and every number below comes from a run you can repeat.

## What is here

| Path | Contents |
| --- | --- |
| [docs/test-plan.md](docs/test-plan.md) | Objective, scope, environment, approach, entry and exit criteria, risks |
| [docs/test-cases.md](docs/test-cases.md) | 86 automated cases with their results, plus 10 exploratory checks |
| [docs/defect-log.md](docs/defect-log.md) | 14 defects with steps, expected, actual, severity and impact |
| [docs/seeded-faults.md](docs/seeded-faults.md) | Where each of those 14 defects lives in the service, and the test that catches it |
| `service/app.py` | FleetTrack 1.4.0, the API under test: FastAPI, in-memory store, seeded on start |
| `tests/` | 86 pytest cases across auth, validation, CRUD, status machine, paging, assignment, ETA, events, idempotency, webhooks and reports |
| `.github/workflows/tests.yml` | Runs the suite on every push and pull request |

## The service under test

FleetTrack is a working delivery API, not a mock: JWT-style bearer tokens signed with HMAC, four roles (admin, two customers, one driver), a shipment lifecycle with a guarded state machine, zone-based driver assignment with an 8-shipment capacity, business-day ETA with a bulky surcharge, tracking events, idempotency keys, webhook retries and an on-time report.

It ships with fourteen deliberate faults. They are the kind of thing that reaches production in a real platform - an off-by-one capacity check, a missing ownership check, a date calculation that counts weekends - and they are what gives the suite something real to find. [docs/seeded-faults.md](docs/seeded-faults.md) lists every one of them with its line of code, so nothing here pretends to be a defect of somebody else's system.

## The suite

86 cases, one behaviour each. Roles are fixtures (`admin`, `customer`, `customer2`, `driver`), the store is re-seeded before every test, and no case depends on another, so the suite runs in any order and in parallel.

| Area | Cases | What it checks |
| --- | --- | --- |
| Authentication | 8 | Token issue, wrong password, unknown user, missing or malformed header, tampered signature |
| Validation | 10 | Weight, items, quantity, address, email, service level, reference format - every rejection must be a 422, never a 500 |
| Shipment CRUD | 10 | Create, read, list, role-scoped visibility, filters, duplicate reference, cross-customer access |
| Status machine | 12 | Every legal transition, every illegal one, cancellation windows, history and notes |
| Paging and sorting | 10 | Page size bounds, totals, page past the end, ascending and descending sort |
| Driver assignment | 9 | Unknown, inactive and out-of-zone drivers, capacity, route contents, delivered shipments |
| ETA | 7 | Business days per service level, bulky surcharge, delivered shipments, weekend handling |
| Tracking events | 6 | Recording, chronological order, unknown codes, closed shipments, future timestamps |
| Idempotency | 4 | Same key and body, different body, no key, key scoped per customer |
| Webhooks | 6 | Subscription, https-only, dispatch on status change, retry ceiling, unsubscribe |
| Reports | 5 | Counts, on-time rate, inverted range, empty window, admin-only access |

## Results

Run on 2026-12-23, Python 3.10, pytest 9.2.0:

```
70 passed, 16 xfailed in 1.73s
```

- **86 cases** in total.
- **70 pass**: the behaviour matches the specification.
- **16 expected failures**, mapping to **14 open defects** (BUG-005 is covered by two cases). Each carries `xfail(strict=True, reason="BUG-xxx")`, so the build stays green while the defect is open and turns red the moment it is fixed, which forces the marker off.
- Severity split of the 14: **1 critical, 5 high, 6 medium, 2 low**. The critical one is BUG-010, a customer reading another customer's shipment by id.

The case table in [docs/test-cases.md](docs/test-cases.md) is generated from the JUnit XML of that run rather than typed by hand.

## Running it

```bash
pip install -r requirements.txt
pytest -q            # the whole suite, about two seconds
pytest -q -m security   # access-control cases only
```

To poke at the API by hand:

```bash
uvicorn service.app:app --reload
curl -s localhost:8000/health
TOKEN=$(curl -s -X POST localhost:8000/auth/token -H 'content-type: application/json' \
  -d '{"username":"customer","password":"customer123"}' | python -c 'import json,sys; print(json.load(sys.stdin)["access_token"])')
curl -s localhost:8000/shipments -H "Authorization: Bearer $TOKEN"
```

Seed accounts: `admin/admin123`, `customer/customer123`, `customer2/customer123`, `driver/driver123`.

## Notes

- State is in memory and re-seeded per test, so a run always starts from the same four shipments.
- ETA cases pass an explicit `pickup_date`; no case depends on today's date, so the suite does not drift.
- The exploratory checks in the case document were run in-process on the same date and their observed results are recorded as they came back, including the three that reproduced defects.
