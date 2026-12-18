"""Client spec v1.0: exchange methods, category fields, drafts, monthly limit, duplicates, fixed price."""
import uuid
from datetime import date

import pytest

from conftest import (active_listing, approve, create_listing, db_exec, listing_body, new_client,
                      register_user)


def uniq(prefix="Item"):
    return f"{prefix} {uuid.uuid4().hex[:10]}"


def seller_user(tag="spls"):
    return register_user(tag)


def buy_now(seller, buyer, admin, **kw):
    lst = active_listing(seller, admin, buy_it_now_price=25, listing_type="auction_bin", **kw)
    r = buyer.post(f"/api/listings/{lst['_id']}/buy-now")
    assert r.status_code == 200, r.text
    purchases = buyer.get("/api/users/me/purchases").json()["purchases"]
    t = next(p for p in purchases if p["listing"]["_id"] == lst["_id"])
    return lst, t


def browse_ids(client, **params):
    r = client.get("/api/listings", params=params)
    assert r.status_code == 200, r.text
    return [x["_id"] for x in r.json()["listings"]]


# ---------------- shipping removed, exchange methods ----------------

def test_shipping_is_gone_from_listings():
    s = seller_user()
    lst = create_listing(s, shipping_cost=12, shipping_from="Mars")
    assert lst["shipping_cost"] is None and lst["shipping_from"] is None
    assert new_client().get("/api/listings", params={"free_shipping": "true"}).status_code == 200


def test_exchange_methods_required_and_validated():
    s = seller_user()
    body = listing_body()
    del body["exchange_methods"]
    assert s.post("/api/listings", json=body).status_code == 400
    for bad in ([], ["bitcoin"], ["cash_pickup", "wire"], "cash_pickup"):
        r = s.post("/api/listings", json=listing_body(exchange_methods=bad))
        assert r.status_code in (400, 422), (bad, r.text)
    assert "at least one" in s.post("/api/listings", json=listing_body(exchange_methods=[])).json()["detail"]
    ok = create_listing(s, exchange_methods=["etransfer", "cash_pickup", "etransfer"])
    assert ok["exchange_methods"] == ["etransfer", "cash_pickup"]  # de-duplicated, order kept


def test_exchange_methods_on_edit():
    s = seller_user()
    lst = create_listing(s)
    assert s.put(f"/api/listings/{lst['_id']}", json={"exchange_methods": []}).status_code == 400
    assert s.put(f"/api/listings/{lst['_id']}", json={"exchange_methods": ["nope"]}).status_code == 400
    r = s.put(f"/api/listings/{lst['_id']}", json={"exchange_methods": ["meet_public"]})
    assert r.status_code == 200 and r.json()["exchange_methods"] == ["meet_public"]


def test_exchange_methods_public_and_reference_data(anon):
    s = seller_user()
    lst = create_listing(s, exchange_methods=["meet_public"])
    got = anon.get(f"/api/listings/{lst['_id']}").json()
    assert got["exchange_methods"] == ["meet_public"]
    ref = anon.get("/api/categories/fields").json()
    assert {m["value"] for m in ref["exchange_methods"]} == {"cash_pickup", "etransfer", "meet_public"}
    assert "Vehicles" in ref["fields"] and "Electronics" in ref["fields"]


def test_prefill_source_is_users_preferred_exchange():
    """The sell form prefills from the signed-in user's `preferred_exchange` (returned by /auth/me)."""
    s = seller_user()
    assert s.get("/api/auth/me").json()["preferred_exchange"] == []
    db_exec("UPDATE users SET preferred_exchange = CAST(:v AS jsonb) WHERE id = :id",
            v='["etransfer", "meet_public"]', id=s.id)
    assert s.get("/api/auth/me").json()["preferred_exchange"] == ["etransfer", "meet_public"]


# ---------------- purchase page: delivery choice ----------------

def test_delivery_must_be_one_of_listing_methods(admin):
    s, b = seller_user("dels"), register_user("delb")
    lst, t = buy_now(s, b, admin, exchange_methods=["etransfer", "meet_public"])
    url = f"/api/transactions/{t['_id']}/delivery"
    r = b.put(url, json={"delivery_method": "cash_pickup"})
    assert r.status_code == 400 and "doesn't offer" in r.json()["detail"]
    for legacy in ("pickup", "ship"):
        assert b.put(url, json={"delivery_method": legacy}).status_code == 422
    r = b.put(url, json={"delivery_method": "etransfer", "buyer_note": "After 5pm"})
    assert r.status_code == 200 and r.json()["delivery_method"] == "etransfer"
    assert any("Interac e-Transfer" in n["message"] for n in s.get("/api/notifications").json()["notifications"])
    assert b.get(f"/api/transactions/{t['_id']}").json()["listing"]["exchange_methods"] == ["etransfer", "meet_public"]


