"""Client spec v1.0 sections 2, 3, 5 (account settings) and 8: sign-up consent, email confirmation, welcome step,
sign-in lockout, display name and avatar, and the "download my data" export.

Needs the server started with EMAIL_DEV_CAPTURE_DIR (SMTP_HOST unset); set the same variable for pytest.
"""
import json
import os
import re
import time
import uuid
from pathlib import Path

import pytest

from conftest import (
    PASSWORD, PNG_BYTES, active_listing, create_listing, db_exec, get_listing, listing_body, new_client, register_user,
)

MAIL_DIR = os.environ.get("EMAIL_DEV_CAPTURE_DIR", "/tmp/claude-1000/s/621042197685/scratchpad/mail-auth")
UNVERIFIED = "Please confirm your email address first."


def mails_for(email, subject_start="Confirm your BidCa email", n=1, timeout=5):
    end = time.time() + timeout
    while True:
        out = []
        d = Path(MAIL_DIR)
        for f in sorted(d.glob("*.json")) if d.exists() else []:
            try:
                m = json.loads(f.read_text())
            except ValueError:
                continue
            if m["to"].lower() == email.lower() and m["subject"].startswith(subject_start):
                out.append(m)
        if len(out) >= n or time.time() > end:
            return out
        time.sleep(0.1)


def token_from(mail):
    return re.search(r"/verify-email\?token=([\w-]+)", mail["text"]).group(1)


def register_raw(**overrides):
    uid = uuid.uuid4().hex[:10]
    body = {"email": f"contract_sa_{uid}@example.com", "password": PASSWORD, "full_name": f"Spec {uid}",
            "city": "Vancouver", "postal_code": "V6B 1A1", "age_confirmed": True, "terms_accepted": True}
    body.update(overrides)
    c = new_client()
    r = c.post("/api/auth/register", json=body)
    return c, r, body


def unverified():
    return register_user("unver", verified=False)


# ---------------- sign-up consent and city ----------------

@pytest.mark.parametrize("field,expect", [("age_confirmed", "19"), ("terms_accepted", "Terms")])
def test_register_requires_consent(field, expect):
    uid = uuid.uuid4().hex[:10]
    payload = {"email": f"contract_sa_{uid}@example.com", "password": PASSWORD, "full_name": "X",
               "city": "Vancouver", "postal_code": "V6B 1A1", "age_confirmed": True, "terms_accepted": True}
    explicit_false = {**payload, field: False}
    omitted = {k: v for k, v in payload.items() if k != field}
    for body in (explicit_false, omitted):
        r = new_client().post("/api/auth/register", json=body)
        assert r.status_code == 400, r.text
        assert expect in r.json()["detail"]
    assert db_exec("SELECT count(*) FROM users WHERE email = :e", e=payload["email"])[0][0] == 0


def test_register_stores_consent_timestamps_and_starts_unverified():
    c, r, body = register_raw()
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["email_verified"] is False and d["onboarding_completed"] is False
    row = db_exec("SELECT age_confirmed_at, terms_accepted_at, email_verified FROM users WHERE id = :i", i=d["id"])[0]
    assert row[0] is not None and row[1] is not None and row[2] is False
    me = c.get("/api/auth/me").json()
    assert me["email_verified"] is False and me["onboarding_completed"] is False


def test_register_city_must_be_a_bc_city():
    _, r, _ = register_raw(city="Calgary")
    assert r.status_code == 400 and "British Columbia city" in r.json()["detail"]


# ---------------- email confirmation ----------------

