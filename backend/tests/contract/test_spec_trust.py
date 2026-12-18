"""Client spec v1.0: ratings, Verified badge and tiers, public profile, admin report handling."""
import uuid

import pytest

from conftest import (register_user, active_listing, create_listing, get_listing, db_exec, new_client, is_iso)


# ---------------- helpers ----------------

def sale(seller, admin, buyer=None, **listing):
    """A finished sale through buy-it-now. Returns (buyer, transaction id)."""
    buyer = buyer or register_user("trbuyer")
    lst = active_listing(seller, admin, buy_it_now_price=50, **listing)
    assert buyer.post(f"/api/listings/{lst['_id']}/buy-now").status_code == 200
    tid = next(p["_id"] for p in buyer.get("/api/users/me/purchases").json()["purchases"]
               if p["listing"]["_id"] == lst["_id"])
    return buyer, tid


def rate(actor, tid, rating, comment="ok"):
    return actor.post(f"/api/transactions/{tid}/feedback", json={"rating": rating, "comment": comment})


def tx_row(tid):
    return db_exec("SELECT status, completed_at FROM transactions WHERE id = :id", id=tid)[0]


def profile(user_id):
    r = new_client().get(f"/api/users/{user_id}/profile")
    assert r.status_code == 200
    return r.json()


def completed_sale(seller, admin, buyer=None):
    buyer, tid = sale(seller, admin, buyer)
    assert rate(buyer, tid, "positive").status_code == 200
    assert tx_row(tid)[0] == "completed"
    return buyer, tid


# ---------------- rating -> transaction status ----------------

@pytest.mark.parametrize("rating,status", [("positive", "completed"), ("neutral", "disputed"), ("negative", "failed")])
def test_single_rating_sets_transaction_status(admin, rating, status):
    seller = register_user("trs")
    buyer, tid = sale(seller, admin)
    assert tx_row(tid)[0] == "pending_payment"
    assert rate(buyer, tid, rating).status_code == 200
    got, completed_at = tx_row(tid)
    assert got == status
    assert (completed_at is not None) == (status == "completed")
    # the transaction endpoint shows the same status to both parties
    assert seller.get(f"/api/transactions/{tid}").json()["status"] == status


@pytest.mark.parametrize("first,second,status", [
    ("positive", "positive", "completed"),
    ("positive", "neutral", "disputed"),
    ("neutral", "positive", "disputed"),
    ("positive", "negative", "failed"),
    ("neutral", "negative", "failed"),
    ("negative", "positive", "failed"),
])
def test_mixed_ratings_resolve_to_worst_outcome(admin, first, second, status):
    seller = register_user("trm")
    buyer, tid = sale(seller, admin)
    assert rate(buyer, tid, first).status_code == 200
    assert rate(seller, tid, second).status_code == 200
    got, completed_at = tx_row(tid)
    assert got == status
    assert (completed_at is not None) == (status == "completed")


def test_rating_notifies_the_other_party(admin):
    seller = register_user("trn")
    buyer, tid = sale(seller, admin)
    assert rate(buyer, tid, "neutral").status_code == 200
    notes = [n for n in seller.get("/api/notifications").json()["notifications"] if n["type"] == "feedback"]
    assert len(notes) == 1 and "yellow" in notes[0]["message"]


def test_second_rating_from_same_user_is_409(admin):
    seller = register_user("trd")
    buyer, tid = sale(seller, admin)
    assert rate(buyer, tid, "positive").status_code == 200
    r = rate(buyer, tid, "negative")
    assert r.status_code == 409 and r.json()["detail"] == "You have already rated this transaction"
    # the sell side gets its own single rating, and also only one
    assert rate(seller, tid, "positive").status_code == 200
    assert rate(seller, tid, "neutral").status_code == 409
    n = db_exec("SELECT count(*) FROM feedback WHERE transaction_id = :id", id=tid)[0][0]
    assert n == 2
    assert tx_row(tid)[0] == "completed"  # the rejected second ratings changed nothing


# ---------------- Verified badge ----------------

def test_verified_after_exactly_two_completed_transactions(admin):
    seller = register_user("trv")
    lst_before = active_listing(seller, admin)  # listed before any sale: its snapshot must follow
    assert profile(seller.id)["verified"] is False
    assert get_listing(lst_before["_id"])["seller_verified"] is False

    completed_sale(seller, admin)
    p = profile(seller.id)
    assert p["completed_transactions"] == 1 and p["verified"] is False
    assert get_listing(lst_before["_id"])["seller_verified"] is False

    completed_sale(seller, admin)
    p = profile(seller.id)
    assert p["completed_transactions"] == 2 and p["verified"] is True
    detail = get_listing(lst_before["_id"])
    assert detail["seller_verified"] is True and detail["seller_info"]["verified"] is True
    # lot cards come from the list endpoint, which reads the refreshed snapshot
    cards = new_client().get("/api/listings", params={"seller_id": seller.id}).json()["listings"]
    assert cards and all(c["seller_verified"] for c in cards)
    # and a listing made after that starts verified
    assert create_listing(seller)["seller_verified"] is True


