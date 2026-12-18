import pytest

from conftest import (active_listing, create_listing, get_listing, is_iso, is_num, register_user)


# ---------------- watchlist ----------------

def test_watch_toggle_and_list(seller, admin):
    u = register_user("watch")
    lst = active_listing(seller, admin)
    lid = lst["_id"]
    r = u.post(f"/api/listings/{lid}/watch")
    assert r.status_code == 200 and r.json() == {"watching": True, "message": "Added to watchlist"}
    d = get_listing(lid, u)
    assert d["is_watching"] is True
    assert get_listing(lid)["watchers_count"] == 1
    wl = u.get("/api/users/me/watchlist")
    assert wl.status_code == 200
    items = wl.json()["watchlist"]
    assert [x["_id"] for x in items] == [lid]
    assert isinstance(items[0]["seller_id"], str) and items[0]["title"] == lst["title"]
    r = u.post(f"/api/listings/{lid}/watch")
    assert r.json() == {"watching": False, "message": "Removed from watchlist"}
    assert u.get("/api/users/me/watchlist").json() == {"watchlist": []}
    assert get_listing(lid)["watchers_count"] == 0
    assert get_listing(lid, u)["is_watching"] is False


def test_watchlist_most_recent_first(seller, admin):
    u = register_user("watch2")
    a, b = active_listing(seller, admin), active_listing(seller, admin)
    u.post(f"/api/listings/{a['_id']}/watch")
    u.post(f"/api/listings/{b['_id']}/watch")
    assert [x["_id"] for x in u.get("/api/users/me/watchlist").json()["watchlist"]] == [b["_id"], a["_id"]]


def test_watch_requires_auth(shared_listing, anon):
    assert anon.post(f"/api/listings/{shared_listing['_id']}/watch").status_code == 401
    assert anon.get("/api/users/me/watchlist").status_code == 401


def test_watch_invalid_id_not_500(buyer1):
    assert buyer1.post("/api/listings/notanid/watch").status_code < 500


# ---------------- saved searches ----------------

def test_saved_search_crud():
    u = register_user("ss")
    r = u.post("/api/saved-searches", json={"name": "Cheap phones", "query": "iphone", "category": "Electronics",
                                            "min_price": 10, "max_price": 300})
    assert r.status_code == 200
    d = r.json()
    assert d["message"] == "Search saved" and isinstance(d["id"], str)
    sid = d["id"]
    r = u.post("/api/saved-searches", json={"name": "Bare", "query": "x"})
    sid2 = r.json()["id"]
    lst = u.get("/api/saved-searches")
    assert lst.status_code == 200
    ss = lst.json()["saved_searches"]
    assert {s["_id"] for s in ss} == {sid, sid2}
    full = [s for s in ss if s["_id"] == sid][0]
    assert set(full) == {"_id", "user_id", "name", "query", "category", "min_price", "max_price", "notify",
                         "created_at"}
    assert full["user_id"] == u.id and full["notify"] is True and is_iso(full["created_at"])
    assert full["name"] == "Cheap phones" and full["category"] == "Electronics"
    assert full["min_price"] == 10 and full["max_price"] == 300
    bare = [s for s in ss if s["_id"] == sid2][0]
    assert bare["category"] is None and bare["min_price"] is None and bare["max_price"] is None
    r = u.delete(f"/api/saved-searches/{sid}")
    assert r.status_code == 200 and r.json() == {"message": "Search deleted"}
    assert [s["_id"] for s in u.get("/api/saved-searches").json()["saved_searches"]] == [sid2]


def test_saved_search_isolation_between_users():
    a, b = register_user("ssa"), register_user("ssb")
    sid = a.post("/api/saved-searches", json={"name": "n", "query": "q"}).json()["id"]
    assert b.get("/api/saved-searches").json() == {"saved_searches": []}
    # deleting somebody else's search reports success but leaves it intact
    assert b.delete(f"/api/saved-searches/{sid}").status_code == 200
    assert len(a.get("/api/saved-searches").json()["saved_searches"]) == 1