def test_delivery_on_legacy_listing_without_methods(admin):
    s, b = seller_user("legs"), register_user("legb")
    lst, t = buy_now(s, b, admin)
    db_exec("UPDATE listings SET exchange_methods = '[]'::jsonb WHERE id = :id", id=lst["_id"])
    assert b.put(f"/api/transactions/{t['_id']}/delivery", json={"delivery_method": "meet_public"}).status_code == 200


# ---------------- category-specific fields ----------------

def vehicle(**attrs):
    base = {"year": 2015, "make": "Honda", "model": "Civic", "mileage": 120000}
    base.update(attrs)
    return listing_body(category="Vehicles", subcategory="Cars", attributes=base)


def test_attributes_stored_and_returned():
    s = seller_user()
    r = s.post("/api/listings", json=vehicle(year="2015"))  # numeric strings are accepted
    assert r.status_code == 201, r.text
    assert r.json()["attributes"] == {"year": 2015, "make": "Honda", "model": "Civic", "mileage": 120000}
    e = create_listing(s, attributes={"brand": "Sony", "model": "  A7   IV "})
    assert e["attributes"] == {"brand": "Sony", "model": "A7 IV"}
    assert create_listing(s)["attributes"] == {}  # Electronics fields are optional


def test_attributes_required_type_range_unknown():
    s = seller_user()
    nxt = date.today().year + 1
    assert s.post("/api/listings", json=vehicle(year=nxt)).status_code == 201  # next year is allowed
    for bad in ({"year": nxt + 1}, {"year": 1899}, {"year": "abc"}, {"year": 2015.5}, {"year": True},
                {"mileage": -1}, {"mileage": "lots"}, {"make": ""}, {"make": "x" * 61}, {"colour": "red"}):
        r = s.post("/api/listings", json=vehicle(**bad))
        assert r.status_code == 400, (bad, r.text)
    no_year = vehicle()
    del no_year["attributes"]["year"]
    r = s.post("/api/listings", json=no_year)
    assert r.status_code == 400 and "Year" in r.json()["detail"]
    assert s.post("/api/listings", json=listing_body(category="Vehicles", subcategory="Cars")).status_code == 400
    # a field from another category is unknown here
    assert s.post("/api/listings", json=listing_body(attributes={"year": 2015})).status_code == 400
    assert s.post("/api/listings", json=listing_body(category="Jewelry & Watches", subcategory="Vintage",
                                                     attributes={"material": "Plastic"})).status_code == 400
    assert s.post("/api/listings", json=listing_body(attributes="nope")).status_code in (400, 422)


def test_category_fields_endpoint_shape(anon):
    f = anon.get("/api/categories/fields").json()["fields"]
    year = next(x for x in f["Vehicles"] if x["key"] == "year")
    assert year["required"] and year["type"] == "number" and year["min"] == 1900 and year["max"] == date.today().year + 1
    assert {x["key"] for x in f["Electronics"]} == {"brand", "model"}
    cats = anon.get("/api/categories").json()["categories"]
    assert set(f) <= set(cats)


def test_edit_attributes_validation():
    s = seller_user()
    lst = create_listing(s)
    r = s.put(f"/api/listings/{lst['_id']}", json={"attributes": {"brand": "Dell"}})
    assert r.status_code == 200 and r.json()["attributes"] == {"brand": "Dell"}
    assert s.put(f"/api/listings/{lst['_id']}", json={"attributes": {"year": 2000}}).status_code == 400
    # changing category without sending its required details is refused, with them it works
    assert s.put(f"/api/listings/{lst['_id']}", json={"category": "Vehicles", "subcategory": "Cars"}).status_code == 400
    r = s.put(f"/api/listings/{lst['_id']}", json={"category": "Vehicles", "subcategory": "Cars",
                                                   "attributes": {"year": 2001, "make": "Ford", "model": "Focus"}})
    assert r.status_code == 200 and r.json()["attributes"]["year"] == 2001
    r = s.put(f"/api/listings/{lst['_id']}", json={"category": "Books & Media", "subcategory": "Books"})
    assert r.status_code == 200 and r.json()["attributes"] == {}


# ---------------- drafts ----------------

