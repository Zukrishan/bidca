import uuid

import httpx
import pytest

from conftest import (BASE_URL, PASSWORD, Actor, is_iso, new_client, register_user)


# ---------------- meta ----------------

def test_root(anon):
    r = anon.get("/api/")
    assert r.status_code == 200
    assert r.json() == {"message": "BidCa.ca API - Full Auction Platform", "status": "running"}


def test_health(anon):
    r = anon.get("/api/health")
    assert r.status_code == 200
    assert r.json() == {"status": "healthy"}


def test_categories(anon):
    r = anon.get("/api/categories")
    assert r.status_code == 200
    cats = r.json()["categories"]
    assert isinstance(cats, dict) and len(cats) == 12
    assert cats["Electronics"][0] == "Computers"
    assert "Other" in cats and cats["Other"] == ["Miscellaneous"]
    assert all(isinstance(v, list) and v for v in cats.values())


def test_cities(anon):
    r = anon.get("/api/cities")
    assert r.status_code == 200
    cities = r.json()["cities"]
    assert len(cities) == 27
    assert "Vancouver" in cities and "Victoria" in cities


def test_provinces(anon):
    r = anon.get("/api/provinces")
    assert r.status_code == 200
    p = r.json()["provinces"]
    assert len(p) == 13
    assert p[0] == "British Columbia"


def test_popular_keywords(anon):
    r = anon.get("/api/popular-keywords")
    assert r.status_code == 200
    k = r.json()["keywords"]
    assert len(k) == 12 and "iPhone" in k and all(isinstance(x, str) for x in k)


def test_unknown_route_404(anon):
    assert anon.get("/api/does-not-exist").status_code == 404


# ---------------- register ----------------

def test_register_success_shape_and_cookies():
    uid = uuid.uuid4().hex[:10]
    c = new_client()
    r = c.post("/api/auth/register", json={
        "email": f"Contract_Reg_{uid}@Example.com", "password": PASSWORD,
        "full_name": "Reg User", "city": "Victoria", "postal_code": "v8w 1a1"})
    assert r.status_code == 200
    d = r.json()
    assert set(d) == {"id", "email", "full_name", "city", "role", "verification_status"}
    assert d["email"] == f"contract_reg_{uid}@example.com"  # lower-cased
    assert d["role"] == "user" and d["verification_status"] == "unverified"
    assert d["city"] == "Victoria" and d["full_name"] == "Reg User"
    assert isinstance(d["id"], str) and len(d["id"]) >= 12
    assert c.cookies.get("access_token") and c.cookies.get("refresh_token")
    set_cookie = r.headers.get_list("set-cookie")
    assert any("access_token" in s and "HttpOnly" in s for s in set_cookie)
    # postal code stored upper-cased without spaces
    me = c.get("/api/auth/me").json()
    assert me["postal_code"] == "V8W1A1"
    assert me["province"] == "British Columbia"  # default


def test_register_duplicate_email_400(fresh_user):
    r = new_client().post("/api/auth/register", json={
        "email": fresh_user.email.upper(), "password": PASSWORD, "full_name": "Dup",
        "city": "Vancouver", "postal_code": "V6B1A1"})
    assert r.status_code == 400
    assert r.json()["detail"] == "Email already registered"


@pytest.mark.parametrize("postal", ["M5V2T6", "T2P1J9", "", "V6B", "V6B1A1X"])
def test_register_non_bc_postal_400(postal):
    r = new_client().post("/api/auth/register", json={
        "email": f"contract_pc_{uuid.uuid4().hex[:8]}@example.com", "password": PASSWORD,
        "full_name": "PC", "city": "Vancouver", "postal_code": postal})
    assert r.status_code == 400
    assert "British Columbia postal codes" in r.json()["detail"]


