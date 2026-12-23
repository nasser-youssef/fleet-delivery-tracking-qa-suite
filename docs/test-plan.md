# Test plan: FleetTrack delivery API

| | |
| --- | --- |
| Version | 1.0 |
| Service under test | FleetTrack 1.4.0, the reference service in `service/app.py` |
| Test level | System, API and access control |
| Author | Nasser Youssef |
| Date | 2026-12-23 |

## 1. Objective

Verify that the delivery-tracking API behaves as specified for the three roles that use it - customer, driver and operations admin - across the full shipment lifecycle: creation, validation, status transitions, driver assignment, ETA, tracking events, idempotent retries, webhooks and the delivery report.

## 2. Scope

**In scope**

- `POST /auth/token`, token validation and role enforcement.
- Shipment creation, read, list, filter, sort and page.
- Field validation on creation: weight, items, addresses, email, service level, reference format.
- The status state machine and cancellation rules.
- Driver assignment: existence, active flag, zone match, capacity.
- ETA calculation: service level, business days, bulky surcharge.
- Tracking events: recording, ordering, rejection rules.
- Idempotent creation with `Idempotency-Key`.
- Webhook subscription, dispatch and retry behaviour.
- The delivery performance report.

**Out of scope**

- Billing, refunds and payment on delivery: no such endpoints exist.
- Customer mobile app notifications.
- Load, stress and soak testing: covered by the k6 suite.
- Infrastructure and database failover.

## 3. Environment

| Item | Value |
| --- | --- |
| Runtime | Python 3.10 locally, 3.11 in CI |
| Framework | FastAPI 0.162.5, Pydantic 2.14.4 |
| Test runner | pytest 9.2.0, FastAPI TestClient (httpx transport) |
| State | In memory, re-seeded before every test, so tests are order independent |
| CI | GitHub Actions, `.github/workflows/tests.yml`, on every push and pull request |

## 4. Approach

- **Contract first.** Every case asserts a status code and a response field, not just "no error". A 500 is never an acceptable answer for bad input.
- **One behaviour per test.** 86 cases, each with a single reason to fail, so a red build points at one rule.
- **Roles as fixtures.** `admin`, `customer`, `customer2` and `driver` tokens are fixtures, so access control is tested as a first-class area rather than an afterthought.
- **Known defects are pinned, not hidden.** A case that reproduces a logged defect carries `xfail(strict=True)` with the defect id. The build is green while the defect is open, and turns red the moment the defect is fixed, which forces the marker off.
- **Data built by the test, not by hand.** `conftest.payload()` builds a valid shipment; each case overrides only the field it is about.

## 5. Entry and exit criteria

**Entry:** the service starts, `/health` answers, the suite installs from `requirements.txt`.

**Exit:** every case passes or is an expected failure tied to an open defect; no unexpected error (5xx) in any run; the defect log lists every expected failure.

## 6. Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| Tests pass because they assert too little | Each case asserts a status code plus a field or a state change |
| Hidden ordering dependency between tests | Fresh store per test; no test relies on another's data |
| Faults pinned with `xfail` and then forgotten | `strict=True`: a fixed defect fails the build until the marker is removed |
| Time-dependent ETA cases flaking | ETA cases pass an explicit `pickup_date`, so no case depends on today's date |

## 7. Deliverables

`test-cases.md` (86 automated cases plus 10 exploratory checks, with results), `defect-log.md` (14 defects), `seeded-faults.md` (where each defect lives in the code), and the CI workflow that runs the suite on every push.
