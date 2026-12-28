import uuid

import pytest

from conftest import (PNG_BYTES, PASSWORD, Actor, active_listing, create_listing, get_listing, is_iso,
                      new_client, register_user)

ZERO = "0" * 24


def paged(admin, path, pred, **params):
    """Search through pages of an admin list until pred matches an item."""
    key = None
    for page in range(1, 30):
        d = admin.get(path, params={**params, "limit": 100, "page": page}).json()
        key = next(k for k in d if isinstance(d[k], list))
        for item in d[key]:
            if pred(item):
                return item
        if len(d[key]) < 100:
            break
    return None


# ---------------- guards on every admin route ----------------

ADMIN_ROUTES = [
    ("get", "/api/admin/stats", None),
    ("get", "/api/admin/listings", None),
    ("put", f"/api/admin/listings/{ZERO}", {"status": "active"}),
    ("delete", f"/api/admin/listings/{ZERO}", None),
    ("get", "/api/admin/users", None),
    ("put", f"/api/admin/users/{ZERO}", {"is_banned": False}),
    ("get", "/api/admin/verifications", None),
    ("put", f"/api/admin/verifications/{ZERO}?status=approved", None),
    ("get", "/api/admin/reports", None),
    ("put", "/api/admin/landing", {"style": "red"}),
]


@pytest.mark.parametrize("method,path,body", ADMIN_ROUTES)
def test_admin_routes_401_anonymous(anon, method, path, body):
    r = getattr(anon, method)(path, **({"json": body} if body else {}))
    assert r.status_code == 401


@pytest.mark.parametrize("method,path,body", ADMIN_ROUTES)
def test_admin_routes_403_for_normal_user(buyer1, method, path, body):
    r = getattr(buyer1, method)(path, **({"json": body} if body else {}))
    assert r.status_code == 403
    assert r.json()["detail"] == "Admin access required"


# ---------------- stats ----------------

def test_admin_stats(admin):
    r = admin.get("/api/admin/stats")
    assert r.status_code == 200
    d = r.json()
    int_keys = ["total_users", "total_listings", "active_auctions", "pending_listings", "pending_verifications",
                "total_bids", "total_transactions", "pending_reports"]
    assert set(d) == set(int_keys) | {"total_gmv", "platform_revenue"}
    for k in int_keys:
        assert isinstance(d[k], int) and d[k] >= 0, k
    assert isinstance(d["total_gmv"], (int, float)) and d["platform_revenue"] == 0
    assert d["total_users"] >= 4  # admin + session users


def test_admin_stats_counters_move(admin, seller, buyer1):
    before = admin.get("/api/admin/stats").json()
    lst = create_listing(seller)
    mid = admin.get("/api/admin/stats").json()
    assert mid["total_listings"] == before["total_listings"] + 1
    assert mid["pending_listings"] == before["pending_listings"] + 1
    admin.put(f"/api/admin/listings/{lst['_id']}", json={"status": "active"})
    after = admin.get("/api/admin/stats").json()
    assert after["pending_listings"] == before["pending_listings"]
    assert after["active_auctions"] == before["active_auctions"] + 1
    register_user("statsuser")
    assert admin.get("/api/admin/stats").json()["total_users"] == before["total_users"] + 1


# ---------------- admin listings ----------------

def test_admin_listings_list(admin, seller):
    lst = create_listing(seller)
    r = admin.get("/api/admin/listings", params={"status": "pending", "limit": 5})
    assert r.status_code == 200
    d = r.json()
    assert set(d) == {"listings", "total", "page"} and d["page"] == 1
    assert 1 <= len(d["listings"]) <= 5 and d["total"] >= 1
    assert all(l["status"] == "pending" and isinstance(l["seller_id"], str) for l in d["listings"])
    assert d["listings"][0]["_id"] == lst["_id"]  # newest first
    all_ = admin.get("/api/admin/listings").json()
    assert len(all_["listings"]) <= 20
    d2 = admin.get("/api/admin/listings", params={"page": 2, "limit": 1}).json()
    assert d2["page"] == 2 and len(d2["listings"]) <= 1