def test_disputed_and_failed_do_not_count_towards_verified(admin):
    seller = register_user("trvx")
    for rating in ("neutral", "negative"):
        buyer, tid = sale(seller, admin)
        assert rate(buyer, tid, rating).status_code == 200
    # a completed one on top: still only 1 completed
    completed_sale(seller, admin)
    p = profile(seller.id)
    assert p["completed_transactions"] == 1 and p["verified"] is False
    assert (p["ratings"]["green"], p["ratings"]["yellow"], p["ratings"]["red"]) == (1, 1, 1)


def test_buying_and_selling_both_count(admin):
    both = register_user("trboth")
    completed_sale(both, admin)            # sold one
    other_seller = register_user("trbs")
    completed_sale(other_seller, admin, buyer=both)  # bought one
    p = profile(both.id)
    assert p["completed_transactions"] == 2 and p["verified"] is True
    assert p["id_checked"] is False  # ID check is a separate badge


def test_id_checked_is_separate_from_verified(admin):
    u = register_user("trid")
    db_exec("UPDATE users SET verification_badge = true, verification_status = 'verified' WHERE id = :id", id=u.id)
    p = profile(u.id)
    assert p["id_checked"] is True and p["verified"] is False and p["verification_badge"] is True
    admin_row = next(x for x in admin.get("/api/admin/users", params={"search": u.email}).json()["users"]
                     if x["_id"] == u.id)
    assert admin_row["id_checked"] is True and admin_row["verified"] is False and admin_row["tiers"] == []


# ---------------- tiers ----------------

def seed_history(user_id, role, n_completed, n_red=0, n_yellow=0):
    """Insert completed transactions (user as seller or buyer) with ratings received, straight into the DB."""
    other = register_user("trtier").id
    seller_id, buyer_id = (user_id, other) if role == "seller" else (other, user_id)
    ftype = "buyer_to_seller" if role == "seller" else "seller_to_buyer"
    from_id = buyer_id if role == "seller" else seller_id
    total = n_completed
    for i in range(total):
        tid = uuid.uuid4().hex
        db_exec("INSERT INTO transactions (id, seller_id, buyer_id, amount, status, completed_at) "
                "VALUES (:id, :s, :b, 10, 'completed', now())", id=tid, s=seller_id, b=buyer_id)
        rating = "negative" if i < n_red else "neutral" if i < n_red + n_yellow else "positive"
        db_exec("INSERT INTO feedback (id, transaction_id, from_user_id, to_user_id, rating, comment, feedback_type) "
                "VALUES (:id, :t, :f, :to, :r, 'x', :ft)",
                id=uuid.uuid4().hex, t=tid, f=from_id, to=user_id, r=rating, ft=ftype)


@pytest.mark.parametrize("role,tier", [("seller", "top_seller"), ("buyer", "power_bidder")])
def test_tier_thresholds(role, tier):
    def tiers_of(**kw):
        u = register_user("trtu")
        seed_history(u.id, role, **kw)
        return profile(u.id)["tiers"]

    assert tiers_of(n_completed=10) == [tier]
    assert tiers_of(n_completed=9) == []                      # not enough transactions
    assert tiers_of(n_completed=10, n_red=1) == []            # 90% green
    assert tiers_of(n_completed=20, n_red=1) == [tier]        # exactly 95% green
    assert tiers_of(n_completed=20, n_yellow=2) == []         # 90% green


def test_tiers_are_per_role():
    u = register_user("trtr")
    seed_history(u.id, "seller", 10)
    p = profile(u.id)
    assert p["tiers"] == ["top_seller"] and p["verified"] is True
    assert p["ratings"] == {"green": 10, "yellow": 0, "red": 0, "total_ratings": 10, "green_percentage": 100.0}


# ---------------- public profile ----------------

REQUIRED_PROFILE = {"id", "display_name", "avatar_url", "city", "member_since", "verified", "id_checked", "tiers",
                    "ratings", "active_listings", "preferred_exchange"}
PRIVATE_KEYS = {"email", "postal_code", "password_hash", "bids", "bid_history", "watchlist", "email_prefs", "role",
                "is_banned", "is_suspended", "total_bids_placed", "auctions_won", "email_verified", "deleted_at"}


