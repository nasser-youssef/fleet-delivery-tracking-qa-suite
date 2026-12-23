# Test cases: FleetTrack delivery API

86 automated cases, executed with `pytest -q` on 2026-12-23 (Python 3.10, pytest 9.2.0, FastAPI TestClient).

- **70 passed** - behaviour matches the specification.
- **16 expected failures** - each one reproduces a logged defect, marked `xfail(strict=True)` so a fix turns the build red until the marker is removed. Two cases cover BUG-005, which is why 16 cases map to 14 defects.

Every row below was produced by the run, not written by hand: the table is generated from the JUnit XML that pytest writes. Ten exploratory cases that were executed by hand follow the automated table.

## Automated cases

| ID | Area | Test | Result | Defect |
| --- | --- | --- | --- | --- |
| TC-001 | auth | health reports service version | Passed | - |
| TC-002 | auth | token issues bearer token | Passed | - |
| TC-003 | auth | token rejects wrong password | Passed | - |
| TC-004 | auth | token rejects unknown user | Passed | - |
| TC-005 | auth | request without token is rejected | Passed | - |
| TC-006 | auth | request with wrong scheme is rejected | Passed | - |
| TC-007 | auth | tampered signature is rejected | Passed | - |
| TC-008 | auth | me returns role and scope | Passed | - |
| TC-009 | driver assignment | assign active driver | Passed | - |
| TC-010 | driver assignment | unknown driver is rejected | Passed | - |
| TC-011 | driver assignment | inactive driver is rejected | Passed | - |
| TC-012 | driver assignment | driver outside the zone is rejected | Passed | - |
| TC-013 | driver assignment | eight active shipments are allowed | Passed | - |
| TC-014 | driver assignment | driver route lists assigned stops | Passed | - |
| TC-015 | driver assignment | customer cannot read a route | Passed | - |
| TC-016 | driver assignment | delivered shipment cannot be assigned | Passed | - |
| TC-017 | driver assignment | ninth active shipment is rejected | Expected fail | BUG-006 |
| TC-018 | eta | standard is five business days | Passed | - |
| TC-019 | eta | express is two business days | Passed | - |
| TC-020 | eta | same day ships on the pickup date | Passed | - |
| TC-021 | eta | bulky shipment adds a day | Passed | - |
| TC-022 | eta | eta endpoint matches the shipment payload | Passed | - |
| TC-023 | eta | eta for a delivered shipment is rejected | Passed | - |
| TC-024 | eta | eta skips the weekend | Expected fail | BUG-007 |
| TC-025 | events | event is recorded | Passed | - |
| TC-026 | events | events come back in chronological order | Passed | - |
| TC-027 | events | unknown event code is rejected | Passed | - |
| TC-028 | events | event on a delivered shipment is rejected | Passed | - |
| TC-029 | events | event records when it was written | Passed | - |
| TC-030 | events | future event timestamp is rejected | Expected fail | BUG-009 |
| TC-031 | idempotency | same key and body returns the same shipment | Passed | - |
| TC-032 | idempotency | without a key every request creates a shipment | Passed | - |
| TC-033 | idempotency | key is scoped to the customer | Passed | - |
| TC-034 | idempotency | reused key with a different body is a conflict | Expected fail | BUG-008 |
| TC-035 | pagination | default page size | Passed | - |
| TC-036 | pagination | page size is applied | Passed | - |
| TC-037 | pagination | page beyond last returns empty | Passed | - |
| TC-038 | pagination | page size over limit is rejected | Passed | - |
| TC-039 | pagination | unknown sort field is rejected | Passed | - |
| TC-040 | pagination | sort by weight ascending | Passed | - |
| TC-041 | pagination | total counts every match | Expected fail | BUG-012 |
| TC-042 | pagination | zero page size is rejected | Expected fail | BUG-001 |
| TC-043 | pagination | negative page size is rejected | Expected fail | BUG-001 |
| TC-044 | pagination | sort by weight descending | Expected fail | BUG-002 |
| TC-045 | reports | report returns counts and rate | Passed | - |
| TC-046 | reports | report rejects an inverted range | Passed | - |
| TC-047 | reports | report for an empty window | Passed | - |
| TC-048 | reports | report is admin only | Passed | - |
| TC-049 | reports | report echoes the window | Passed | - |
| TC-050 | shipments crud | create returns 201 and created status | Passed | - |
| TC-051 | shipments crud | created shipment is readable | Passed | - |
| TC-052 | shipments crud | unknown shipment returns 404 | Passed | - |
| TC-053 | shipments crud | admin lists every shipment | Passed | - |
| TC-054 | shipments crud | customer lists only own shipments | Passed | - |
| TC-055 | shipments crud | admin reads any shipment | Passed | - |
| TC-056 | shipments crud | status filter | Passed | - |
| TC-057 | shipments crud | city filter | Passed | - |
| TC-058 | shipments crud | customer cannot read another customers shipment | Expected fail | BUG-010 |
| TC-059 | shipments crud | duplicate reference is rejected | Expected fail | BUG-011 |
| TC-060 | status machine | created to picked up | Passed | - |
| TC-061 | status machine | full happy path to delivered | Passed | - |
| TC-062 | status machine | skipping a step is rejected | Passed | - |
| TC-063 | status machine | note is kept in history | Passed | - |
| TC-064 | status machine | exception can resume to in transit | Passed | - |
| TC-065 | status machine | cancel from created | Passed | - |
| TC-066 | status machine | cancel delivered is rejected | Passed | - |
| TC-067 | status machine | other customer cannot change status | Passed | - |
| TC-068 | status machine | delivered cannot be reopened | Expected fail | BUG-003 |
| TC-069 | status machine | cancel out for delivery is rejected | Expected fail | BUG-004 |
| TC-070 | status machine | unknown status returns 422 | Expected fail | BUG-013 |
| TC-071 | validation | invalid payloads are rejected[override0] | Passed | - |
| TC-072 | validation | invalid payloads are rejected[override1] | Passed | - |
| TC-073 | validation | invalid payloads are rejected[override2] | Passed | - |
| TC-074 | validation | invalid payloads are rejected[override3] | Passed | - |
| TC-075 | validation | invalid payloads are rejected[override4] | Passed | - |
| TC-076 | validation | invalid payloads are rejected[override5] | Passed | - |
| TC-077 | validation | invalid payloads are rejected[override6] | Passed | - |
| TC-078 | validation | invalid payloads are rejected[override7] | Passed | - |
| TC-079 | validation | zero weight is rejected | Expected fail | BUG-005 |
| TC-080 | validation | negative weight is rejected | Expected fail | BUG-005 |
| TC-081 | webhooks | subscribe returns 201 | Passed | - |
| TC-082 | webhooks | plain http url is rejected | Passed | - |
| TC-083 | webhooks | customer cannot subscribe | Passed | - |
| TC-084 | webhooks | status change is dispatched | Passed | - |
| TC-085 | webhooks | unsubscribe stops deliveries | Passed | - |
| TC-086 | webhooks | retries stop after the first success | Expected fail | BUG-014 |