def test_admin_update_listing(admin, seller):
    lst = create_listing(seller)
    r = admin.put(f"/api/admin/listings/{lst['_id']}", json={"status": "active"})
    assert r.status_code == 200 and r.json() == {"message": "Listing updated"}
    assert get_listing(lst["_id"])["status"] == "active"
    note = [n for n in seller.get("/api/notifications").json()["notifications"]
            if n["type"] == "listing_status" and n["listing_id"] == lst["_id"]]
    assert len(note) == 1 and note[0]["message"] == f"Your listing '{lst['title']}' has been active"
    # setting the same status again is not a modification -> 404 (pinned quirk)
    r = admin.put(f"/api/admin/listings/{lst['_id']}", json={"status": "active"})
    assert r.status_code == 404 and r.json()["detail"] == "Listing not found"
    r = admin.put(f"/api/admin/listings/{lst['_id']}", json={"status": "rejected"})
    assert r.status_code == 200 and get_listing(lst["_id"])["status"] == "rejected"


def test_admin_update_listing_errors(admin, seller):
    lst = create_listing(seller)
    r = admin.put(f"/api/admin/listings/{lst['_id']}", json={})
    assert r.status_code == 400 and r.json()["detail"] == "No updates provided"
    assert admin.put(f"/api/admin/listings/{lst['_id']}", json={"status": "bogus"}).status_code == 422
    assert admin.put(f"/api/admin/listings/{ZERO}", json={"status": "active"}).status_code == 404


def test_admin_delete_listing(admin, seller, buyer1):
    lst = active_listing(seller, admin)
    buyer1.post(f"/api/listings/{lst['_id']}/bid", json={"max_bid": 20})
    r = admin.delete(f"/api/admin/listings/{lst['_id']}")
    assert r.status_code == 200 and r.json() == {"message": "Listing deleted"}
    assert new_client().get(f"/api/listings/{lst['_id']}").status_code == 404
    assert admin.delete(f"/api/admin/listings/{lst['_id']}").status_code == 404
    assert all(b["_id"] != lst["_id"] for b in buyer1.get("/api/users/me/bids").json()["bids"])


# ---------------- admin users ----------------

def test_admin_users_list_and_search(admin):
    u = register_user("adminsearch")
    r = admin.get("/api/admin/users", params={"search": u.email})
    assert r.status_code == 200
    d = r.json()
    assert set(d) == {"users", "total", "page"} and d["total"] == 1 and d["page"] == 1
    x = d["users"][0]
    assert x["_id"] == u.id and x["email"] == u.email and x["role"] == "user"
    assert "password_hash" not in x and x["positive_percentage"] == 100.0 and is_iso(x["created_at"])
    assert admin.get("/api/admin/users", params={"search": u.name.upper()}).json()["total"] == 1
    assert admin.get("/api/admin/users", params={"search": "zzz-" + uuid.uuid4().hex}).json()["users"] == []
    assert len(admin.get("/api/admin/users", params={"limit": 2}).json()["users"]) == 2
    everyone = admin.get("/api/admin/users").json()
    assert len(everyone["users"]) <= 20 and everyone["total"] >= 2


def test_admin_update_user_suspend_ban_flow(admin):
    u = register_user("modme")
    url = f"/api/admin/users/{u.id}"
    assert admin.put(url, json={"is_suspended": True}).json() == {"message": "User updated"}
    r = new_client().post("/api/auth/login", json={"email": u.email, "password": PASSWORD})
    assert r.status_code == 403 and r.json()["detail"] == "Account has been suspended"
    assert admin.put(url, json={"is_suspended": False}).status_code == 200
    assert new_client().post("/api/auth/login", json={"email": u.email, "password": PASSWORD}).status_code == 200
    assert admin.put(url, json={"is_banned": True}).status_code == 200
    r = new_client().post("/api/auth/login", json={"email": u.email, "password": PASSWORD})
    assert r.status_code == 403 and r.json()["detail"] == "Account has been banned"
    # no-op update (already False after unban) -> 404 pinned quirk
    assert admin.put(url, json={"is_banned": False}).status_code == 200
    r = admin.put(url, json={"is_banned": False})
    assert r.status_code == 404 and r.json()["detail"] == "User not found"
    r = admin.put(url, json={"verification_status": "verified"})
    assert r.status_code == 200
    assert admin.get("/api/admin/users", params={"search": u.email}).json()["users"][0]["verification_status"] == "verified"