def test_verification_email_and_token_flow():
    c, r, body = register_raw()
    uid = r.json()["id"]
    mails = mails_for(body["email"])
    assert len(mails) == 1
    m = mails[0]
    assert "/verify-email?token=" in m["text"] and "Confirm my email" in m["html"] and "<script" not in m["html"]
    raw = token_from(m)
    # stored hashed, never raw
    hashes = [x[0] for x in db_exec("SELECT token_hash FROM email_verification_tokens WHERE user_id = :i", i=uid)]
    assert len(hashes) == 1 and hashes[0] != raw and len(hashes[0]) == 64
    exp = db_exec("SELECT expires_at - created_at FROM email_verification_tokens WHERE user_id = :i", i=uid)[0][0]
    assert 47.9 * 3600 < exp.total_seconds() < 48.1 * 3600

    anon = new_client()  # link may be opened in a different browser
    r = anon.post("/api/auth/verify-email", json={"token": raw})
    assert r.status_code == 200 and r.json()["email_verified"] is True
    me = c.get("/api/auth/me").json()
    assert me["email_verified"] is True and me["email_verified_at"]
    # single use
    r = anon.post("/api/auth/verify-email", json={"token": raw})
    assert r.status_code == 400 and "expired or was already used" in r.json()["detail"]


def test_verification_token_expired_and_unknown():
    c, r, body = register_raw()
    uid = r.json()["id"]
    raw = token_from(mails_for(body["email"])[0])
    db_exec("UPDATE email_verification_tokens SET expires_at = now() - interval '1 minute' WHERE user_id = :i", i=uid)
    r = new_client().post("/api/auth/verify-email", json={"token": raw})
    assert r.status_code == 400
    assert c.get("/api/auth/me").json()["email_verified"] is False
    assert new_client().post("/api/auth/verify-email", json={"token": "nope"}).status_code == 400
    assert new_client().post("/api/auth/verify-email", json={}).status_code == 422


def test_resend_rate_limit_and_new_token_replaces_old():
    c, r, body = register_raw()
    uid = r.json()["id"]
    first = token_from(mails_for(body["email"])[0])
    # one email per 60 seconds
    r = c.post("/api/auth/resend-verification")
    assert r.status_code == 429 and "Wait" in r.json()["detail"]
    # after the gap a new one goes out and the old link stops working
    db_exec("UPDATE email_verification_tokens SET created_at = now() - interval '2 minutes' WHERE user_id = :i", i=uid)
    r = c.post("/api/auth/resend-verification")
    assert r.status_code == 200 and r.json()["email_verified"] is False
    mails = mails_for(body["email"], n=2)
    assert len(mails) == 2
    second = token_from(mails[-1])
    assert second != first
    assert new_client().post("/api/auth/verify-email", json={"token": first}).status_code == 400
    # five per day: tokens so far = 2; allow up to 5 in total, then 429
    for _ in range(3):
        db_exec("UPDATE email_verification_tokens SET created_at = now() - interval '2 minutes' WHERE user_id = :i", i=uid)
        assert c.post("/api/auth/resend-verification").status_code == 200
    db_exec("UPDATE email_verification_tokens SET created_at = now() - interval '2 minutes' WHERE user_id = :i", i=uid)
    r = c.post("/api/auth/resend-verification")
    assert r.status_code == 429 and "too many" in r.json()["detail"]
    # the newest link still confirms
    latest = token_from(mails_for(body["email"], n=5)[-1])
    assert new_client().post("/api/auth/verify-email", json={"token": latest}).status_code == 200


def test_resend_requires_login_and_noop_when_verified(anon, buyer1):
    assert anon.post("/api/auth/resend-verification").status_code == 401
    r = buyer1.post("/api/auth/resend-verification")
    assert r.status_code == 200 and r.json()["email_verified"] is True


def test_unverified_user_can_log_in_and_browse():
    u = unverified()
    c = new_client()
    r = c.post("/api/auth/login", json={"email": u.email, "password": PASSWORD})
    assert r.status_code == 200 and r.json()["email_verified"] is False
    assert u.get("/api/listings").status_code == 200
    assert u.get("/api/users/me/watchlist").status_code == 200