def test_register_validation_422():
    c = new_client()
    base = {"email": f"contract_v_{uuid.uuid4().hex[:8]}@example.com", "password": PASSWORD,
            "full_name": "V", "city": "Vancouver", "postal_code": "V6B1A1"}
    assert c.post("/api/auth/register", json={**base, "email": "not-an-email"}).status_code == 422
    for missing in ["email", "password", "full_name", "city", "postal_code"]:
        b = {k: v for k, v in base.items() if k != missing}
        r = c.post("/api/auth/register", json=b)
        assert r.status_code == 422, missing
        assert isinstance(r.json()["detail"], list)


# ---------------- login / logout / me / refresh ----------------

def test_login_success_shape(fresh_user):
    c = new_client()
    r = c.post("/api/auth/login", json={"email": fresh_user.email, "password": PASSWORD})
    assert r.status_code == 200
    d = r.json()
    assert set(d) == {"id", "email", "full_name", "city", "role", "verification_status",
                      "verification_badge", "seller_rating", "total_ratings", "positive_percentage"}
    assert d["id"] == fresh_user.id and d["role"] == "user"
    assert d["verification_badge"] is False
    assert d["positive_percentage"] == 100.0
    assert c.cookies.get("access_token")


def test_login_email_case_insensitive(fresh_user):
    r = new_client().post("/api/auth/login", json={"email": fresh_user.email.upper(), "password": PASSWORD})
    assert r.status_code == 200


def test_login_wrong_password_401_then_success_resets(fresh_user):
    c = new_client()
    r = c.post("/api/auth/login", json={"email": fresh_user.email, "password": "wrong-password"})
    assert r.status_code == 401 and r.json()["detail"] == "Invalid credentials"
    assert c.post("/api/auth/login", json={"email": fresh_user.email, "password": PASSWORD}).status_code == 200


def test_login_unknown_email_401():
    r = new_client().post("/api/auth/login", json={
        "email": f"nobody_{uuid.uuid4().hex}@example.com", "password": "x"})
    assert r.status_code == 401


def test_login_validation_422():
    c = new_client()
    assert c.post("/api/auth/login", json={"email": "bad", "password": "x"}).status_code == 422
    assert c.post("/api/auth/login", json={"email": "a@example.com"}).status_code == 422


def test_brute_force_unknown_email_429_on_5th():
    email = f"contract_bf_{uuid.uuid4().hex}@example.com"
    c = new_client()
    codes = [c.post("/api/auth/login", json={"email": email, "password": "x"}).status_code for _ in range(6)]
    assert codes == [401, 401, 401, 401, 429, 429]


def test_brute_force_existing_user_locked_even_with_correct_password():
    u = register_user("brute")
    c = new_client()
    codes = [c.post("/api/auth/login", json={"email": u.email, "password": "bad"}).status_code for _ in range(5)]
    assert codes == [401, 401, 401, 401, 429]
    r = c.post("/api/auth/login", json={"email": u.email, "password": PASSWORD})
    assert r.status_code == 429
    assert r.json()["detail"] == "Too many login attempts. Try again later."


def test_me_requires_auth(anon):
    r = anon.get("/api/auth/me")
    assert r.status_code == 401
    assert r.json()["detail"] == "Not authenticated"


def test_me_shape(buyer1):
    r = buyer1.get("/api/auth/me")
    assert r.status_code == 200
    d = r.json()
    assert d["_id"] == buyer1.id and isinstance(d["_id"], str)
    assert "password_hash" not in d
    for k in ["email", "full_name", "city", "postal_code", "province", "role", "verification_status",
              "verification_badge", "is_suspended", "is_banned", "seller_rating", "total_ratings",
              "positive_ratings", "neutral_ratings", "negative_ratings", "total_sales",
              "total_sales_amount", "total_purchases", "total_bids_placed", "auctions_won", "created_at"]:
        assert k in d, k
    assert is_iso(d["created_at"])
    assert d["role"] == "user" and d["is_banned"] is False and d["is_suspended"] is False


