# Seeded faults

The service in this repository is written to be tested, so fourteen faults are built into it on purpose. Each one is a mistake that ships in real delivery platforms: an off-by-one capacity check, an access-control gap, a date calculation that forgets weekends.

They are listed here so nothing is passed off as an accident of someone else's system, and so a reader can confirm the suite catches each one.

| Defect | Where | What is wrong | Caught by |
| --- | --- | --- | --- |
| BUG-001 | `list_shipments`, `per_page` | No lower bound: `per_page=0` returns an empty page and `per_page=-1` returns everything but the last row, instead of `422` | `test_pagination.py::test_zero_page_size_is_rejected`, `::test_negative_page_size_is_rejected` |
| BUG-002 | `list_shipments`, sort key | `reverse` is forced to `False` for `weight_kg`, so `sort=-weight_kg` comes back ascending | `test_pagination.py::test_sort_by_weight_descending` |
| BUG-003 | `ALLOWED_TRANSITIONS` | `delivered` lists `in_transit` as a legal next state, so a delivered shipment can be reopened | `test_status_machine.py::test_delivered_cannot_be_reopened` |
| BUG-004 | `ALLOWED_TRANSITIONS` | `out_for_delivery` allows `cancelled`, so a parcel already on the van can be cancelled | `test_status_machine.py::test_cancel_out_for_delivery_is_rejected` |
| BUG-005 | `ShipmentCreate.weight_kg` | `gt=-1000` instead of `gt=0`, so zero and negative weights are accepted | `test_validation.py::test_zero_weight_is_rejected`, `::test_negative_weight_is_rejected` |
| BUG-006 | `assign_driver` | Capacity compares `> MAX_ACTIVE_PER_DRIVER`, so the ninth active shipment is accepted | `test_driver_assignment.py::test_ninth_active_shipment_is_rejected` |
| BUG-007 | `compute_eta` | Adds calendar days instead of business days, so a Friday pickup is promised for a Sunday | `test_eta.py::test_eta_skips_the_weekend` |
| BUG-008 | `create_shipment` | A reused `Idempotency-Key` returns the stored shipment whatever the new body says, instead of `409` | `test_idempotency.py::test_reused_key_with_a_different_body_is_a_conflict` |
| BUG-009 | `add_event` | No check on `occurred_at`, so an event dated in the future is stored | `test_events.py::test_future_event_timestamp_is_rejected` |
| BUG-010 | `can_read` | Customers always pass the ownership check, so any customer can read any shipment by id | `test_shipments_crud.py::test_customer_cannot_read_another_customers_shipment` |
| BUG-011 | `create_shipment` | No uniqueness check on `reference` | `test_shipments_crud.py::test_duplicate_reference_is_rejected` |
| BUG-012 | `list_shipments` | `total` is the length of the current page, not the number of matches | `test_pagination.py::test_total_counts_every_match` |
| BUG-013 | `patch_status` | An unknown status is looked up in `STATUS_TIMESTAMP` before it is validated, so the request ends in a `500` instead of a `422` | `test_status_machine.py::test_unknown_status_returns_422` |
| BUG-014 | `dispatch_webhooks` | The retry loop runs one attempt past the maximum and never breaks on success, so a healthy endpoint receives every event twice | `test_webhooks.py::test_retries_stop_after_the_first_success` |