def test_public_profile_has_required_fields_and_nothing_private(admin):
    u = register_user("trpub")
    buyer = register_user("trpubb")
    lst = active_listing(u, admin)
    buyer.post(f"/api/listings/{lst['_id']}/bid", json={"max_bid": 20})  # bid history stays private
    db_exec("UPDATE users SET display_name = 'Handy Han', avatar_url = '/api/uploads/a.png', "
            "preferred_exchange = '[\"cash_pickup\", \"etransfer\"]'::jsonb WHERE id = :id", id=u.id)
    d = profile(u.id)
    assert REQUIRED_PROFILE <= set(d)
    assert d["display_name"] == "Handy Han" and d["full_name"] == "Handy Han"
    assert d["avatar_url"] == "/api/uploads/a.png" and d["city"] == "Vancouver" and is_iso(d["member_since"])
    assert d["preferred_exchange"] == ["cash_pickup", "etransfer"]
    assert d["active_listings"] == 1
    assert not (PRIVATE_KEYS & set(d))
    assert u.email not in str(d) and u.name not in str(d)  # the real name is not shown when a handle is set
    # the bidder's own public page carries no bid information either
    bd = profile(buyer.id)
    assert not (PRIVATE_KEYS & set(bd)) and bd["preferred_exchange"] == []
    assert "V6B" not in str(bd)


def test_public_feedback_comment_uses_public_name(admin):
    seller = register_user("trfs")
    buyer, tid = sale(seller, admin)
    db_exec("UPDATE users SET display_name = 'Pat the Buyer' WHERE id = :id", id=buyer.id)
    assert rate(buyer, tid, "positive", "Smooth pickup").status_code == 200
    f = new_client().get(f"/api/users/{seller.id}/feedback").json()["feedback"][0]
    assert f["comment"] == "Smooth pickup" and f["from_user_public_name"] == "Pat the Buyer"
    assert is_iso(f["created_at"])
    # without a handle the name is masked
    buyer2, tid2 = sale(seller, admin)
    assert rate(buyer2, tid2, "positive").status_code == 200
    names = [x["from_user_public_name"] for x in new_client().get(f"/api/users/{seller.id}/feedback").json()["feedback"]]
    assert buyer2.name not in names and any("***" in n for n in names)


# ---------------- admin: reported listings ----------------

def report(listing_id, reporter, reason=None):
    reason = reason or f"spam-{uuid.uuid4().hex[:8]}"
    r = reporter.post(f"/api/listings/{listing_id}/report", json={"reason": reason, "description": "looks off"})
    assert r.status_code == 200
    return reason


def find_report(admin, reason, status="all"):
    rep = admin.get("/api/admin/reports", params={"status": status, "limit": 100}).json()
    return next((x for x in rep["reports"] if x["reason"] == reason), None)


def handle(admin, rid, action, note=None):
    body = {"action": action}
    if note is not None:
        body["admin_note"] = note
    return admin.put(f"/api/admin/reports/{rid}", json=body)


def test_report_actions_need_admin(seller, buyer1, anon, admin):
    lst = active_listing(seller, admin)
    reason = report(lst["_id"], buyer1)
    rid = find_report(admin, reason)["_id"]
    assert handle(buyer1, rid, "dismiss").status_code == 403
    assert anon.put(f"/api/admin/reports/{rid}", json={"action": "dismiss"}).status_code == 401
    assert find_report(admin, reason)["status"] == "pending"
    assert handle(admin, "0" * 24, "dismiss").status_code == 404
    assert admin.put(f"/api/admin/reports/{rid}", json={"action": "nuke"}).status_code == 422


@pytest.mark.parametrize("action,status,resolution", [
    ("dismiss", "dismissed", "dismissed"),
    ("resolve", "resolved", "resolved"),
])
def test_report_dismiss_and_resolve(admin, buyer1, action, status, resolution):
    seller = register_user("trrp")
    lst = active_listing(seller, admin)
    reason = report(lst["_id"], buyer1)
    rid = find_report(admin, reason)["_id"]
    r = handle(admin, rid, action, "  checked it  ")
    assert r.status_code == 200 and r.json()["resolution"] == resolution
    got = find_report(admin, reason)
    assert got["status"] == status and got["resolution"] == resolution and got["admin_note"] == "checked it"
    assert got["resolved_by"] == admin.id and is_iso(got["resolved_at"])
    assert get_listing(lst["_id"])["status"] == "active"  # no side effects on the listing or the seller
    assert db_exec("SELECT is_suspended FROM users WHERE id = :id", id=seller.id)[0][0] is False
    # a handled report cannot be handled twice
    assert handle(admin, rid, "dismiss").status_code == 409


def test_report_remove_listing(admin, buyer1):
    seller = register_user("trrl")
    lst = active_listing(seller, admin)
    reason = report(lst["_id"], buyer1)
    rid = find_report(admin, reason)["_id"]
    assert handle(admin, rid, "remove_listing", "scam").status_code == 200
    assert get_listing(lst["_id"])["status"] == "rejected"
    got = find_report(admin, reason)
    assert got["status"] == "resolved" and got["resolution"] == "listing_removed" and got["admin_note"] == "scam"
    assert got["resolved_by"] == admin.id and got["resolved_by_name"]
    notes = [n for n in seller.get("/api/notifications").json()["notifications"]
             if n["listing_id"] == lst["_id"] and "removed" in n["message"]]
    assert len(notes) == 1
    assert db_exec("SELECT is_suspended FROM users WHERE id = :id", id=seller.id)[0][0] is False