def test_bearer_header_accepted(buyer1):
    token = buyer1.access_token
    r = new_client().get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 200 and r.json()["_id"] == buyer1.id


def test_invalid_token_401(anon):
    r = anon.get("/api/auth/me", headers={"Authorization": "Bearer garbage"})
    assert r.status_code == 401 and r.json()["detail"] == "Invalid token"


def test_non_bearer_scheme_401(anon, buyer1):
    r = anon.get("/api/auth/me", headers={"Authorization": f"Token {buyer1.access_token}"})
    assert r.status_code == 401


def test_refresh_token_not_usable_as_access(buyer1):
    rt = buyer1.c.cookies.get("refresh_token")
    r = new_client().get("/api/auth/me", headers={"Authorization": f"Bearer {rt}"})
    assert r.status_code == 401 and r.json()["detail"] == "Invalid token type"


def test_logout_clears_cookies():
    u = register_user("logout")
    assert u.get("/api/auth/me").status_code == 200
    r = u.post("/api/auth/logout")
    assert r.status_code == 200 and r.json() == {"message": "Logged out successfully"}
    assert u.get("/api/auth/me").status_code == 401


def test_logout_without_session_ok(anon):
    assert anon.post("/api/auth/logout").status_code == 200


def test_refresh_success():
    u = register_user("refresh")
    r = u.post("/api/auth/refresh")
    assert r.status_code == 200 and r.json() == {"message": "Token refreshed"}
    assert u.get("/api/auth/me").status_code == 200


def test_refresh_without_cookie_401(anon):
    r = anon.post("/api/auth/refresh")
    assert r.status_code == 401 and r.json()["detail"] == "No refresh token"


def test_refresh_with_access_token_as_refresh_401(buyer1):
    c = new_client()
    c.cookies.set("refresh_token", buyer1.access_token)
    r = c.post("/api/auth/refresh")
    assert r.status_code == 401 and r.json()["detail"] == "Invalid token type"


def test_refresh_garbage_401(anon):
    anon.cookies.set("refresh_token", "garbage")
    r = anon.post("/api/auth/refresh")
    assert r.status_code == 401 and r.json()["detail"] == "Invalid refresh token"


# ---------------- public profile ----------------

def test_user_profile_shape(seller):
    r = new_client().get(f"/api/users/{seller.id}/profile")
    assert r.status_code == 200
    d = r.json()
    assert set(d) == {"id", "full_name", "city", "province", "verification_badge", "seller_rating",
                      "total_ratings", "positive_percentage", "total_sales", "active_listings", "member_since"}
    assert d["id"] == seller.id and d["full_name"] == seller.name
    assert isinstance(d["active_listings"], int) and is_iso(d["member_since"])
    assert "email" not in d


def test_user_profile_404(anon):
    assert anon.get("/api/users/notanid/profile").status_code == 404
    assert anon.get("/api/users/" + "0" * 24 + "/profile").status_code == 404


# ---------------- cloudinary signature ----------------

def test_cloudinary_signature_requires_auth(anon):
    assert anon.get("/api/cloudinary/signature").status_code == 401


def test_cloudinary_signature_shape(buyer1):
    r = buyer1.get("/api/cloudinary/signature")
    if r.status_code == 500:
        # Environment-dependent: CLOUDINARY_API_SECRET unset makes api_sign_request raise.
        pytest.xfail("BUG(env): /cloudinary/signature returns 500 when CLOUDINARY_* env vars are unset")
    assert r.status_code == 200
    d = r.json()
    assert set(d) == {"signature", "timestamp", "cloud_name", "api_key", "folder", "resource_type"}
    assert d["folder"] == "bidca_uploads" and d["resource_type"] == "image"
    r = buyer1.get("/api/cloudinary/signature", params={"resource_type": "video", "folder": "x"})
    assert r.json()["resource_type"] == "video" and r.json()["folder"] == "x"