def test_draft_with_only_a_title_is_private(admin, anon):
    s = seller_user()
    title = uniq("Draft only")
    r = s.post("/api/listings/draft", json={"title": title})
    assert r.status_code == 201, r.text
    d = r.json()
    assert d["status"] == "draft" and d["submitted_at"] is None and d["title"] == title
    did = d["_id"]
    # never public
    assert browse_ids(anon, q=title) == []
    assert browse_ids(anon, q=title, status="draft") == []
    assert browse_ids(anon, q=title, status="pending") == []
    assert did not in [x["_id"] for x in anon.get("/api/listings/featured").json()["listings"]]
    assert anon.get(f"/api/listings/{did}").status_code == 404
    assert register_user("other").get(f"/api/listings/{did}").status_code == 404
    # visible to the seller and to admins
    assert s.get(f"/api/listings/{did}").status_code == 200
    assert admin.get(f"/api/listings/{did}").status_code == 200
    mine = s.get("/api/users/me/listings", params={"status": "draft"}).json()["listings"]
    assert [x["_id"] for x in mine] == [did]
    # not in the admin review queue
    queue = admin.get("/api/admin/listings", params={"status": "pending", "limit": 100}).json()
    assert did not in [x["_id"] for x in (queue.get("listings") or [])]
    # not in the seller's stats or monthly count
    stats = s.get("/api/users/me/seller-stats").json()
    assert stats["pending_listings"] == 0 and stats["active_listings"] == 0
    assert s.get("/api/listings/me/quota").json()["used"] == 0
    # drafts can't be bid on or bought
    b = register_user("dbuyer")
    assert b.post(f"/api/listings/{did}/bid", json={"max_bid": 50}).status_code in (400, 404)


def test_draft_requires_a_title_and_validates_what_is_given():
    s = seller_user()
    assert s.post("/api/listings/draft", json={}).status_code == 422
    assert s.post("/api/listings/draft", json={"title": ""}).status_code == 422
    assert s.post("/api/listings/draft", json={"title": "x", "category": "Nope"}).status_code == 400
    assert s.post("/api/listings/draft", json={"title": "x", "exchange_methods": ["bad"]}).status_code == 400
    assert s.post("/api/listings/draft", json={"title": "x", "attributes": {"year": 1}}).status_code == 400
    assert new_client().post("/api/listings/draft", json={"title": "x"}).status_code == 401


def test_draft_edit_submit_lifecycle(admin, anon):
    s = seller_user()
    title = uniq("Lifecycle")
    did = s.post("/api/listings/draft", json={"title": title}).json()["_id"]

    # incomplete: refused, stays a draft
    r = s.post(f"/api/listings/{did}/submit")
    assert r.status_code == 400
    assert s.get(f"/api/listings/{did}").json()["status"] == "draft"

    # edits keep it a draft and accept incomplete data
    r = s.put(f"/api/listings/{did}", json={"category": "Vehicles", "subcategory": "Cars",
                                            "description": "Runs well", "city": "Surrey"})
    assert r.status_code == 200 and r.json()["status"] == "draft"
    r = s.post(f"/api/listings/{did}/submit")
    assert r.status_code == 400 and "exchange" in r.json()["detail"]
    s.put(f"/api/listings/{did}", json={"exchange_methods": ["cash_pickup"], "starting_bid": 500})
    r = s.post(f"/api/listings/{did}/submit")
    assert r.status_code == 400 and "Year" in r.json()["detail"]
    s.put(f"/api/listings/{did}", json={"attributes": {"year": 2012, "make": "Mazda", "model": "3"}})
    r = s.post(f"/api/listings/{did}/submit")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["status"] == "pending" and d["submitted_at"] and d["start_time"] and d["end_time"]
    assert d["current_bid"] == 500 and d["exchange_methods"] == ["cash_pickup"]
    assert s.get("/api/listings/me/quota").json()["used"] == 1

    # now an ordinary pending listing: in the admin queue, public once approved
    approve(admin, did)
    assert did in browse_ids(anon, q=title)

    # only drafts can be submitted again or deleted
    assert s.post(f"/api/listings/{did}/submit").status_code == 400
    assert s.delete(f"/api/listings/{did}").status_code == 400


def test_draft_submit_validates_pricing_and_owner():
    s = seller_user()
    did = s.post("/api/listings/draft", json={
        "title": uniq("Pricing"), "category": "Fashion", "description": "Nice", "city": "Delta",
        "exchange_methods": ["meet_public"], "starting_bid": 50, "reserve_price": 10}).json()["_id"]
    assert s.post(f"/api/listings/{did}/submit").status_code == 400  # reserve below start
    other = register_user("notmine")
    assert other.post(f"/api/listings/{did}/submit").status_code == 403
    assert other.put(f"/api/listings/{did}", json={"title": "hijack"}).status_code == 403
    assert other.delete(f"/api/listings/{did}").status_code == 403
    s.put(f"/api/listings/{did}", json={"reserve_price": None})
    assert s.post(f"/api/listings/{did}/submit").status_code == 200