def test_admin_update_user_errors(admin, buyer1):
    assert admin.put(f"/api/admin/users/{buyer1.id}", json={}).status_code == 400
    assert admin.put(f"/api/admin/users/{buyer1.id}", json={"verification_status": "gold"}).status_code == 422
    assert admin.put(f"/api/admin/users/{ZERO}", json={"is_banned": True}).status_code == 404


def test_admin_malformed_ids_not_500(admin):
    codes = [admin.put("/api/admin/listings/notanid", json={"status": "active"}).status_code,
             admin.delete("/api/admin/listings/notanid").status_code,
             admin.put("/api/admin/users/notanid", json={"is_banned": True}).status_code]
    assert all(c < 500 for c in codes)


# ---------------- verification ----------------

def test_verification_status_unverified(fresh_user):
    r = fresh_user.get("/api/verification/status")
    assert r.status_code == 200
    assert r.json() == {"verification_status": "unverified", "verification_badge": False, "submission": None}


def test_verification_submit_and_admin_approve(admin):
    u = register_user("verify")
    r = u.post("/api/verification/submit", json={"government_id_url": "/api/uploads/private/a.png",
                                                 "selfie_url": "/api/uploads/private/b.png"})
    assert r.status_code == 200 and r.json() == {"message": "Verification submitted"}
    assert u.get("/api/auth/me").json()["verification_status"] == "pending"
    v = paged(admin, "/api/admin/verifications", lambda x: x["user_id"] == u.id)
    assert v is not None
    assert set(v) >= {"_id", "user_id", "user_email", "user_name", "government_id_url", "selfie_url",
                      "status", "created_at"}
    assert isinstance(v["_id"], str) and v["status"] == "pending" and v["user_email"] == u.email
    assert v["user_name"] == u.name and v["government_id_url"] == "/api/uploads/private/a.png"
    ls = admin.get("/api/admin/verifications").json()
    assert set(ls) == {"verifications", "total", "page"}
    # invalid status
    assert admin.put(f"/api/admin/verifications/{v['_id']}", params={"status": "maybe"}).status_code == 422
    r = admin.put(f"/api/admin/verifications/{v['_id']}", params={"status": "approved"})
    assert r.status_code == 200 and r.json() == {"message": "Verification approved"}
    me = u.get("/api/auth/me").json()
    assert me["verification_status"] == "verified" and me["verification_badge"] is True
    assert any(n["type"] == "verification" and n["message"] == "Your verification has been approved"
               for n in u.get("/api/notifications").json()["notifications"])
    # approved list now contains it, pending doesn't
    assert paged(admin, "/api/admin/verifications", lambda x: x["user_id"] == u.id, status="approved")
    assert paged(admin, "/api/admin/verifications", lambda x: x["user_id"] == u.id) is None
    # a verified user can't resubmit
    r = u.post("/api/verification/submit", json={"government_id_url": "a", "selfie_url": "b"})
    assert r.status_code == 400 and r.json()["detail"] == "Already verified"
    # the ID check is shown separately ("ID checked"); "Verified" on listings is earned from 2 completed
    # transactions (see test_spec_trust.py), so an ID check alone leaves it off
    lst = create_listing(u)
    assert lst["seller_verified"] is False


def test_verification_reject(admin):
    u = register_user("verifyrej")
    u.post("/api/verification/submit", json={"government_id_url": "a", "selfie_url": "b"})
    v = paged(admin, "/api/admin/verifications", lambda x: x["user_id"] == u.id)
    r = admin.put(f"/api/admin/verifications/{v['_id']}", params={"status": "rejected"})
    assert r.status_code == 200 and r.json() == {"message": "Verification rejected"}
    me = u.get("/api/auth/me").json()
    assert me["verification_status"] == "unverified" and me["verification_badge"] is False
    assert paged(admin, "/api/admin/verifications", lambda x: x["user_id"] == u.id, status="rejected")


def test_verification_validation_and_auth(anon, buyer1, admin):
    assert anon.post("/api/verification/submit", json={"government_id_url": "a", "selfie_url": "b"}).status_code == 401
    assert buyer1.post("/api/verification/submit", json={"government_id_url": "a"}).status_code == 422
    assert admin.put(f"/api/admin/verifications/{ZERO}", params={"status": "approved"}).status_code == 404


