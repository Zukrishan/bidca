import uuid

import pytest

from conftest import (active_listing, approve, create_listing, get_listing, is_iso, is_num,
                      listing_body, new_client)

LISTING_KEYS = ["_id", "title", "category", "subcategory", "description", "city", "province", "images",
                "condition", "listing_type", "starting_bid", "current_bid", "reserve_price", "reserve_met",
                "buy_it_now_price", "accepts_best_offer", "shipping_cost", "shipping_from", "duration_days",
                "start_time", "end_time", "seller_id", "seller_name", "seller_city", "seller_verified",
                "seller_rating", "seller_total_ratings", "seller_positive_pct", "bid_count", "bid_increment",
                "highest_bidder_id", "highest_bidder_name", "highest_bidder_max_bid", "status", "winner_id",
                "sold_price", "watchers_count", "views_count", "created_at"]


def assert_listing_shape(d):
    for k in LISTING_KEYS:
        assert k in d, f"missing {k}"
    assert isinstance(d["_id"], str) and isinstance(d["seller_id"], str)
    assert isinstance(d["images"], list)
    assert is_num(d["current_bid"]) and is_num(d["starting_bid"])
    assert isinstance(d["bid_count"], int) and isinstance(d["reserve_met"], bool)
    for k in ("start_time", "end_time", "created_at"):
        assert is_iso(d[k]), k


# ---------------- create ----------------

def test_create_listing_shape(seller):
    r = seller.post("/api/listings", json=listing_body(
        starting_bid=20, reserve_price=50, buy_it_now_price=200, accepts_best_offer=True,
        images=["/uploads/listings/x.png"], condition="like_new", duration_days=3, shipping_cost=0))
    assert r.status_code == 201
    d = r.json()
    assert_listing_shape(d)
    assert d["status"] == "pending"
    assert d["seller_id"] == seller.id and d["seller_name"] == seller.name
    assert d["current_bid"] == 20 and d["starting_bid"] == 20
    assert d["reserve_met"] is False and d["reserve_price"] == 50
    assert d["buy_it_now_price"] == 200 and d["accepts_best_offer"] is True
    assert d["bid_count"] == 0 and d["bid_increment"] == 1
    assert d["highest_bidder_id"] is None and d["winner_id"] is None and d["sold_price"] is None
    assert d["watchers_count"] == 0 and d["views_count"] == 0
    assert d["images"] == ["/uploads/listings/x.png"] and d["condition"] == "like_new"
    assert d["duration_days"] == 3 and d["seller_positive_pct"] == 100.0


def test_create_listing_defaults_and_reserve_met_without_reserve(seller):
    d = seller.post("/api/listings", json={
        "title": "t", "category": "Other", "description": "d", "city": "Victoria", "starting_bid": 1}).json()
    assert d["province"] == "British Columbia" and d["duration_days"] == 7
    assert d["condition"] == "good" and d["listing_type"] == "auction"
    assert d["reserve_met"] is True and d["images"] == [] and d["shipping_cost"] == 0
    assert d["accepts_best_offer"] is False and d["subcategory"] is None


def test_create_listing_requires_auth(anon):
    assert anon.post("/api/listings", json=listing_body()).status_code == 401


@pytest.mark.parametrize("override", [
    {"duration_days": 4}, {"condition": "broken"}, {"listing_type": "raffle"},
    {"starting_bid": "abc"}, {"title": None},
])
def test_create_listing_validation_422(seller, override):
    r = seller.post("/api/listings", json=listing_body(**override))
    assert r.status_code == 422


def test_create_listing_missing_fields_422(seller):
    assert seller.post("/api/listings", json={"title": "x"}).status_code == 422


def test_create_listing_reserve_below_start_400(seller):
    r = seller.post("/api/listings", json=listing_body(starting_bid=50, reserve_price=10))
    assert r.status_code == 400
    assert r.json()["detail"] == "Reserve price must be higher than starting bid"