def test_unverified_user_blocked_from_every_committing_action(seller, admin):
    u = unverified()
    lst = active_listing(seller, admin, buy_it_now_price=80, accepts_best_offer=True)
    lid = lst["_id"]
    calls = [
        ("bid", u.post(f"/api/listings/{lid}/bid", json={"max_bid": 50})),
        ("buy-now", u.post(f"/api/listings/{lid}/buy-now")),
        ("offer", u.post(f"/api/listings/{lid}/best-offer", json={"offer_amount": 20})),
        ("snipe", u.post(f"/api/listings/{lid}/sniper-bid", json={"max_bid": 50, "minutes_before_end": 5})),
        ("create listing", u.post("/api/listings", json=listing_body())),
        ("report", u.post(f"/api/listings/{lid}/report", json={"reason": "scam", "description": "looks wrong"})),
        ("feedback", u.post("/api/transactions/does-not-matter/feedback", json={"rating": "positive", "comment": "ok"})),
        ("id verification", u.post("/api/verification/submit", json={"government_id_url": "a", "selfie_url": "b"})),
        ("offer respond", u.put("/api/offers/x/respond", params={"action": "accept"})),
        ("counter response", u.put("/api/offers/x/counter-response", json={"action": "accept"})),
    ]
    for name, r in calls:
        assert r.status_code == 403, (name, r.status_code, r.text)
        assert r.json()["detail"] == UNVERIFIED, name
    # nothing slipped through
    assert get_listing(lid)["bid_count"] == 0


def test_confirming_email_unlocks_actions(seller, admin):
    c, r, body = register_raw()
    lst = active_listing(seller, admin)
    assert c.post(f"/api/listings/{lst['_id']}/bid", json={"max_bid": 30}).status_code == 403
    raw = token_from(mails_for(body["email"])[0])
    assert new_client().post("/api/auth/verify-email", json={"token": raw}).status_code == 200
    assert c.post(f"/api/listings/{lst['_id']}/bid", json={"max_bid": 30}).status_code == 200
    assert c.post("/api/listings", json=listing_body()).status_code == 201


def test_admin_is_verified(admin):
    assert admin.get("/api/auth/me").json()["email_verified"] is True


# ---------------- welcome walkthrough ----------------

def test_onboarding_complete():
    u = unverified()  # the welcome step is not gated on email confirmation
    assert u.get("/api/auth/me").json()["onboarding_completed"] is False
    r = u.post("/api/account/onboarding-complete")
    assert r.status_code == 200 and r.json()["onboarding_completed"] is True
    me = u.get("/api/auth/me").json()
    assert me["onboarding_completed"] is True and me["onboarding_completed_at"]
    first = me["onboarding_completed_at"]
    u.post("/api/account/onboarding-complete")  # idempotent, keeps the first time
    assert u.get("/api/auth/me").json()["onboarding_completed_at"] == first
    assert new_client().post("/api/account/onboarding-complete").status_code == 401


# ---------------- sign-in ----------------

def attempts(identifier):
    rows = db_exec("SELECT count, locked_until FROM login_attempts WHERE identifier = :i", i=identifier)
    return rows[0] if rows else None


def test_login_failure_message_is_generic():
    u = register_user("generic")
    c = new_client()
    unknown = c.post("/api/auth/login", json={"email": f"nobody_{uuid.uuid4().hex}@example.com", "password": "x"})
    wrong = c.post("/api/auth/login", json={"email": u.email, "password": "wrong-password"})
    assert unknown.status_code == wrong.status_code == 401
    assert unknown.json() == wrong.json() == {"detail": "Invalid email or password"}


def test_lockout_is_twelve_hours_after_five_failures():
    u = register_user("lock12")
    c = new_client()
    codes = [c.post("/api/auth/login", json={"email": u.email, "password": "bad"}).status_code for _ in range(5)]
    assert codes == [401, 401, 401, 401, 429]
    count, locked_until = attempts(u.email)
    assert count == 5
    hours = db_exec("SELECT extract(epoch FROM (locked_until - now())) / 3600 FROM login_attempts WHERE identifier = :i", i=u.email)[0][0]
    assert 11.9 < float(hours) <= 12.0
    # correct password is refused while locked, with a message naming the wait
    r = c.post("/api/auth/login", json={"email": u.email, "password": PASSWORD})
    assert r.status_code == 429 and "12 hours" in r.json()["detail"]
    # lock over -> sign in works and the count is cleared
    db_exec("UPDATE login_attempts SET locked_until = now() - interval '1 minute' WHERE identifier = :i", i=u.email)
    assert c.post("/api/auth/login", json={"email": u.email, "password": PASSWORD}).status_code == 200
    assert attempts(u.email) is None