def test_draft_delete():
    s = seller_user()
    did = s.post("/api/listings/draft", json={"title": "Bin me"}).json()["_id"]
    assert s.delete(f"/api/listings/{did}").status_code == 200
    assert s.get(f"/api/listings/{did}").status_code == 404
    assert s.delete(f"/api/listings/{did}").status_code == 404
    live = create_listing(s)
    assert s.delete(f"/api/listings/{live['_id']}").status_code == 400


def test_normal_submit_sets_submitted_at():
    s = seller_user()
    lst = create_listing(s)
    assert lst["status"] == "pending" and lst["submitted_at"]


# ---------------- monthly limit ----------------

def test_monthly_limit_and_quota(admin):
    s = seller_user("quota")
    s.strict_quota = True
    q = s.get("/api/listings/me/quota").json()
    limit = q["limit"]
    assert q["used"] == 0 and q["remaining"] == limit and not q["exempt"] and q["resets_on"]
    if limit > 60:
        pytest.skip("server limit too high for this test")
    draft = s.post("/api/listings/draft", json=listing_body(title=uniq("Quota draft"))).json()["_id"]
    for i in range(limit):
        r = s.post("/api/listings", json=listing_body(title=f"Quota {uuid.uuid4().hex} {i}", images=[f"/u/{uuid.uuid4().hex}.png"]))
        assert r.status_code == 201, (i, r.text)
    q = s.get("/api/listings/me/quota").json()
    assert q["used"] == limit and q["remaining"] == 0

    r = s.post("/api/listings", json=listing_body(title=uniq("One too many")))
    assert r.status_code == 429
    assert r.json()["detail"].startswith(f"You've reached your limit of {limit} listings this month. You can list again on ")
    assert r.json()["detail"].endswith(f"{q['resets_on']}.")

    # a draft doesn't count, but submitting it does
    s.put(f"/api/listings/{draft}", json={"category": "Fashion", "description": "d", "city": "Delta",
                                          "exchange_methods": ["cash_pickup"], "starting_bid": 5})
    assert s.post(f"/api/listings/{draft}/submit").status_code == 429
    assert s.get(f"/api/listings/{draft}").json()["status"] == "draft"

    # relists count: blocked at the limit
    unsold = db_exec("SELECT id FROM listings WHERE seller_id = :id AND status = 'pending' LIMIT 1", id=s.id)[0][0]
    db_exec("UPDATE listings SET status = 'unsold' WHERE id = :id", id=unsold)
    assert s.post(f"/api/listings/{unsold}/relist").status_code == 429
    # last month's submissions don't count: relisting one from last month uses one of this month's
    db_exec("UPDATE listings SET submitted_at = submitted_at - interval '40 days' WHERE id = :id", id=unsold)
    assert s.get("/api/listings/me/quota").json()["used"] == limit - 1
    assert s.post(f"/api/listings/{unsold}/relist").status_code == 200
    assert s.get("/api/listings/me/quota").json()["used"] == limit
    assert s.post(f"/api/listings/{draft}/submit").status_code == 429

    # admins are exempt
    aq = admin.get("/api/listings/me/quota").json()
    assert aq["exempt"] is True and aq["limit"] is None


def test_quota_requires_login(anon):
    assert anon.get("/api/listings/me/quota").status_code == 401


# ---------------- duplicate detection ----------------

def test_duplicate_by_title_variants(admin):
    s = seller_user("dup")
    base = uniq("Vintage Canon AE-1 Camera")
    a = create_listing(s, title=base)
    assert a["duplicate_of"] is None
    variant = create_listing(s, title=base.upper().replace("-", " ") + "!!")  # case, spacing, punctuation
    assert variant["duplicate_of"] == a["_id"]
    near = create_listing(s, title=base + " body")  # similarity >= 0.9
    assert near["duplicate_of"] in (a["_id"], variant["_id"])
    other = create_listing(s, title=uniq("Completely different kayak"))
    assert other["duplicate_of"] is None
    # another seller's identical title is fine
    assert create_listing(seller_user("dup2"), title=base)["duplicate_of"] is None


