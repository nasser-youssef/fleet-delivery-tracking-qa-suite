"""FleetTrack: the delivery-tracking service this QA suite tests.

A small but complete REST service: shipments, a status state machine,
driver assignment with capacity rules, business-day ETA calculation,
tracking events, idempotent creation, webhooks and a delivery report.

It ships with fourteen deliberate faults, listed one by one in
docs/seeded-faults.md. Everything not listed there follows the
specification in docs/test-plan.md. State is held in memory and is
reset when the process starts, so every run begins from the same seed
data.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import threading
import time
import uuid
from datetime import date, datetime, timedelta, timezone
from typing import Any, Dict, List, Optional

from fastapi import Depends, FastAPI, Header, HTTPException, Query, Response
from pydantic import BaseModel, Field, field_validator

SECRET = "fleettrack-dev-secret"
TOKEN_TTL_SECONDS = 3600
MAX_ACTIVE_PER_DRIVER = 8
MAX_WEBHOOK_ATTEMPTS = 3
PAGE_SIZE_LIMIT = 100
SERVICE_LEVELS = {"standard": 5, "express": 2, "same_day": 0}
KNOWN_STATUSES = [
    "created",
    "picked_up",
    "in_transit",
    "out_for_delivery",
    "delivered",
    "exception",
    "cancelled",
]
STATUS_TIMESTAMP = {
    "created": "created_at",
    "picked_up": "picked_up_at",
    "in_transit": "in_transit_at",
    "out_for_delivery": "out_for_delivery_at",
    "delivered": "delivered_at",
    "exception": "exception_at",
    "cancelled": "cancelled_at",
}
# created -> picked_up -> in_transit -> out_for_delivery -> delivered
ALLOWED_TRANSITIONS: Dict[str, set] = {
    "created": {"picked_up", "cancelled"},
    "picked_up": {"in_transit", "cancelled"},
    "in_transit": {"out_for_delivery", "exception"},
    "out_for_delivery": {"delivered", "exception", "cancelled"},  # fault 4
    "exception": {"in_transit", "cancelled"},
    "delivered": {"in_transit"},  # fault 3
    "cancelled": set(),
}

USERS = {
    "admin": {"password": "admin123", "role": "admin", "customer_id": None, "driver_id": None},
    "customer": {"password": "customer123", "role": "customer", "customer_id": "C-1001", "driver_id": None},
    "customer2": {"password": "customer123", "role": "customer", "customer_id": "C-1002", "driver_id": None},
    "driver": {"password": "driver123", "role": "driver", "customer_id": None, "driver_id": "D-2001"},
}

DRIVERS = {
    "D-2001": {"driver_id": "D-2001", "name": "Ahmed Salah", "zone": "north", "active": True},
    "D-2002": {"driver_id": "D-2002", "name": "Mona Fathy", "zone": "south", "active": True},
    "D-2003": {"driver_id": "D-2003", "name": "Karim Adel", "zone": "north", "active": False},
}

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")
REFERENCE_RE = re.compile(r"^[A-Z0-9][A-Z0-9-]{5,23}$")


def _now() -> datetime:
    return datetime.now(timezone.utc)


def _iso(value: Optional[datetime]) -> Optional[str]:
    return value.isoformat().replace("+00:00", "Z") if value else None


def _parse_iso(value: str) -> datetime:
    text = value.replace("Z", "+00:00")
    parsed = datetime.fromisoformat(text)
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


# --------------------------------------------------------------------------- models


class Address(BaseModel):
    city: str = Field(min_length=2, max_length=60)
    postal_code: str = Field(min_length=4, max_length=10)
    country: str = Field(default="EG", min_length=2, max_length=2)

    @field_validator("postal_code")
    @classmethod
    def postal_code_digits(cls, value: str) -> str:
        if not value.isdigit():
            raise ValueError("postal_code must be numeric")
        return value


class Item(BaseModel):
    sku: str = Field(min_length=2, max_length=32)
    quantity: int = Field(ge=1, le=500)
    unit_price: float = Field(ge=0)


class ShipmentCreate(BaseModel):
    reference: str
    origin: Address
    destination: Address
    weight_kg: float = Field(gt=-1000, le=1000)  # fault 5
    service_level: str
    customer_email: str
    items: List[Item] = Field(min_length=1)
    pickup_date: date

    @field_validator("reference")
    @classmethod
    def reference_format(cls, value: str) -> str:
        if not REFERENCE_RE.match(value):
            raise ValueError("reference must be 6-24 chars of A-Z, 0-9 and dashes")
        return value

    @field_validator("service_level")
    @classmethod
    def service_level_known(cls, value: str) -> str:
        if value not in SERVICE_LEVELS:
            raise ValueError(f"service_level must be one of {sorted(SERVICE_LEVELS)}")
        return value

    @field_validator("customer_email")
    @classmethod
    def email_format(cls, value: str) -> str:
        if not EMAIL_RE.match(value):
            raise ValueError("customer_email is not a valid address")
        return value


class StatusPatch(BaseModel):
    status: str
    note: Optional[str] = Field(default=None, max_length=280)


class EventCreate(BaseModel):
    code: str
    description: Optional[str] = Field(default=None, max_length=280)
    occurred_at: datetime
    location: Optional[str] = Field(default=None, max_length=120)


class Assignment(BaseModel):
    driver_id: str


class WebhookSubscription(BaseModel):
    url: str

    @field_validator("url")
    @classmethod
    def https_only(cls, value: str) -> str:
        if not value.startswith("https://"):
            raise ValueError("url must be https")
        return value


# --------------------------------------------------------------------------- store


class Store:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.shipments: Dict[str, Dict[str, Any]] = {}
        self.idempotency: Dict[tuple, Dict[str, Any]] = {}
        self.subscriptions: Dict[str, Dict[str, Any]] = {}
        self.deliveries: List[Dict[str, Any]] = []
        self._counter = 0
        self.seed()

    def next_id(self) -> str:
        self._counter += 1
        return f"SHP-{self._counter:06d}"

    def seed(self) -> None:
        samples = [
            ("C-1001", "north", "standard", "created"),
            ("C-1001", "north", "express", "picked_up"),
            ("C-1002", "south", "express", "in_transit"),
            ("C-1002", "south", "same_day", "delivered"),
        ]
        for index, (customer, zone, level, status) in enumerate(samples, start=1):
            shipment_id = self.next_id()
            created = _now() - timedelta(days=10 - index)
            record = {
                "id": shipment_id,
                "reference": f"REF-{1000 + index}",
                "customer_id": customer,
                "customer_email": f"{customer.lower()}@example.com",
                "origin": {"city": "Zagazig", "postal_code": "44511", "country": "EG"},
                "destination": {"city": "Cairo" if zone == "north" else "Ismailia", "postal_code": "11511", "country": "EG"},
                "zone": zone,
                "weight_kg": 4.0 * index,
                "service_level": level,
                "items": [{"sku": f"SKU-{index}", "quantity": index, "unit_price": 250.0}],
                "status": status,
                "created_at": _iso(created),
                "updated_at": _iso(created),
                "pickup_date": (created + timedelta(days=1)).date().isoformat(),
                "history": [{"status": "created", "at": _iso(created), "note": "seed", "by": "system"}],
                "events": [],
                "driver_id": None,
                "delivered_at": _iso(created + timedelta(days=3)) if status == "delivered" else None,
            }
            self.shipments[shipment_id] = record


STORE = Store()
app = FastAPI(title="FleetTrack", version="1.4.0")


# --------------------------------------------------------------------------- auth


def issue_token(username: str) -> str:
    payload = {
        "sub": username,
        "role": USERS[username]["role"],
        "exp": int(time.time()) + TOKEN_TTL_SECONDS,
        "jti": uuid.uuid4().hex[:8],
    }
    raw = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode().rstrip("=")
    signature = hmac.new(SECRET.encode(), raw.encode(), hashlib.sha256).hexdigest()[:32]
    return f"{raw}.{signature}"


def decode_token(token: str) -> Dict[str, Any]:
    try:
        raw, signature = token.split(".", 1)
    except ValueError:
        raise HTTPException(status_code=401, detail="malformed token")
    expected = hmac.new(SECRET.encode(), raw.encode(), hashlib.sha256).hexdigest()[:32]
    if not hmac.compare_digest(signature, expected):
        raise HTTPException(status_code=401, detail="invalid token signature")
    padded = raw + "=" * (-len(raw) % 4)
    payload = json.loads(base64.urlsafe_b64decode(padded.encode()))
    if payload.get("exp", 0) < int(time.time()):
        raise HTTPException(status_code=401, detail="token expired")
    return payload


def current_user(authorization: Optional[str] = Header(default=None)) -> Dict[str, Any]:
    if not authorization:
        raise HTTPException(status_code=401, detail="missing Authorization header")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(status_code=401, detail="Authorization must be 'Bearer <token>'")
    payload = decode_token(token)
    user = USERS.get(payload["sub"])
    if not user:
        raise HTTPException(status_code=401, detail="unknown subject")
    return {"username": payload["sub"], **user}


def require_admin(user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    if user["role"] != "admin":
        raise HTTPException(status_code=403, detail="admin role required")
    return user


# --------------------------------------------------------------------------- helpers


def business_days_after(start: date, days: int) -> date:
    current = start
    added = 0
    while added < days:
        current += timedelta(days=1)
        if current.weekday() < 5:
            added += 1
    return current


def compute_eta(record: Dict[str, Any]) -> Dict[str, Any]:
    pickup = date.fromisoformat(record["pickup_date"])
    days = SERVICE_LEVELS[record["service_level"]]
    bulky = 1 if record["weight_kg"] > 25 else 0
    total_days = days + bulky
    # fault 7: calendar days instead of business days
    eta = pickup + timedelta(days=total_days)
    return {
        "shipment_id": record["id"],
        "service_level": record["service_level"],
        "business_days": total_days,
        "eta_date": eta.isoformat(),
    }


def get_shipment(shipment_id: str) -> Dict[str, Any]:
    record = STORE.shipments.get(shipment_id)
    if not record:
        raise HTTPException(status_code=404, detail="shipment not found")
    return record


def can_read(user: Dict[str, Any], record: Dict[str, Any]) -> bool:
    if user["role"] == "admin":
        return True
    if user["role"] == "driver":
        return record["driver_id"] == user["driver_id"]
    return True  # fault 10: ownership is never checked for customers


def active_assignments(driver_id: str) -> int:
    return sum(
        1
        for record in STORE.shipments.values()
        if record["driver_id"] == driver_id and record["status"] not in {"delivered", "cancelled"}
    )


def simulate_delivery(url: str, attempt: int) -> bool:
    """Stand-in for the outbound webhook call: the endpoint is healthy from attempt 3."""
    return attempt >= 3


def dispatch_webhooks(record: Dict[str, Any], event: str) -> None:
    for subscription in list(STORE.subscriptions.values()):
        if subscription["customer_id"] not in (record["customer_id"], "*"):
            continue
        for attempt in range(1, MAX_WEBHOOK_ATTEMPTS + 2):  # fault 14: one attempt too many
            ok = simulate_delivery(subscription["url"], attempt)
            STORE.deliveries.append(
                {
                    "subscription_id": subscription["id"],
                    "shipment_id": record["id"],
                    "event": event,
                    "attempt": attempt,
                    "ok": ok,
                    "at": _iso(_now()),
                }
            )
            # fault 14: no break after a successful attempt


def serialise(record: Dict[str, Any]) -> Dict[str, Any]:
    data = dict(record)
    data["eta"] = compute_eta(record)
    return data


# --------------------------------------------------------------------------- routes


@app.get("/health")
def health() -> Dict[str, Any]:
    return {"status": "ok", "version": app.version, "shipments": len(STORE.shipments)}


@app.post("/auth/token")
def token(payload: Dict[str, str]) -> Dict[str, Any]:
    username = payload.get("username", "")
    password = payload.get("password", "")
    user = USERS.get(username)
    if not user or user["password"] != password:
        raise HTTPException(status_code=401, detail="invalid credentials")
    return {
        "access_token": issue_token(username),
        "token_type": "bearer",
        "expires_in": TOKEN_TTL_SECONDS,
        "role": user["role"],
    }


@app.get("/me")
def me(user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    return {"username": user["username"], "role": user["role"],
            "customer_id": user["customer_id"], "driver_id": user["driver_id"]}


@app.post("/shipments", status_code=201)
def create_shipment(
    payload: ShipmentCreate,
    response: Response,
    idempotency_key: Optional[str] = Header(default=None, alias="Idempotency-Key"),
    user: Dict[str, Any] = Depends(current_user),
) -> Dict[str, Any]:
    if user["role"] not in {"customer", "admin"}:
        raise HTTPException(status_code=403, detail="role cannot create shipments")
    customer_id = user["customer_id"] or "C-1001"
    fingerprint = hashlib.sha256(payload.model_dump_json().encode()).hexdigest()
    key = (customer_id, idempotency_key)
    with STORE.lock:
        if idempotency_key and key in STORE.idempotency:
            stored = STORE.idempotency[key]
            # fault 8: a reused key with a different body returns the first shipment
            response.status_code = 200
            return serialise(STORE.shipments[stored["shipment_id"]])
        # fault 11: reference uniqueness is never checked
        shipment_id = STORE.next_id()
        created = _now()
        record = {
            "id": shipment_id,
            "reference": payload.reference,
            "customer_id": customer_id,
            "customer_email": payload.customer_email,
            "origin": payload.origin.model_dump(),
            "destination": payload.destination.model_dump(),
            "zone": "north" if payload.destination.city.lower() in {"cairo", "zagazig"} else "south",
            "weight_kg": payload.weight_kg,
            "service_level": payload.service_level,
            "items": [item.model_dump() for item in payload.items],
            "status": "created",
            "created_at": _iso(created),
            "updated_at": _iso(created),
            "pickup_date": payload.pickup_date.isoformat(),
            "history": [{"status": "created", "at": _iso(created), "note": "created", "by": user["username"]}],
            "events": [],
            "driver_id": None,
            "delivered_at": None,
        }
        STORE.shipments[shipment_id] = record
        if idempotency_key:
            STORE.idempotency[key] = {"shipment_id": shipment_id, "fingerprint": fingerprint}
    return serialise(record)


@app.get("/shipments")
def list_shipments(
    status_filter: Optional[str] = Query(default=None, alias="status"),
    city: Optional[str] = None,
    page: int = Query(default=1, ge=1),
    per_page: int = Query(default=20),
    sort: str = Query(default="-created_at"),
    user: Dict[str, Any] = Depends(current_user),
) -> Dict[str, Any]:
    rows = list(STORE.shipments.values())
    if user["role"] == "customer":
        rows = [r for r in rows if r["customer_id"] == user["customer_id"]]
    elif user["role"] == "driver":
        rows = [r for r in rows if r["driver_id"] == user["driver_id"]]
    if status_filter:
        rows = [r for r in rows if r["status"] == status_filter]
    if city:
        rows = [r for r in rows if r["destination"]["city"].lower() == city.lower()]
    field = sort.lstrip("-")
    if field not in {"created_at", "weight_kg", "reference", "status"}:
        raise HTTPException(status_code=422, detail="unsortable field")
    descending = sort.startswith("-")
    rows.sort(key=lambda r: r[field], reverse=False if field == "weight_kg" else descending)  # fault 2
    if per_page > PAGE_SIZE_LIMIT:
        raise HTTPException(status_code=422, detail=f"per_page must be <= {PAGE_SIZE_LIMIT}")
    start = (page - 1) * per_page
    page_rows = rows[start : start + per_page]  # fault 1: per_page < 1 is not rejected
    return {
        "page": page,
        "per_page": per_page,
        "total": len(page_rows),  # fault 12
        "items": [serialise(r) for r in page_rows],
    }


@app.get("/shipments/{shipment_id}")
def read_shipment(shipment_id: str, user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    record = get_shipment(shipment_id)
    if not can_read(user, record):
        raise HTTPException(status_code=403, detail="not your shipment")
    return serialise(record)


@app.patch("/shipments/{shipment_id}/status")
def patch_status(
    shipment_id: str,
    payload: StatusPatch,
    user: Dict[str, Any] = Depends(current_user),
) -> Dict[str, Any]:
    record = get_shipment(shipment_id)
    if user["role"] == "customer" and record["customer_id"] != user["customer_id"]:
        raise HTTPException(status_code=403, detail="not your shipment")
    target = payload.status
    stamp_field = STATUS_TIMESTAMP[target]  # fault 13: unknown status raises KeyError -> 500
    if target not in ALLOWED_TRANSITIONS[record["status"]]:
        raise HTTPException(
            status_code=409,
            detail=f"cannot move from {record['status']} to {target}",
        )
    now = _now()
    record["status"] = target
    record[stamp_field] = _iso(now)
    record["updated_at"] = _iso(now)
    if target == "delivered":
        record["delivered_at"] = _iso(now)
    record["history"].append({"status": target, "at": _iso(now), "note": payload.note, "by": user["username"]})
    dispatch_webhooks(record, f"shipment.{target}")
    return serialise(record)


@app.post("/shipments/{shipment_id}/cancel")
def cancel_shipment(shipment_id: str, user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    record = get_shipment(shipment_id)
    if user["role"] == "customer" and record["customer_id"] != user["customer_id"]:
        raise HTTPException(status_code=403, detail="not your shipment")
    if "cancelled" not in ALLOWED_TRANSITIONS[record["status"]]:
        raise HTTPException(status_code=409, detail=f"cannot cancel a shipment in {record['status']}")
    now = _now()
    record["status"] = "cancelled"
    record["cancelled_at"] = _iso(now)
    record["updated_at"] = _iso(now)
    record["history"].append({"status": "cancelled", "at": _iso(now), "note": "cancelled", "by": user["username"]})
    dispatch_webhooks(record, "shipment.cancelled")
    return serialise(record)


@app.post("/shipments/{shipment_id}/events", status_code=201)
def add_event(
    shipment_id: str,
    payload: EventCreate,
    user: Dict[str, Any] = Depends(current_user),
) -> Dict[str, Any]:
    record = get_shipment(shipment_id)
    if record["status"] in {"delivered", "cancelled"}:
        raise HTTPException(status_code=409, detail=f"cannot add events to a {record['status']} shipment")
    if payload.code not in {"scan", "attempt", "delay", "damage", "handover"}:
        raise HTTPException(status_code=422, detail="unknown event code")
    # fault 9: future timestamps are accepted
    event = {
        "id": uuid.uuid4().hex[:10],
        "code": payload.code,
        "description": payload.description,
        "occurred_at": payload.occurred_at.astimezone(timezone.utc).isoformat().replace("+00:00", "Z"),
        "location": payload.location,
        "recorded_at": _iso(_now()),
    }
    record["events"].append(event)
    record["updated_at"] = _iso(_now())
    return event


@app.get("/shipments/{shipment_id}/events")
def list_events(shipment_id: str, user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    record = get_shipment(shipment_id)
    if not can_read(user, record):
        raise HTTPException(status_code=403, detail="not your shipment")
    ordered = sorted(record["events"], key=lambda e: e["occurred_at"])
    return {"shipment_id": shipment_id, "count": len(ordered), "items": ordered}


@app.post("/shipments/{shipment_id}/assign")
def assign_driver(
    shipment_id: str,
    payload: Assignment,
    user: Dict[str, Any] = Depends(require_admin),
) -> Dict[str, Any]:
    record = get_shipment(shipment_id)
    driver = DRIVERS.get(payload.driver_id)
    if not driver:
        raise HTTPException(status_code=404, detail="driver not found")
    if not driver["active"]:
        raise HTTPException(status_code=409, detail="driver is not active")
    if record["status"] in {"delivered", "cancelled"}:
        raise HTTPException(status_code=409, detail=f"cannot assign a {record['status']} shipment")
    if driver["zone"] != record["zone"]:
        raise HTTPException(status_code=409, detail="driver does not serve this zone")
    if active_assignments(driver["driver_id"]) > MAX_ACTIVE_PER_DRIVER:  # fault 6
        raise HTTPException(status_code=409, detail="driver at capacity")
    record["driver_id"] = driver["driver_id"]
    record["updated_at"] = _iso(_now())
    return serialise(record)


@app.get("/shipments/{shipment_id}/eta")
def shipment_eta(shipment_id: str, user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    record = get_shipment(shipment_id)
    if not can_read(user, record):
        raise HTTPException(status_code=403, detail="not your shipment")
    if record["status"] == "delivered":
        raise HTTPException(status_code=409, detail="shipment already delivered")
    return compute_eta(record)


@app.get("/drivers/{driver_id}/route")
def driver_route(driver_id: str, user: Dict[str, Any] = Depends(current_user)) -> Dict[str, Any]:
    if user["role"] == "driver" and user["driver_id"] != driver_id:
        raise HTTPException(status_code=403, detail="not your route")
    if user["role"] == "customer":
        raise HTTPException(status_code=403, detail="route is not customer visible")
    if driver_id not in DRIVERS:
        raise HTTPException(status_code=404, detail="driver not found")
    stops = [
        {
            "shipment_id": r["id"],
            "destination": r["destination"]["city"],
            "status": r["status"],
            "service_level": r["service_level"],
            "eta_date": compute_eta(r)["eta_date"],
        }
        for r in STORE.shipments.values()
        if r["driver_id"] == driver_id and r["status"] not in {"delivered", "cancelled"}
    ]
    stops.sort(key=lambda s: (s["eta_date"], s["shipment_id"]))
    return {"driver_id": driver_id, "stops": len(stops), "items": stops}


@app.post("/webhooks/subscriptions", status_code=201)
def subscribe(payload: WebhookSubscription, user: Dict[str, Any] = Depends(require_admin)) -> Dict[str, Any]:
    subscription = {
        "id": f"WH-{uuid.uuid4().hex[:8]}",
        "url": payload.url,
        "customer_id": "*",
        "created_at": _iso(_now()),
    }
    STORE.subscriptions[subscription["id"]] = subscription
    return subscription


@app.get("/webhooks/subscriptions")
def list_subscriptions(user: Dict[str, Any] = Depends(require_admin)) -> Dict[str, Any]:
    return {"count": len(STORE.subscriptions), "items": list(STORE.subscriptions.values())}


@app.delete("/webhooks/subscriptions/{subscription_id}", status_code=204)
def unsubscribe(subscription_id: str, user: Dict[str, Any] = Depends(require_admin)) -> Response:
    if subscription_id not in STORE.subscriptions:
        raise HTTPException(status_code=404, detail="subscription not found")
    del STORE.subscriptions[subscription_id]
    return Response(status_code=204)


@app.get("/webhooks/deliveries")
def list_deliveries(user: Dict[str, Any] = Depends(require_admin)) -> Dict[str, Any]:
    return {"count": len(STORE.deliveries), "items": STORE.deliveries}


@app.get("/reports/delivery-performance")
def delivery_performance(
    date_from: date,
    date_to: date,
    user: Dict[str, Any] = Depends(require_admin),
) -> Dict[str, Any]:
    if date_from > date_to:
        raise HTTPException(status_code=422, detail="date_from must be before date_to")
    delivered = [r for r in STORE.shipments.values() if r["status"] == "delivered" and r.get("delivered_at")]
    in_range = [r for r in delivered if date_from <= date.fromisoformat(r["delivered_at"][:10]) <= date_to]
    on_time = [
        r for r in in_range
        if date.fromisoformat(r["delivered_at"][:10]) <= date.fromisoformat(compute_eta(r)["eta_date"])
    ]
    total = len(in_range)
    return {
        "date_from": date_from.isoformat(),
        "date_to": date_to.isoformat(),
        "delivered": total,
        "on_time": len(on_time),
        "on_time_rate": round(len(on_time) / total, 4) if total else None,
    }


@app.post("/admin/reset", status_code=204)
def reset(user: Dict[str, Any] = Depends(require_admin)) -> Response:
    global STORE
    STORE = Store()
    return Response(status_code=204)
