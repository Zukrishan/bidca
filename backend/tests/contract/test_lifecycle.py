"""Auction lifecycle: closing expired auctions and executing sniper bids.

Deterministic: listings are created through the API, then end_time / execute_at are moved
into the past directly in the database. Start the server with SCHEDULER_INTERVAL_SECONDS=1
(or any small value); the tests poll for up to ~10 s for the scheduler tick.
"""
import asyncio
import os
import time
from pathlib import Path

import pytest
from dotenv import dotenv_values
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from conftest import active_listing, get_listing, register_user

POLL_TIMEOUT = 15


def _db_url():
    url = os.environ.get("DATABASE_URL") or dotenv_values(Path(__file__).resolve().parents[2] / ".env")["DATABASE_URL"]
    return url


def db_exec(sql, **params):
    async def run():
        eng = create_async_engine(_db_url())
        try:
            async with eng.begin() as conn:
                await conn.execute(text(sql), params)
        finally:
            await eng.dispose()
    asyncio.run(run())


def expire(listing_id):
    db_exec("UPDATE listings SET end_time = now() - interval '1 minute' WHERE id = :i", i=listing_id)


def wait_for(fn, timeout=POLL_TIMEOUT):
    end = time.time() + timeout
    last = None
    while time.time() < end:
        last = fn()
        if last:
            return last
        time.sleep(0.5)
    pytest.fail(f"condition not met within {timeout}s (last={last})")


def wait_status(lid, statuses):
    return wait_for(lambda: (l := get_listing(lid))["status"] in statuses and l)


def bid(actor, lid, max_bid):
    r = actor.post(f"/api/listings/{lid}/bid", json={"max_bid": max_bid})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture
def lseller():
    return register_user("lcseller")


@pytest.fixture
def lbuyer():
    return register_user("lcbuyer")


def test_expired_with_bid_is_sold(lseller, lbuyer, admin):
    lst = active_listing(lseller, admin, starting_bid=10)
    bid(lbuyer, lst["_id"], 50)
    expire(lst["_id"])
    l = wait_status(lst["_id"], ("sold", "unsold"))
    assert l["status"] == "sold"
    assert l["winner_id"] == lbuyer.id
    assert l["sold_price"] == 10
    assert l["sold_via"] == "auction"


def test_expired_without_bids_is_unsold(lseller, admin):
    lst = active_listing(lseller, admin)
    expire(lst["_id"])
    l = wait_status(lst["_id"], ("sold", "unsold"))
    assert l["status"] == "unsold"
    assert not l.get("winner_id")


def test_reserve_not_met_is_unsold(lseller, lbuyer, admin):
    lst = active_listing(lseller, admin, starting_bid=10, reserve_price=500)
    bid(lbuyer, lst["_id"], 50)
    expire(lst["_id"])
    l = wait_status(lst["_id"], ("sold", "unsold"))
    assert l["status"] == "unsold"
    assert not l.get("winner_id")
    purchases = lbuyer.get("/api/users/me/purchases").json()["purchases"]
    assert all(p["listing_id"] != lst["_id"] for p in purchases)


def test_notifications_transaction_and_stats(lseller, lbuyer, admin):
    before = lseller.get("/api/users/me").json() if lseller.get("/api/users/me").status_code == 200 else {}
    lst = active_listing(lseller, admin, starting_bid=20)
    bid(lbuyer, lst["_id"], 80)
    expire(lst["_id"])
    wait_status(lst["_id"], ("sold",))

    def notes(actor):
        return [n for n in actor.get("/api/notifications").json()["notifications"] if n["listing_id"] == lst["_id"]]

    wait_for(lambda: any("won" in n["message"].lower() for n in notes(lbuyer)))
    wait_for(lambda: any("sold" in n["message"].lower() for n in notes(lseller)))

    purchases = [p for p in lbuyer.get("/api/users/me/purchases").json()["purchases"] if p["listing_id"] == lst["_id"]]
    sales = [s for s in lseller.get("/api/users/me/sales").json()["sales"] if s["listing_id"] == lst["_id"]]
    assert len(purchases) == 1 and len(sales) == 1
    assert purchases[0]["amount"] == 20 and purchases[0]["status"] == "pending_payment"
    assert sales[0]["buyer_id"] == lbuyer.id

    r = lseller.get("/api/auth/me")
    if r.status_code == 200 and "total_sales" in r.json():
        assert r.json()["total_sales"] == 1
        assert r.json()["total_sales_amount"] == 20
    rb = lbuyer.get("/api/auth/me")
    if rb.status_code == 200 and "auctions_won" in rb.json():
        assert rb.json()["auctions_won"] == 1