def test_duplicate_by_shared_image():
    s = seller_user("dupi")
    img = f"/uploads/listings/{uuid.uuid4().hex}.png"
    a = create_listing(s, title=uniq("Alpha thing"), images=[img, "/uploads/listings/other1.png"])
    b = create_listing(s, title=uniq("Zulu widget"), images=["/uploads/listings/other2.png", img])
    assert b["duplicate_of"] == a["_id"]
    assert create_listing(s, title=uniq("Quebec gadget"), images=["/uploads/listings/fresh.png"])["duplicate_of"] is None


def test_duplicates_only_compare_pending_and_active(admin):
    s = seller_user("dups")
    title = uniq("Rejected twin")
    a = create_listing(s, title=title)
    approve(admin, a["_id"], "rejected")
    assert create_listing(s, title=title)["duplicate_of"] is None
    # drafts are not compared either
    t2 = uniq("Draft twin")
    s.post("/api/listings/draft", json={"title": t2})
    assert create_listing(s, title=t2)["duplicate_of"] is None


def test_duplicate_flag_visibility_and_draft_submit(admin, anon):
    s = seller_user("dupv")
    title = uniq("Flagged lamp")
    a = create_listing(s, title=title)
    did = s.post("/api/listings/draft", json=listing_body(title=title.lower())).json()["_id"]
    d = s.post(f"/api/listings/{did}/submit").json()
    assert d["duplicate_of"] == a["_id"]
    assert s.get(f"/api/listings/{did}").json()["duplicate_of"] == a["_id"]
    assert admin.get(f"/api/listings/{did}").json()["duplicate_of"] == a["_id"]
    approve(admin, did)
    assert "duplicate_of" not in anon.get(f"/api/listings/{did}").json()
    rows = anon.get("/api/listings", params={"q": title}).json()["listings"]
    assert rows and all("duplicate_of" not in r for r in rows)


def test_duplicate_precheck_endpoint():
    s = seller_user("dupc")
    title = uniq("Precheck bike")
    img = f"/uploads/listings/{uuid.uuid4().hex}.png"
    a = create_listing(s, title=title, images=[img])
    r = s.post("/api/listings/duplicate-check", json={"title": title.upper(), "images": []})
    assert r.status_code == 200
    d = r.json()
    assert d["duplicate"] is True and d["match"]["_id"] == a["_id"] and d["match"]["title"] == title
    assert d["match"]["reason"] == "title" and d["match"]["image"] == img
    r = s.post("/api/listings/duplicate-check", json={"title": uniq("Other"), "images": [img]}).json()
    assert r["duplicate"] is True and r["match"]["reason"] == "image"
    assert s.post("/api/listings/duplicate-check", json={"title": title, "exclude_id": a["_id"]}).json() == {
        "duplicate": False, "match": None}
    assert s.post("/api/listings/duplicate-check", json={"title": uniq("Nothing like it")}).json()["duplicate"] is False
    # only your own listings are compared
    assert register_user("dupother").post("/api/listings/duplicate-check", json={"title": title}).json()["duplicate"] is False
    assert new_client().post("/api/listings/duplicate-check", json={"title": title}).status_code == 401


# ---------------- fixed price ----------------

def test_fixed_price_uses_bin_price_and_filter(admin, anon):
    s = seller_user("fix")
    tok = uuid.uuid4().hex[:10]
    fixed = active_listing(s, admin, title=f"Fixed {tok}", listing_type="fixed_price", starting_bid=40,
                           reserve_price=100)
    assert fixed["buy_it_now_price"] == 40 and fixed["starting_bid"] == 40 and fixed["reserve_price"] is None
    priced = active_listing(s, admin, title=f"Fixed2 {tok}", listing_type="fixed_price", starting_bid=1,
                            buy_it_now_price=65)
    assert priced["buy_it_now_price"] == 65 and priced["starting_bid"] == 65
    auction = active_listing(s, admin, title=f"Auction {tok}")
    pending = create_listing(s, title=f"Pending fixed {tok}", listing_type="fixed_price", starting_bid=20)
    ids = browse_ids(anon, q=tok, listing_type="fixed_price")
    assert set(ids) == {fixed["_id"], priced["_id"]}
    assert auction["_id"] not in ids and pending["_id"] not in ids
    home = anon.get("/api/listings", params={"listing_type": "fixed_price", "limit": 8}).json()["listings"]
    assert len(home) <= 8 and all(x["listing_type"] == "fixed_price" and x["status"] == "active" for x in home)
    assert s.post("/api/listings", json=listing_body(listing_type="fixed_price", starting_bid=0)).status_code == 400