def test_success_resets_the_failure_count():
    u = register_user("lockreset")
    c = new_client()
    for _ in range(4):
        assert c.post("/api/auth/login", json={"email": u.email, "password": "bad"}).status_code == 401
    assert c.post("/api/auth/login", json={"email": u.email, "password": PASSWORD}).status_code == 200
    assert attempts(u.email) is None
    for _ in range(4):
        assert c.post("/api/auth/login", json={"email": u.email, "password": "bad"}).status_code == 401
    assert c.post("/api/auth/login", json={"email": u.email, "password": PASSWORD}).status_code == 200


def test_forgot_password_does_not_reveal_whether_email_exists():
    u = register_user("forgotgeneric")
    c = new_client()
    known = c.post("/api/auth/forgot-password", json={"email": u.email})
    unknown = c.post("/api/auth/forgot-password", json={"email": f"nobody_{uuid.uuid4().hex}@example.com"})
    assert known.status_code == unknown.status_code == 200
    assert known.json() == unknown.json()
    assert mails_for(u.email, "Reset your BidCa password")  # the real account still gets its email


# ---------------- display name ----------------

@pytest.mark.parametrize("bad", ["a", "x" * 31, "Hello <b>", "semi;colon", "emoji \U0001F600", "a/b"])
def test_display_name_validation(bad):
    u = register_user("dnbad")
    r = u.put("/api/users/me", json={"display_name": bad})
    assert r.status_code == 400, (bad, r.text)
    assert u.get("/api/auth/me").json()["display_name"] is None


def test_display_name_trimmed_cleared_and_used_publicly(admin):
    u = register_user("dnpub")
    buyer = register_user("dnbuyer")
    lst = active_listing(u, admin, buy_it_now_price=60)
    r = u.put("/api/users/me", json={"display_name": "  Cool_Seller-9.x  "})
    assert r.status_code == 200 and r.json()["display_name"] == "Cool_Seller-9.x"
    assert r.json()["full_name"] == u.name  # private name untouched
    assert get_listing(lst["_id"])["seller_name"] == "Cool_Seller-9.x"  # existing listings follow
    assert create_listing(u)["seller_name"] == "Cool_Seller-9.x"  # new listings use it
    # bidder name snapshot
    buyer.put("/api/users/me", json={"display_name": "Bid Handle"})
    assert buyer.post(f"/api/listings/{lst['_id']}/bid", json={"max_bid": 15}).status_code == 200
    assert get_listing(lst["_id"], u)["highest_bidder_name"] == "Bid Handle"  # seller sees the handle, not the full name
    anon_view = get_listing(lst["_id"])
    assert u.name not in json.dumps(anon_view) and buyer.name not in json.dumps(anon_view)
    # feedback snapshot
    lst2 = active_listing(u, admin, buy_it_now_price=70)
    assert buyer.post(f"/api/listings/{lst2['_id']}/buy-now").status_code == 200
    tid = [p for p in buyer.get("/api/users/me/purchases").json()["purchases"] if p["listing_id"] == lst2["_id"]][0]["_id"]
    assert buyer.post(f"/api/transactions/{tid}/feedback", json={"rating": "positive", "comment": "Smooth"}).status_code == 200
    fb = new_client().get(f"/api/users/{u.id}/feedback").json()["feedback"]
    assert fb and fb[0]["from_user_name"] == "Bid Handle"
    # clearing falls back to the full name
    r = u.put("/api/users/me", json={"display_name": "   "})
    assert r.json()["display_name"] is None
    assert get_listing(lst["_id"])["seller_name"] == u.name


# ---------------- avatar and exchange methods ----------------