## Exploratory session

Ten exploratory checks run against the service in-process on 2026-12-23, outside the automated suite. The observed result is recorded next to each one.

| ID | Area | Check | Observed |
| --- | --- | --- | --- |
| ME-01 | Create | Destination city no driver serves (Aswan) | Accepted, zone resolved to `south`. No rule requires a served zone at creation. |
| ME-02 | Create | Same reference used by two different customers | Both accepted, `201` and `201`. Reference uniqueness is not enforced at all (BUG-011). |
| ME-03 | Status | 50 shipments created and moved to picked up in a loop | 50 creates plus 50 status changes in 0.13 s, no throttling, no failures. |
| ME-04 | Auth | Request with a token whose `exp` is 60 s in the past | `401 token expired`. |
| ME-05 | ETA | Same-day order picked up on Friday 2026-01-09 | ETA returned 2026-01-09, the pickup date itself. There is no cut-off rule, so a same-day order taken at 18:00 promises delivery the same day (BUG-007). |
| ME-06 | Webhooks | Subscription pointing at a host that never answers | 4 delivery attempts recorded: fail, fail, success, success. Retries continue after the first success (BUG-014). |
| ME-07 | Assignment | Reassign a north shipment from D-2001 to D-2002 (south zone) | Second assignment rejected `409`, the stop stays on D-2001's route. |
| ME-08 | Report | Window with no deliveries (1990) | `delivered: 0`, `on_time_rate: null`, no division error. |
| ME-09 | ETA | Weight exactly 25.0 kg against 25.01 kg | 5 business days against 6. The bulky surcharge starts above 25 kg, so the boundary behaves as specified. |
| ME-10 | Paging | `per_page=100`, the documented maximum | `200`, accepted. The limit itself is enforced. |

## Not covered

- Payment on delivery and refunds: the service has no billing endpoints.
- Push notifications to the customer app: out of scope for this API.
- Load and soak behaviour: covered by the separate k6 suite, not here.