def test_saved_search_validation_and_auth(anon, buyer1):
    assert anon.post("/api/saved-searches", json={"name": "n", "query": "q"}).status_code == 401
    assert anon.get("/api/saved-searches").status_code == 401
    assert anon.delete("/api/saved-searches/" + "0" * 24).status_code == 401
    assert buyer1.post("/api/saved-searches", json={"name": "n"}).status_code == 422
    assert buyer1.post("/api/saved-searches", json={"name": "n", "query": "q", "min_price": "x"}).status_code == 422
    assert buyer1.delete("/api/saved-searches/" + "0" * 24).status_code == 200  # nonexistent: still 200


def test_saved_search_delete_invalid_id_not_500(buyer1):
    assert buyer1.delete("/api/saved-searches/notanid").status_code < 500


# ---------------- feedback ----------------

def _sale(seller, admin):
    buyer = register_user("fbbuyer")
    lst = active_listing(seller, admin, buy_it_now_price=50)
    assert buyer.post(f"/api/listings/{lst['_id']}/buy-now").status_code == 200
    tid = buyer.get("/api/users/me/purchases").json()["purchases"][0]["_id"]
    return buyer, lst, tid


def test_feedback_flow_and_rating_update(admin):
    sel = register_user("fbseller")
    buyer, lst, tid = _sale(sel, admin)
    r = buyer.post(f"/api/transactions/{tid}/feedback", json={"rating": "positive", "comment": "Great"})
    assert r.status_code == 200 and r.json() == {"message": "Feedback submitted"}
    # duplicate from same user
    r = buyer.post(f"/api/transactions/{tid}/feedback", json={"rating": "positive", "comment": "again"})
    assert r.status_code == 409
    assert r.json()["detail"] == "You have already rated this transaction"
    # list the seller's feedback (public)
    r = register_user("fbviewer").get(f"/api/users/{sel.id}/feedback")
    assert r.status_code == 200
    d = r.json()
    assert d["total"] == 1 and len(d["feedback"]) == 1
    f = d["feedback"][0]
    assert set(f) == {"_id", "transaction_id", "listing_id", "from_user_id", "from_user_name", "to_user_id",
                      "rating", "comment", "feedback_type", "created_at", "from_user_public_name"}
    assert f["transaction_id"] == tid and f["listing_id"] == lst["_id"]
    assert f["from_user_id"] == buyer.id and f["to_user_id"] == sel.id
    assert f["feedback_type"] == "buyer_to_seller" and f["rating"] == "positive" and f["comment"] == "Great"
    assert f["from_user_name"] == buyer.name and is_iso(f["created_at"])
    # seller rating stats updated
    me = sel.get("/api/auth/me").json()
    assert me["total_ratings"] == 1 and me["positive_ratings"] == 1 and me["seller_rating"] == 5.0
    prof = sel.get(f"/api/users/{sel.id}/profile").json()
    assert prof["total_ratings"] == 1 and prof["positive_percentage"] == 100.0 and prof["seller_rating"] == 5.0
    # seller replies to the buyer
    r = sel.post(f"/api/transactions/{tid}/feedback", json={"rating": "negative", "comment": "slow"})
    assert r.status_code == 200
    fb = sel.get(f"/api/users/{buyer.id}/feedback").json()
    assert fb["total"] == 1 and fb["feedback"][0]["feedback_type"] == "seller_to_buyer"
    b = buyer.get("/api/auth/me").json()
    assert b["negative_ratings"] == 1 and b["seller_rating"] == 0.0
    # seller-stats reflect the rating
    st = sel.get("/api/users/me/seller-stats").json()
    assert st["seller_rating"] == 5.0 and st["total_ratings"] == 1 and st["positive_percentage"] == 100.0


def test_feedback_neutral_weighting(admin):
    sel = register_user("fbneutral")
    buyer, _, tid = _sale(sel, admin)
    assert buyer.post(f"/api/transactions/{tid}/feedback", json={"rating": "neutral", "comment": "ok"}).status_code == 200
    me = sel.get("/api/auth/me").json()
    assert me["neutral_ratings"] == 1 and me["seller_rating"] == 3.0
    assert sel.get(f"/api/users/{sel.id}/profile").json()["positive_percentage"] == 0.0