def test_create_listing_bin_not_above_start_400(seller):
    r = seller.post("/api/listings", json=listing_body(starting_bid=50, buy_it_now_price=50))
    assert r.status_code == 400
    assert r.json()["detail"] == "Buy It Now price must be higher than starting bid"


@pytest.mark.parametrize("start,inc", [(1, 1), (24, 1), (25, 5), (99, 5), (100, 10), (250, 25), (500, 50),
                                       (1000, 100), (2500, 250), (5000, 500), (9000, 500)])
def test_bid_increment_on_creation(seller, start, inc):
    assert create_listing(seller, starting_bid=start)["bid_increment"] == inc


# ---------------- detail ----------------

def test_pending_listing_not_in_default_browse_but_visible_by_status(seller):
    lst = create_listing(seller)
    anon = new_client()
    assert lst["_id"] not in [x["_id"] for x in anon.get("/api/listings", params={"q": lst["title"]}).json()["listings"]]
    pend = anon.get("/api/listings", params={"status": "pending", "q": lst["title"]}).json()["listings"]
    assert [x["_id"] for x in pend] == [lst["_id"]]


def test_listing_detail_anonymous_shape(shared_listing, seller):
    r = new_client().get(f"/api/listings/{shared_listing['_id']}")
    assert r.status_code == 200
    d = r.json()
    assert_listing_shape(d)
    assert d["status"] == "active"
    assert d["bid_history"] == [] or isinstance(d["bid_history"], list)
    assert d["is_watching"] is False and d["is_seller"] is False
    assert isinstance(d["related_items"], list) and len(d["related_items"]) <= 6
    for rel in d["related_items"]:
        assert isinstance(rel["_id"], str) and rel["_id"] != d["_id"] and rel["category"] == d["category"]
    si = d["seller_info"]
    assert set(si) == {"full_name", "city", "seller_rating", "total_ratings", "positive_percentage",
                       "verification_badge", "total_sales", "member_since",
                       "id_checked", "verified", "tiers"}
    assert si["full_name"] == seller.name and is_iso(si["member_since"])


def test_listing_detail_is_seller_flag(shared_listing, seller, buyer1):
    assert get_listing(shared_listing["_id"], seller)["is_seller"] is True
    assert get_listing(shared_listing["_id"], buyer1)["is_seller"] is False


def test_listing_detail_increments_views(seller, admin):
    lst = active_listing(seller, admin)
    v0 = get_listing(lst["_id"])["views_count"]
    v1 = get_listing(lst["_id"])["views_count"]
    assert v1 == v0 + 1  # each GET returns the pre-increment doc of the next
    assert get_listing(lst["_id"])["views_count"] == v1 + 1


def test_listing_detail_404(anon):
    r = anon.get("/api/listings/notanid")
    assert r.status_code == 404 and r.json()["detail"] == "Listing not found"
    assert anon.get("/api/listings/" + "0" * 24).status_code == 404


# ---------------- browse ----------------

def test_browse_shape(anon):
    r = anon.get("/api/listings")
    assert r.status_code == 200
    d = r.json()
    assert set(d) == {"listings", "total", "page", "pages"}
    assert d["page"] == 1 and isinstance(d["total"], int) and d["pages"] >= 1
    assert len(d["listings"]) <= 24
    for l in d["listings"]:
        assert_listing_shape(l)
        assert l["status"] == "active"