def _sniper_status(sid):
    out = {}

    async def run():
        eng = create_async_engine(_db_url())
        try:
            async with eng.connect() as conn:
                out["s"] = (await conn.execute(text("SELECT status FROM sniper_bids WHERE id=:i"), {"i": sid})).scalar_one()
        finally:
            await eng.dispose()
    asyncio.run(run())
    return out["s"]


def _create_sniper(actor, lid, max_bid):
    r = actor.post(f"/api/listings/{lid}/sniper-bid", json={"max_bid": max_bid, "minutes_before_end": 5})
    assert r.status_code == 200, r.text
    out = {}

    async def run():
        eng = create_async_engine(_db_url())
        try:
            async with eng.connect() as conn:
                out["id"] = (await conn.execute(
                    text("SELECT id FROM sniper_bids WHERE listing_id=:l AND user_id=:u"),
                    {"l": lid, "u": actor.id})).scalar_one()
        finally:
            await eng.dispose()
    asyncio.run(run())
    return out["id"]


def test_sniper_executes(lseller, lbuyer, admin):
    lst = active_listing(lseller, admin, starting_bid=10)
    sid = _create_sniper(lbuyer, lst["_id"], 75)
    db_exec("UPDATE sniper_bids SET execute_at = now() - interval '1 minute' WHERE id = :i", i=sid)
    wait_for(lambda: _sniper_status(sid) != "pending")
    assert _sniper_status(sid) == "executed"
    l = get_listing(lst["_id"])
    assert l["highest_bidder_id"] == lbuyer.id
    assert l["bid_count"] == 1 and l["status"] == "active"


def test_sniper_on_ended_listing_fails(lseller, lbuyer, admin):
    lst = active_listing(lseller, admin, starting_bid=10)
    sid = _create_sniper(lbuyer, lst["_id"], 75)
    db_exec("UPDATE sniper_bids SET execute_at = now() - interval '2 minutes' WHERE id = :i", i=sid)
    db_exec("UPDATE listings SET end_time = now() - interval '1 minute' WHERE id = :i", i=lst["_id"])
    wait_for(lambda: _sniper_status(sid) != "pending")
    assert _sniper_status(sid) == "failed"
    wait_status(lst["_id"], ("unsold",))
    assert get_listing(lst["_id"])["bid_count"] == 0


def test_accept_offer_on_sold_listing_400(lseller, lbuyer, admin):
    lst = active_listing(lseller, admin, starting_bid=10, accepts_best_offer=True)
    r = lbuyer.post(f"/api/listings/{lst['_id']}/best-offer", json={"offer_amount": 8})
    assert r.status_code == 200, r.text
    oid = r.json()["offer_id"]
    bid(lbuyer, lst["_id"], 50)
    expire(lst["_id"])
    wait_status(lst["_id"], ("sold",))
    r = lseller.put(f"/api/offers/{oid}/respond", params={"action": "accept"})
    assert r.status_code == 400 and r.json()["detail"] == "Listing is no longer active"
    r = lseller.put(f"/api/offers/{oid}/respond", params={"action": "decline"})
    assert r.status_code == 200
