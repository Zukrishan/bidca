"""Shared fixtures for the BidCa API contract suite.

Runs against a live backend (BASE_URL, default http://localhost:8001).
Every run registers fresh users with uuid emails, so the suite is re-runnable.
Auth is cookie based (register/login set access_token/refresh_token cookies),
so each Actor owns an httpx.Client with its own cookie jar.
"""
import os
import uuid
from datetime import datetime

import httpx
import pytest

BASE_URL = os.environ.get("BASE_URL", "http://localhost:8001").rstrip("/")
ADMIN_EMAIL = os.environ.get("ADMIN_EMAIL", "admin@bidca.ca")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "admin123")
PASSWORD = "Contract-Pass-123"

# Smallest valid PNG (1x1)
PNG_BYTES = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000100080600000"
    "01f15c4890000000d49444154789c6360f8cfc0f01f0005000201a5f645"
    "400000000049454e44ae426082"
)


def new_client(**kw):
    # Connection: close, because the server drops keep-alive connections after an unhandled 500
    return httpx.Client(base_url=BASE_URL, timeout=30, headers={"Connection": "close"}, **kw)


def is_iso(value) -> bool:
    try:
        datetime.fromisoformat(value)
        return True
    except (TypeError, ValueError):
        return False


def is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


class Actor:
    def __init__(self, client, email, password, name, user_id=None):
        self.c = client
        self.email = email
        self.password = password
        self.name = name
        self.id = user_id

    def get(self, *a, **k):
        return self.c.get(*a, **k)

    def post(self, *a, **k):
        r = self.c.post(*a, **k)
        # The shared fixture users create far more than 30 listings a month. Outside the quota tests
        # (strict_quota=True), push their earlier submissions back a few months and retry once.
        if (r.status_code == 429 and not getattr(self, "strict_quota", False) and a
                and (a[0] == "/api/listings" or str(a[0]).endswith(("/relist", "/submit")))):
            db_exec("UPDATE listings SET submitted_at = submitted_at - interval '95 days' WHERE seller_id = :id",
                    id=self.id)
            r = self.c.post(*a, **k)
        return r

    def put(self, *a, **k):
        return self.c.put(*a, **k)

    def delete(self, *a, **k):
        return self.c.delete(*a, **k)

    @property
    def access_token(self):
        return self.c.cookies.get("access_token")


def register_user(tag="user", verified=True, **overrides):
    uid = uuid.uuid4().hex[:10]
    email = f"contract_{tag}_{uid}@example.com"
    name = f"Zed{uid}"
    body = {
        "email": email,
        "password": PASSWORD,
        "full_name": name,
        "city": "Vancouver",
        "postal_code": "V6B 1A1",
        "province": "British Columbia",
        "age_confirmed": True,
        "terms_accepted": True,
    }
    body.update(overrides)
    c = new_client()
    r = c.post("/api/auth/register", json=body)
    assert r.status_code == 200, r.text
    actor = Actor(c, email.lower(), PASSWORD, name, r.json()["id"])
    if verified:
        mark_email_verified(actor.id)
    return actor


def _db_url():
    from pathlib import Path
    from dotenv import dotenv_values
    return os.environ.get("DATABASE_URL") or dotenv_values(Path(__file__).resolve().parents[2] / ".env")["DATABASE_URL"]


def db_exec(sql, **params):
    """Run one SQL statement against the backend's database (tests run on the same machine)."""
    import asyncio
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    async def go():
        engine = create_async_engine(_db_url())
        try:
            async with engine.begin() as conn:
                res = await conn.execute(text(sql), params)
                return res.fetchall() if res.returns_rows else None
        finally:
            await engine.dispose()
    return asyncio.run(go())


def mark_email_verified(user_id):
    """Most tests are not about email verification: skip the email link and mark the address confirmed."""
    db_exec("UPDATE users SET email_verified = true, email_verified_at = now(), onboarding_completed_at = now() WHERE id = :id", id=user_id)


def listing_body(**overrides):
    body = {
        "title": f"Contract item {uuid.uuid4().hex[:8]}",
        "category": "Electronics",
        "subcategory": "Computers",
        "description": "Contract test listing description",
        "city": "Vancouver",
        "province": "British Columbia",
        "starting_bid": 10,
        "duration_days": 7,
        "images": [],
        "condition": "good",
        "exchange_methods": ["cash_pickup"],
        "listing_type": "auction",
    }
    body.update(overrides)
    return body


def create_listing(seller: Actor, **overrides):
    r = seller.post("/api/listings", json=listing_body(**overrides))
    assert r.status_code == 201, r.text
    return r.json()


def approve(admin: Actor, listing_id, status="active"):
    r = admin.put(f"/api/admin/listings/{listing_id}", json={"status": status})
    assert r.status_code == 200, r.text


def active_listing(seller: Actor, admin: Actor, **overrides):
    lst = create_listing(seller, **overrides)
    approve(admin, lst["_id"])
    return lst


def get_listing(listing_id, actor=None):
    c = actor.c if actor else new_client()
    r = c.get(f"/api/listings/{listing_id}")
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture(scope="session")
def admin():
    c = new_client()
    r = c.post("/api/auth/login", json={"email": ADMIN_EMAIL, "password": ADMIN_PASSWORD})
    assert r.status_code == 200, f"admin login failed: {r.status_code} {r.text}"
    return Actor(c, ADMIN_EMAIL, ADMIN_PASSWORD, "Admin", r.json()["id"])


@pytest.fixture(scope="session")
def seller():
    return register_user("seller")


@pytest.fixture(scope="session")
def buyer1():
    return register_user("buyer1")


@pytest.fixture(scope="session")
def buyer2():
    return register_user("buyer2")


@pytest.fixture
def anon():
    c = new_client()
    yield c
    c.close()


@pytest.fixture
def fresh_user():
    return register_user("fresh")


@pytest.fixture(scope="session")
def shared_listing(seller, admin):
    """An approved, active auction owned by the session seller."""
    return active_listing(seller, admin)