def test_browse_filters_and_sorts(seller, admin):
    tok = uuid.uuid4().hex[:10]
    a = active_listing(seller, admin, title=f"Alpha {tok}", category="Fashion", subcategory="Shoes",
                       starting_bid=10, condition="new", city="Victoria", shipping_cost=0)
    b = active_listing(seller, admin, title=f"Beta {tok}", category="Fashion", subcategory="Bags",
                       starting_bid=60, condition="fair", city="Vancouver", shipping_cost=9,
                       listing_type="fixed_price", description=f"desc-{tok}-unique")
    c = active_listing(seller, admin, title=f"Gamma {tok}", category="Toys & Games", starting_bid=30)
    anon = new_client()

    def ids(**p):
        r = anon.get("/api/listings", params={"q": tok, **p})
        assert r.status_code == 200
        return [x["_id"] for x in r.json()["listings"]]

    assert set(ids()) == {a["_id"], b["_id"], c["_id"]}
    assert ids(q=f"desc-{tok}-unique") == [b["_id"]]  # matches description
    assert ids(q=f"ALPHA {tok}") == [a["_id"]]  # case-insensitive
    assert set(ids(category="Fashion")) == {a["_id"], b["_id"]}
    assert ids(subcategory="Shoes") == [a["_id"]]
    assert ids(condition="fair") == [b["_id"]]
    assert ids(city="Victoria") == [a["_id"]]
    assert set(ids(province="British Columbia")) == {a["_id"], b["_id"], c["_id"]}
    assert ids(province="Alberta") == []
    assert ids(listing_type="fixed_price") == [b["_id"]]
    assert ids(free_shipping="true", category="Fashion") == [a["_id"]]
    assert set(ids(min_price=30)) == {b["_id"], c["_id"]}
    assert set(ids(max_price=30)) == {a["_id"], c["_id"]}
    assert ids(min_price=20, max_price=40) == [c["_id"]]
    assert ids(sort="lowest_price") == [a["_id"], c["_id"], b["_id"]]
    assert ids(sort="highest_price") == [b["_id"], c["_id"], a["_id"]]
    assert ids(sort="newly_listed") == [c["_id"], b["_id"], a["_id"]]
    assert set(ids(sort="most_bids")) == {a["_id"], b["_id"], c["_id"]}
    assert set(ids(sort="bogus")) == {a["_id"], b["_id"], c["_id"]}  # falls back to default
    assert ids(seller_rating=4.5) == []  # new seller has rating 0

    r = anon.get("/api/listings", params={"q": tok, "limit": 2, "sort": "lowest_price"}).json()
    assert r["total"] == 3 and r["pages"] == 2 and len(r["listings"]) == 2 and r["page"] == 1
    r2 = anon.get("/api/listings", params={"q": tok, "limit": 2, "page": 2, "sort": "lowest_price"}).json()
    assert [x["_id"] for x in r2["listings"]] == [b["_id"]] and r2["page"] == 2
    empty = anon.get("/api/listings", params={"q": "zzz" + tok}).json()
    assert empty["listings"] == [] and empty["total"] == 0 and empty["pages"] == 1


def test_browse_default_sort_ending_soonest(seller, admin):
    tok = uuid.uuid4().hex[:10]
    long_ = active_listing(seller, admin, title=f"L {tok}", duration_days=10)
    short = active_listing(seller, admin, title=f"S {tok}", duration_days=1)
    ids = [x["_id"] for x in new_client().get("/api/listings", params={"q": tok}).json()["listings"]]
    assert ids == [short["_id"], long_["_id"]]


def test_browse_invalid_params_422(anon):
    assert anon.get("/api/listings", params={"min_price": "abc"}).status_code == 422
    assert anon.get("/api/listings", params={"page": "x"}).status_code == 422


def test_browse_limit_zero_not_500(anon):
    assert anon.get("/api/listings", params={"limit": 0}).status_code < 500


def test_featured(shared_listing, anon):
    r = anon.get("/api/listings/featured")
    assert r.status_code == 200
    ls = r.json()["listings"]
    assert set(r.json()) == {"listings"} and len(ls) <= 8
    for l in ls:
        assert_listing_shape(l)
        assert l["status"] == "active" and l["listing_type"] in ("auction", "auction_bin")
    counts = [l["bid_count"] for l in ls]
    assert counts == sorted(counts, reverse=True)


def test_ending_soon(anon):
    r = anon.get("/api/listings/ending-soon")
    assert r.status_code == 200
    ls = r.json()["listings"]
    assert len(ls) <= 12
    for l in ls:
        assert l["status"] == "active" and is_iso(l["end_time"])


# ---------------- relist / report ----------------