def test_verification_status_with_submission():
    u = register_user("vstatus")
    u.post("/api/verification/submit", json={"government_id_url": "a", "selfie_url": "b"})
    r = u.get("/api/verification/status")
    assert r.status_code == 200
    d = r.json()
    assert d["verification_status"] == "pending" and d["submission"]["status"] == "pending"
    assert isinstance(d["submission"]["_id"], str)


# ---------------- uploads ----------------

def test_upload_listing_image(buyer1):
    r = buyer1.post("/api/uploads", files={"file": ("p.png", PNG_BYTES, "image/png")})
    assert r.status_code == 200
    url = r.json()["url"]
    assert set(r.json()) == {"url"}
    assert url.startswith("/uploads/listings/") and url.endswith(".png")


def test_upload_detects_type_by_content_not_name(buyer1):
    r = buyer1.post("/api/uploads", files={"file": ("whatever.txt", b"\xff\xd8\xff\xe0" + b"0" * 20, "text/plain")})
    assert r.status_code == 200 and r.json()["url"].endswith(".jpg")
    r = buyer1.post("/api/uploads", files={"file": ("a.gif", b"GIF89a" + b"0" * 20, "image/gif")})
    assert r.json()["url"].endswith(".gif")
    r = buyer1.post("/api/uploads", files={"file": ("a.webp", b"RIFF\x00\x00\x00\x00WEBP" + b"0" * 20, "image/webp")})
    assert r.json()["url"].endswith(".webp")


def test_upload_rejects_non_image_and_bad_input(buyer1, anon):
    r = buyer1.post("/api/uploads", files={"file": ("a.png", b"not an image at all", "image/png")})
    assert r.status_code == 400 and r.json()["detail"] == "Only JPG, PNG, WEBP or GIF images are allowed"
    assert buyer1.post("/api/uploads").status_code == 422
    assert buyer1.post("/api/uploads", params={"kind": "other"},
                       files={"file": ("p.png", PNG_BYTES, "image/png")}).status_code == 422
    assert anon.post("/api/uploads", files={"file": ("p.png", PNG_BYTES, "image/png")}).status_code == 401


def test_upload_too_large_413(buyer1):
    big = PNG_BYTES + b"0" * (10 * 1024 * 1024)
    r = buyer1.post("/api/uploads", files={"file": ("big.png", big, "image/png")})
    assert r.status_code == 413 and r.json()["detail"] == "Image is too large (max 10 MB)"


def test_private_upload_access_control(admin, buyer2):
    owner = register_user("privowner")
    other = register_user("privother")
    r = owner.post("/api/uploads", params={"kind": "verification"}, files={"file": ("id.png", PNG_BYTES, "image/png")})
    assert r.status_code == 200
    url = r.json()["url"]
    assert url.startswith("/api/uploads/private/") and url.endswith(".png")
    # anonymous
    assert new_client().get(url).status_code == 401
    # owner before any verification is submitted: not allowed
    assert owner.get(url).status_code == 403
    # admin can always read it
    r = admin.get(url)
    assert r.status_code == 200 and r.content == PNG_BYTES
    assert r.headers["cache-control"] == "private, max-age=3600"
    # after submitting verification, the owner may read it, others still may not
    owner.post("/api/verification/submit", json={"government_id_url": url, "selfie_url": url})
    r = owner.get(url)
    assert r.status_code == 200 and r.content == PNG_BYTES
    assert other.get(url).status_code == 403


def test_private_upload_not_found_and_bad_name(admin):
    assert admin.get("/api/uploads/private/" + "a" * 32 + ".png").status_code == 404
    assert admin.get("/api/uploads/private/" + "a" * 50 + ".png").status_code == 404
    assert admin.get("/api/uploads/private/bad-name.png").status_code == 404


# ---------------- landing page style ----------------

def test_landing_style_is_public_and_set_by_admin(admin, anon):
    before = anon.get("/api/site/landing").json()["style"]
    try:
        for style in ("stage", "coast", "red"):
            r = admin.put("/api/admin/landing", json={"style": style})
            assert r.status_code == 200 and r.json() == {"style": style}
            assert anon.get("/api/site/landing").json() == {"style": style}
        assert admin.put("/api/admin/landing", json={"style": "neon"}).status_code == 422
        assert anon.get("/api/site/landing").json() == {"style": "red"}
    finally:
        admin.put("/api/admin/landing", json={"style": before})