def test_report_suspend_seller(admin, buyer1):
    seller = register_user("trrs")
    lst = active_listing(seller, admin)
    reason = report(lst["_id"], buyer1)
    rid = find_report(admin, reason)["_id"]
    assert handle(admin, rid, "suspend_seller").status_code == 200
    assert db_exec("SELECT is_suspended FROM users WHERE id = :id", id=seller.id)[0][0] is True
    got = find_report(admin, reason)
    assert got["status"] == "resolved" and got["resolution"] == "seller_suspended" and got["resolved_by"] == admin.id
    assert get_listing(lst["_id"])["status"] == "active"  # suspending the seller does not remove the listing


def test_reports_filter_and_counts(admin, buyer1):
    seller = register_user("trrf")
    lst = active_listing(seller, admin)
    open_reason, done_reason = report(lst["_id"], buyer1), report(lst["_id"], buyer1)
    before = admin.get("/api/admin/stats").json()["pending_reports"]
    rid = find_report(admin, done_reason)["_id"]
    assert handle(admin, rid, "dismiss").status_code == 200
    assert admin.get("/api/admin/stats").json()["pending_reports"] == before - 1

    assert find_report(admin, open_reason, "open") and not find_report(admin, open_reason, "handled")
    assert find_report(admin, done_reason, "handled") and not find_report(admin, done_reason, "open")
    assert find_report(admin, open_reason, "pending")  # old name still works
    open_list = admin.get("/api/admin/reports", params={"status": "open", "limit": 100}).json()
    assert all(x["status"] == "pending" and x["resolution"] is None for x in open_list["reports"])
    assert admin.get("/api/admin/reports", params={"status": "bogus"}).status_code == 422
    # the list default is still the open queue
    assert admin.get("/api/admin/reports").json()["total"] == open_list["total"]


# ---------------- admin: drafts, duplicates, fee ----------------

def test_drafts_are_hidden_from_admin(admin):
    seller = register_user("trdr")
    before = admin.get("/api/admin/stats").json()
    lid = uuid.uuid4().hex
    db_exec("INSERT INTO listings (id, title, category, description, starting_bid, current_bid, seller_id, seller_name, status) "
            "VALUES (:id, 'Draft thing', 'Electronics', 'wip', 10, 10, :s, 'x', 'draft')", id=lid, s=seller.id)
    after = admin.get("/api/admin/stats").json()
    assert after["total_listings"] == before["total_listings"]
    assert after["pending_listings"] == before["pending_listings"]
    for params in ({}, {"status": "draft"}, {"status": "pending"}):
        rows = admin.get("/api/admin/listings", params={**params, "limit": 100}).json()["listings"]
        assert lid not in [x["_id"] for x in rows], params
    total_all = admin.get("/api/admin/listings").json()["total"]
    db_exec("UPDATE listings SET status = 'pending' WHERE id = :id", id=lid)  # submitted: now it shows
    assert admin.get("/api/admin/listings").json()["total"] == total_all + 1


def test_admin_listing_rows_carry_duplicate_of(admin):
    seller = register_user("trdup")
    original = active_listing(seller, admin)
    dup = create_listing(seller)
    db_exec("UPDATE listings SET duplicate_of = :o WHERE id = :id", o=original["_id"], id=dup["_id"])
    rows = admin.get("/api/admin/listings", params={"status": "pending", "limit": 100}).json()["listings"]
    mine = next(x for x in rows if x["_id"] == dup["_id"])
    assert mine["duplicate_of"] == original["_id"]


def test_platform_fee_is_free(admin):
    assert admin.get("/api/admin/stats").json()["platform_revenue"] == 0


# ---------------- homepage fixed-price section ----------------

def test_fixed_price_filter_for_homepage(seller, admin):
    fixed = active_listing(seller, admin, listing_type="fixed_price", starting_bid=40, buy_it_now_price=40)
    active_listing(seller, admin)  # an auction: must not appear
    d = new_client().get("/api/listings", params={"listing_type": "fixed_price", "limit": 8}).json()
    assert 1 <= len(d["listings"]) <= 8
    assert all(x["listing_type"] == "fixed_price" and x["status"] == "active" for x in d["listings"])
    newest = new_client().get("/api/listings", params={"listing_type": "fixed_price", "limit": 8, "sort": "newly_listed"}).json()
    assert newest["listings"][0]["_id"] == fixed["_id"]