def test_avatar_set_and_remove():
    u = register_user("avatar")
    up = u.post("/api/uploads", files={"file": ("me.png", PNG_BYTES, "image/png")})
    url = up.json()["url"]
    r = u.put("/api/users/me", json={"avatar_url": url})
    assert r.status_code == 200 and r.json()["avatar_url"] == url
    assert u.get("/api/auth/me").json()["avatar_url"] == url
    r = u.put("/api/users/me", json={"avatar_url": ""})
    assert r.status_code == 200 and r.json()["avatar_url"] is None
    assert u.get("/api/auth/me").json()["avatar_url"] is None


@pytest.mark.parametrize("bad", [
    "https://evil.example.com/a.png", "/uploads/listings/../../etc/passwd", "/uploads/listings/" + "a" * 32 + ".gif",
    "/uploads/listings/" + "a" * 32 + ".png",  # well formed but no such file
    "javascript:alert(1)", "/api/uploads/private/abc.png",
])
def test_avatar_url_rejected(bad):
    u = register_user("avatarbad")
    assert u.put("/api/users/me", json={"avatar_url": bad}).status_code == 400


def test_preferred_exchange():
    u = register_user("exch")
    r = u.put("/api/users/me", json={"preferred_exchange": ["etransfer", "cash_pickup", "etransfer"]})
    assert r.status_code == 200 and r.json()["preferred_exchange"] == ["etransfer", "cash_pickup"]
    assert u.put("/api/users/me", json={"preferred_exchange": ["bitcoin"]}).status_code == 400
    assert u.put("/api/users/me", json={"preferred_exchange": []}).json()["preferred_exchange"] == []


def test_account_update_leaves_other_fields_alone():
    u = register_user("partial")
    u.put("/api/users/me", json={"display_name": "Keep Me", "preferred_exchange": ["meet_public"]})
    u.put("/api/users/me", json={"city": "Victoria"})
    me = u.get("/api/auth/me").json()
    assert me["display_name"] == "Keep Me" and me["preferred_exchange"] == ["meet_public"] and me["city"] == "Victoria"


# ---------------- download my data ----------------