def test_relist_flow(seller, admin, buyer1):
    lst = active_listing(seller, admin, starting_bid=10, reserve_price=30)
    # Active listings cannot be relisted
    r = seller.post(f"/api/listings/{lst['_id']}/relist")
    assert r.status_code == 400 and r.json()["detail"] == "Can only relist ended or unsold items"
    approve(admin, lst["_id"], "unsold")
    # Not the owner
    r = buyer1.post(f"/api/listings/{lst['_id']}/relist")
    assert r.status_code == 403 and r.json()["detail"] == "Not authorized"
    r = seller.post(f"/api/listings/{lst['_id']}/relist", params={"duration_days": 3})
    assert r.status_code == 200 and r.json() == {"message": "Item relisted for approval"}
    d = get_listing(lst["_id"])
    assert d["status"] == "pending" and d["bid_count"] == 0 and d["current_bid"] == 10
    assert d["reserve_met"] is False and d["highest_bidder_id"] is None


def test_relist_ended_status_and_default_duration(seller, admin):
    lst = active_listing(seller, admin)
    approve(admin, lst["_id"], "ended")
    assert seller.post(f"/api/listings/{lst['_id']}/relist").status_code == 200
    assert get_listing(lst["_id"])["status"] == "pending"


def test_relist_errors(seller, anon):
    assert anon.post("/api/listings/" + "0" * 24 + "/relist").status_code == 401
    assert seller.post("/api/listings/notanid/relist").status_code == 404
    assert seller.post("/api/listings/" + "0" * 24 + "/relist").status_code == 404


def test_report_listing_and_admin_reports(shared_listing, buyer1, admin):
    reason = f"spam-{uuid.uuid4().hex[:6]}"
    r = buyer1.post(f"/api/listings/{shared_listing['_id']}/report",
                    json={"reason": reason, "description": "looks fake"})
    assert r.status_code == 200 and r.json() == {"message": "Report submitted"}
    rep = admin.get("/api/admin/reports", params={"limit": 100}).json()
    assert set(rep) == {"reports", "total", "page"}
    mine = [x for x in rep["reports"] if x["reason"] == reason]
    # (if more than 100 pending reports exist we page further)
    page = 2
    while not mine and len(rep["reports"]) == 100:
        rep = admin.get("/api/admin/reports", params={"limit": 100, "page": page}).json()
        mine = [x for x in rep["reports"] if x["reason"] == reason]
        page += 1
    assert len(mine) == 1
    m = mine[0]
    assert isinstance(m["_id"], str) and m["listing_id"] == shared_listing["_id"]
    assert m["listing_title"] == shared_listing["title"] and m["reporter_id"] == buyer1.id
    assert m["reporter_email"] == buyer1.email and m["status"] == "pending"
    assert m["description"] == "looks fake" and is_iso(m["created_at"])


def test_report_listing_errors(shared_listing, buyer1, anon):
    assert anon.post(f"/api/listings/{shared_listing['_id']}/report",
                     json={"reason": "a", "description": "b"}).status_code == 401
    assert buyer1.post(f"/api/listings/{shared_listing['_id']}/report", json={"reason": "a"}).status_code == 422
    r = buyer1.post("/api/listings/" + "0" * 24 + "/report", json={"reason": "a", "description": "b"})
    assert r.status_code == 404 and r.json()["detail"] == "Listing not found"


def test_fixed_price_create_like_the_form(seller):
    # The sell form sends starting_bid == buy_it_now_price for fixed price
    lst = create_listing(seller, listing_type="fixed_price", starting_bid=250, buy_it_now_price=250,
                         reserve_price=100, accepts_best_offer=True)
    assert lst["listing_type"] == "fixed_price"
    assert lst["buy_it_now_price"] == 250 and lst["current_bid"] == 250
    assert lst["reserve_price"] is None and lst["accepts_best_offer"] is True


def test_fixed_price_from_starting_bid_is_buyable(seller):
    lst = create_listing(seller, listing_type="fixed_price", starting_bid=40)
    assert lst["buy_it_now_price"] == 40 and lst["current_bid"] == 40