def test_feedback_guards(admin, buyer2):
    sel = register_user("fbguard")
    buyer, _, tid = _sale(sel, admin)
    url = f"/api/transactions/{tid}/feedback"
    assert buyer.post(url, json={"rating": "great", "comment": "x"}).status_code == 422
    assert buyer.post(url, json={"rating": "positive"}).status_code == 422
    r = buyer2.post(url, json={"rating": "positive", "comment": "x"})
    assert r.status_code == 403 and r.json()["detail"] == "Not authorized"
    assert new_anon_post(url).status_code == 401
    r = buyer.post("/api/transactions/" + "0" * 24 + "/feedback", json={"rating": "positive", "comment": "x"})
    assert r.status_code == 404 and r.json()["detail"] == "Transaction not found"
    assert buyer.post("/api/transactions/notanid/feedback", json={"rating": "positive", "comment": "x"}).status_code == 404


def new_anon_post(url):
    from conftest import new_client
    return new_client().post(url, json={"rating": "positive", "comment": "x"})


def test_user_feedback_pagination_and_empty(fresh_user):
    r = fresh_user.get(f"/api/users/{fresh_user.id}/feedback")
    assert r.status_code == 200 and r.json() == {"feedback": [], "total": 0}
    assert fresh_user.get("/api/users/unknown/feedback", params={"page": 2, "limit": 5}).json() == {"feedback": [], "total": 0}


# ---------------- dashboards ----------------

def test_my_listings_and_status_filter(seller, admin):
    u = register_user("mylist")
    a = create_listing(u)
    b = active_listing(u, admin)
    r = u.get("/api/users/me/listings")
    assert r.status_code == 200
    ls = r.json()["listings"]
    assert [x["_id"] for x in ls] == [b["_id"], a["_id"]]  # newest first
    assert all(isinstance(x["seller_id"], str) and x["seller_id"] == u.id for x in ls)
    r = u.get("/api/users/me/listings", params={"status": "pending"}).json()["listings"]
    assert [x["_id"] for x in r] == [a["_id"]]
    assert u.get("/api/users/me/listings", params={"status": "sold"}).json() == {"listings": []}


def test_purchases_and_sales_empty(fresh_user):
    assert fresh_user.get("/api/users/me/purchases").json() == {"purchases": []}
    assert fresh_user.get("/api/users/me/sales").json() == {"sales": []}


def test_seller_stats(admin):
    u = register_user("stats")
    buyer = register_user("statsb")
    a = create_listing(u)
    b = active_listing(u, admin)
    c = active_listing(u, admin, buy_it_now_price=40)
    buyer.post(f"/api/listings/{c['_id']}/buy-now")
    d = active_listing(u, admin)
    admin.put(f"/api/admin/listings/{d['_id']}", json={"status": "unsold"})
    # watch + bid on active listing b
    buyer.post(f"/api/listings/{b['_id']}/watch")
    buyer.post(f"/api/listings/{b['_id']}/bid", json={"max_bid": 20})
    r = u.get("/api/users/me/seller-stats")
    assert r.status_code == 200
    s = r.json()
    assert set(s) == {"active_listings", "pending_listings", "sold_listings", "unsold_listings", "total_watchers",
                      "total_views", "total_sales", "total_revenue", "seller_rating", "total_ratings",
                      "positive_percentage"}
    assert s["active_listings"] == 1 and s["pending_listings"] == 1
    assert s["sold_listings"] == 1 and s["unsold_listings"] == 1
    assert s["total_watchers"] == 1 and is_num(s["total_views"])
    assert s["total_ratings"] == 0 and s["positive_percentage"] == 100.0


@pytest.mark.parametrize("path", ["/api/users/me/bids", "/api/users/me/listings", "/api/users/me/purchases",
                                  "/api/users/me/sales", "/api/users/me/seller-stats", "/api/users/me/watchlist",
                                  "/api/saved-searches", "/api/notifications", "/api/verification/status"])
def test_dashboard_requires_auth(anon, path):
    assert anon.get(path).status_code == 401


def test_notifications_skip_pages(seller, admin, buyer1, buyer2):
    for _ in range(3):
        lid = active_listing(seller, admin, starting_bid=10)["_id"]
        assert buyer1.post(f"/api/listings/{lid}/bid", json={"max_bid": 20}).status_code == 200
        assert buyer2.post(f"/api/listings/{lid}/bid", json={"max_bid": 40}).status_code == 200
    mine = buyer1.get("/api/notifications", params={"limit": 100}).json()["notifications"]
    assert len(mine) >= 3
    page = buyer1.get("/api/notifications", params={"skip": 1, "limit": 2}).json()["notifications"]
    assert [n["_id"] for n in page] == [n["_id"] for n in mine[1:3]]