def test_export_contents_and_privacy(admin):
    me = register_user("export")
    other = register_user("exportother")
    other.post("/api/saved-searches", json={"name": "OtherSecretSearch", "query": "zzz"})
    # own data across every table
    mine = active_listing(me, admin, accepts_best_offer=True, buy_it_now_price=90)
    theirs = active_listing(other, admin, accepts_best_offer=True)
    assert me.post(f"/api/listings/{theirs['_id']}/bid", json={"max_bid": 25}).status_code == 200
    assert me.post(f"/api/listings/{theirs['_id']}/sniper-bid", json={"max_bid": 40, "minutes_before_end": 5}).status_code == 200
    assert me.post(f"/api/listings/{theirs['_id']}/watch").status_code == 200
    assert me.post("/api/saved-searches", json={"name": "MySearch", "query": "bike"}).status_code == 200
    assert me.post(f"/api/listings/{theirs['_id']}/best-offer", json={"offer_amount": 12}).status_code == 200
    # someone else bids on my listing with a secret maximum; a purchase gives me a transaction
    assert other.post(f"/api/listings/{mine['_id']}/bid", json={"max_bid": 77}).status_code == 200
    sale = active_listing(other, admin, buy_it_now_price=40)
    assert me.post(f"/api/listings/{sale['_id']}/buy-now").status_code == 200
    tid = [p for p in me.get("/api/users/me/purchases").json()["purchases"] if p["listing_id"] == sale["_id"]][0]["_id"]
    assert me.post(f"/api/transactions/{tid}/feedback", json={"rating": "positive", "comment": "Thanks"}).status_code == 200
    me.post("/api/verification/submit", json={"government_id_url": "/api/uploads/private/SECRETDOC1.png",
                                              "selfie_url": "/api/uploads/private/SECRETDOC2.png"})
    me.post(f"/api/listings/{theirs['_id']}/report", json={"reason": "spam", "description": "ReportText"})
    me.put("/api/users/me", json={"display_name": "Export Me", "preferred_exchange": ["cash_pickup"]})

    r = me.get("/api/account/export")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("application/json")
    assert "attachment" in r.headers["content-disposition"] and ".json" in r.headers["content-disposition"]
    d = r.json()
    for key in ["profile", "consent", "verification", "listings", "bids", "offers", "snipes", "transactions",
                "feedback_given", "feedback_received", "watchlist", "saved_searches", "notifications", "reports_filed"]:
        assert key in d, key
    assert d["profile"]["_id"] == me.id and d["profile"]["email"] == me.email
    assert d["profile"]["display_name"] == "Export Me" and d["profile"]["preferred_exchange"] == ["cash_pickup"]
    assert d["consent"]["age_confirmed_at"] and d["consent"]["terms_accepted_at"]
    assert [l["_id"] for l in d["listings"]] == [mine["_id"]]
    assert len(d["bids"]) == 1 and d["bids"][0]["listing_id"] == theirs["_id"]
    assert len(d["offers"]) == 1 and len(d["snipes"]) == 1 and len(d["watchlist"]) == 1
    assert [s["name"] for s in d["saved_searches"]] == ["MySearch"]
    assert len(d["transactions"]) == 1 and d["transactions"][0]["role"] == "buyer"
    assert len(d["feedback_given"]) == 1 and d["feedback_given"][0]["comment"] == "Thanks"
    assert d["verification"]["status"] == "pending" and len(d["verification"]["submissions"]) == 1
    assert [x["description"] for x in d["reports_filed"]] == ["ReportText"]

    raw = r.text
    pw_hash = db_exec("SELECT password_hash FROM users WHERE id = :i", i=me.id)[0][0]
    assert "password_hash" not in raw and pw_hash not in raw
    assert "SECRETDOC" not in raw and "government_id_url" not in raw and "selfie_url" not in raw  # document links
    assert '"token' not in raw.lower() and "token_hash" not in raw  # no token fields
    # other users' private data
    assert other.email not in raw and "OtherSecretSearch" not in raw
    assert other.id not in json.dumps(d["listings"])  # the leading bidder on my listing is not named
    assert d["listings"][0]["highest_bidder_max_bid"] is None and "77" not in json.dumps(d["listings"][0]["highest_bidder_max_bid"])


def test_export_requires_login(anon):
    assert anon.get("/api/account/export").status_code == 401


def test_export_works_for_unverified_user():
    u = unverified()
    r = u.get("/api/account/export")
    assert r.status_code == 200 and r.json()["profile"]["email_verified"] is False


# ---------------- PIPA: data destroyed when the account is deleted ----------------

def test_delete_account_destroys_id_documents_and_name_copies(admin, seller):
    u = register_user("pipadel")
    u.put("/api/users/me", json={"display_name": "Gone Soon"})
    lst = active_listing(seller, admin)
    assert u.post(f"/api/listings/{lst['_id']}/bid", json={"max_bid": 20}).status_code == 200
    # someone else outbids u, so u is no longer the top bidder and can delete the account
    assert register_user("pipaouter").post(f"/api/listings/{lst['_id']}/bid", json={"max_bid": 90}).status_code == 200
    u.post("/api/verification/submit", json={"government_id_url": "/api/uploads/private/a1.png",
                                             "selfie_url": "/api/uploads/private/b1.png"})
    assert db_exec("SELECT count(*) FROM verifications WHERE user_id = :i", i=u.id)[0][0] == 1
    r = u.c.request("DELETE", "/api/users/me", json={"password": PASSWORD})
    assert r.status_code == 200, r.text
    assert db_exec("SELECT count(*) FROM verifications WHERE user_id = :i", i=u.id)[0][0] == 0
    row = db_exec("SELECT display_name, avatar_url, full_name FROM users WHERE id = :i", i=u.id)[0]
    assert row[0] is None and row[1] is None and row[2] == "Deleted user"
    names = db_exec("SELECT bidder_name FROM bids WHERE bidder_id = :i", i=u.id)
    assert names and all(n[0] == "Deleted user" for n in names)
