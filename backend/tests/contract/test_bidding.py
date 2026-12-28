import pytest

from conftest import (active_listing, approve, create_listing, get_listing, new_client, register_user)


def bid(actor, lid, max_bid):
    return actor.post(f"/api/listings/{lid}/bid", json={"max_bid": max_bid})


# ---------------- guards ----------------

def test_bid_requires_auth(shared_listing, anon):
    assert anon.post(f"/api/listings/{shared_listing['_id']}/bid", json={"max_bid": 50}).status_code == 401


def test_bid_validation_422(shared_listing, buyer1):
    assert buyer1.post(f"/api/listings/{shared_listing['_id']}/bid", json={}).status_code == 422
    assert buyer1.post(f"/api/listings/{shared_listing['_id']}/bid", json={"max_bid": "x"}).status_code == 422


def test_bid_unknown_listing(buyer1):
    r = bid(buyer1, "notanid", 50)
    assert r.status_code == 404 and r.json()["detail"] == "Listing not found"
    assert bid(buyer1, "0" * 24, 50).status_code == 404


def test_bid_on_pending_listing_400(seller, buyer1):
    lst = create_listing(seller)
    r = bid(buyer1, lst["_id"], 50)
    assert r.status_code == 400 and r.json()["detail"] == "This auction is not active"


def test_bid_on_own_listing_400(seller, admin):
    lst = active_listing(seller, admin)
    r = bid(seller, lst["_id"], 50)
    assert r.status_code == 400 and r.json()["detail"] == "You cannot bid on your own auction"


def test_bid_on_fixed_price_400(seller, admin, buyer1):
    lst = active_listing(seller, admin, listing_type="fixed_price", buy_it_now_price=50)
    r = bid(buyer1, lst["_id"], 20)
    assert r.status_code == 400 and r.json()["detail"] == "This is a fixed-price listing"


def test_first_bid_below_starting_400(seller, admin, buyer1):
    lst = active_listing(seller, admin, starting_bid=10)
    r = bid(buyer1, lst["_id"], 9)
    assert r.status_code == 400 and r.json()["detail"] == "Minimum bid is $10.00"


# ---------------- proxy bidding ----------------

def test_first_bid_sets_price_to_starting_bid(seller, admin, buyer1):
    lst = active_listing(seller, admin, starting_bid=10)
    r = bid(buyer1, lst["_id"], 100)
    assert r.status_code == 200
    d = r.json()
    assert d == {"message": "Bid placed successfully", "current_bid": 10, "your_max_bid": 100,
                 "is_winning": True, "reserve_met": True}
    l = get_listing(lst["_id"], buyer1)
    assert l["current_bid"] == 10 and l["bid_count"] == 1
    assert l["highest_bidder_id"] == buyer1.id and l["highest_bidder_name"] == buyer1.name
    assert l["highest_bidder_max_bid"] == 100 and l["bid_increment"] == 1


def test_proxy_bidding_sequence(seller, admin, buyer1, buyer2):
    lst = active_listing(seller, admin, starting_bid=10)
    lid = lst["_id"]
    assert bid(buyer1, lid, 50).json()["current_bid"] == 10
    # Second bidder with lower max: first bidder auto-defends, price = min(lower + inc, higher max)
    r = bid(buyer2, lid, 30).json()
    assert r["message"] == "Bid placed successfully"
    assert r["current_bid"] == 31 and r["is_winning"] is False and r["your_max_bid"] == 30
    l = get_listing(lid)
    assert l["highest_bidder_id"] == buyer1.id and l["current_bid"] == 31
    assert l["bid_count"] == 2 and l["bid_increment"] == 5
    # Higher max by second bidder wins: price = min(prev max + inc(current), new max)
    r = bid(buyer2, lid, 100).json()
    assert r["current_bid"] == 55 and r["is_winning"] is True
    l = get_listing(lid, buyer2)
    assert l["highest_bidder_id"] == buyer2.id and l["highest_bidder_max_bid"] == 100
    assert l["highest_bidder_name"] == buyer2.name and l["current_bid"] == 55 and l["bid_count"] == 3


def test_bid_capped_at_new_max(seller, admin, buyer1, buyer2):
    lst = active_listing(seller, admin, starting_bid=10)
    bid(buyer1, lst["_id"], 20)
    r = bid(buyer2, lst["_id"], 21).json()  # 20 + inc(1) = 21 -> capped at 21
    assert r["current_bid"] == 21 and r["is_winning"] is True


def test_leader_raising_own_max(seller, admin, buyer1):
    lst = active_listing(seller, admin, starting_bid=10)
    bid(buyer1, lst["_id"], 50)
    r = bid(buyer1, lst["_id"], 80)
    assert r.status_code == 200
    assert r.json() == {"message": "Maximum bid updated", "current_bid": 10, "your_max_bid": 80}
    l = get_listing(lst["_id"], buyer1)
    assert l["highest_bidder_max_bid"] == 80 and l["bid_count"] == 1


def test_leader_lowering_own_max_400(seller, admin, buyer1):
    lst = active_listing(seller, admin, starting_bid=10)
    bid(buyer1, lst["_id"], 50)
    r = bid(buyer1, lst["_id"], 40)
    assert r.status_code == 400
    assert r.json()["detail"] == "Your new maximum must be higher than your current maximum bid"


def test_second_bid_below_min_400(seller, admin, buyer1, buyer2):
    lst = active_listing(seller, admin, starting_bid=10)
    bid(buyer1, lst["_id"], 50)
    r = bid(buyer2, lst["_id"], 10)  # needs current(10) + inc(1) = 11
    assert r.status_code == 400 and r.json()["detail"] == "Minimum bid is $11.00"
    assert bid(buyer2, lst["_id"], 11).status_code == 200


@pytest.mark.parametrize("start,inc", [(24, 1), (25, 5), (99, 5), (100, 10), (249, 10), (250, 25),
                                       (500, 50), (1000, 100), (2500, 250), (5000, 500)])
def test_min_bid_follows_increment_table(seller, admin, buyer1, buyer2, start, inc):
    lst = active_listing(seller, admin, starting_bid=start)
    assert bid(buyer1, lst["_id"], start * 3).status_code == 200
    r = bid(buyer2, lst["_id"], start + inc - 0.5)
    assert r.status_code == 400 and r.json()["detail"] == f"Minimum bid is ${start + inc:.2f}"
    assert bid(buyer2, lst["_id"], start + inc).status_code == 200


def test_reserve_not_met_then_met(seller, admin, buyer1, buyer2):
    lst = active_listing(seller, admin, starting_bid=10, reserve_price=40)
    assert lst["reserve_met"] is False
    r = bid(buyer1, lst["_id"], 20).json()
    assert r["reserve_met"] is False
    assert get_listing(lst["_id"])["reserve_met"] is False
    r = bid(buyer2, lst["_id"], 150).json()  # price = min(20 + 1, 150) = 21 < 40 -> still not met
    assert r["reserve_met"] is False and r["current_bid"] == 21
    r = bid(buyer1, lst["_id"], 200).json()  # price = min(150 + inc(21)=1, 200) = 151 >= 40
    assert r["reserve_met"] is True and r["current_bid"] == 151
    assert get_listing(lst["_id"])["reserve_met"] is True


def test_bid_history_masking(seller, admin, buyer1, buyer2):
    lst = active_listing(seller, admin, starting_bid=10)
    bid(buyer1, lst["_id"], 30)
    bid(buyer2, lst["_id"], 60)
    masked = lambda n: n[:1] + "***" + n[-1:]
    anon_hist = get_listing(lst["_id"])["bid_history"]
    assert len(anon_hist) == 2
    assert [h["bidder_name"] for h in anon_hist] == [masked(buyer2.name), masked(buyer1.name)]  # newest first
    for h in anon_hist:
        assert set(h) == {"amount", "bidder_name", "created_at", "is_auto_bid"}
        assert h["is_auto_bid"] is False
    seller_hist = get_listing(lst["_id"], seller)["bid_history"]
    assert [h["bidder_name"] for h in seller_hist] == [buyer2.name, buyer1.name]
    b1_hist = get_listing(lst["_id"], buyer1)["bid_history"]
    assert [h["bidder_name"] for h in b1_hist] == [masked(buyer2.name), buyer1.name]


# ---------------- me/bids ----------------

def test_my_bids_dashboard(seller, admin, buyer1, buyer2):
    lst = active_listing(seller, admin, starting_bid=10)
    bid(buyer1, lst["_id"], 30)
    bid(buyer2, lst["_id"], 60)
    r = buyer1.get("/api/users/me/bids")
    assert r.status_code == 200
    mine = [b for b in r.json()["bids"] if b["_id"] == lst["_id"]]
    assert len(mine) == 1
    assert mine[0]["my_max_bid"] == 30 and mine[0]["is_winning"] is False
    assert isinstance(mine[0]["seller_id"], str)
    r2 = buyer2.get("/api/users/me/bids").json()["bids"]
    m2 = [b for b in r2 if b["_id"] == lst["_id"]][0]
    assert m2["my_max_bid"] == 60 and m2["is_winning"] is True


def test_my_bids_empty_for_new_user(fresh_user):
    assert fresh_user.get("/api/users/me/bids").json() == {"bids": []}


def test_my_bids_requires_auth(anon):
    assert anon.get("/api/users/me/bids").status_code == 401


# ---------------- notifications from bidding ----------------

def test_outbid_notifications_and_read_flow(seller, admin):
    b1, b2 = register_user("nb1"), register_user("nb2")
    lst = active_listing(seller, admin, starting_bid=10)
    bid(b1, lst["_id"], 30)
    bid(b2, lst["_id"], 90)  # b1 outbid
    r = b1.get("/api/notifications")
    assert r.status_code == 200
    d = r.json()
    assert set(d) == {"notifications", "unread_count"}
    outbid = [n for n in d["notifications"] if n["type"] == "outbid"]
    assert len(outbid) == 1
    n = outbid[0]
    assert set(n) >= {"_id", "user_id", "type", "message", "listing_id", "read", "created_at"}
    assert isinstance(n["_id"], str) and n["user_id"] == b1.id and n["listing_id"] == lst["_id"]
    assert n["read"] is False and is_iso_(n["created_at"]) and "outbid" in n["message"]
    assert d["unread_count"] == 1
    # mark single read
    r = b1.put(f"/api/notifications/{n['_id']}/read")
    assert r.status_code == 200 and r.json() == {"message": "Marked as read"}
    d = b1.get("/api/notifications").json()
    assert d["unread_count"] == 0 and d["notifications"][0]["read"] is True


def is_iso_(v):
    from conftest import is_iso
    return is_iso(v)


def test_new_bidder_outbid_immediately_gets_notification(seller, admin):
    b1, b2 = register_user("ob1"), register_user("ob2")
    lst = active_listing(seller, admin, starting_bid=10)
    bid(b1, lst["_id"], 90)
    bid(b2, lst["_id"], 20)
    notes = b2.get("/api/notifications").json()["notifications"]
    assert [n["type"] for n in notes] == ["outbid"]


def test_notifications_read_all_and_limit(seller, admin):
    u = register_user("notif")
    b = register_user("notifb")
    for _ in range(3):
        lst = active_listing(seller, admin, starting_bid=10)
        bid(u, lst["_id"], 20)
        bid(b, lst["_id"], 60)
    d = u.get("/api/notifications").json()
    assert d["unread_count"] == 3 and len(d["notifications"]) == 3
    assert len(u.get("/api/notifications", params={"limit": 2}).json()["notifications"]) == 2
    times = [n["created_at"] for n in d["notifications"]]
    assert times == sorted(times, reverse=True)
    r = u.put("/api/notifications/read-all")
    assert r.status_code == 200 and r.json() == {"message": "All marked as read"}
    d = u.get("/api/notifications").json()
    assert d["unread_count"] == 0 and all(n["read"] for n in d["notifications"])


def test_notification_read_other_users_is_noop(seller, admin):
    u, other = register_user("nr1"), register_user("nr2")
    lst = active_listing(seller, admin, starting_bid=10)
    bid(u, lst["_id"], 20)
    bid(other, lst["_id"], 60)
    nid = u.get("/api/notifications").json()["notifications"][0]["_id"]
    assert other.put(f"/api/notifications/{nid}/read").status_code == 200
    assert u.get("/api/notifications").json()["unread_count"] == 1


def test_notifications_require_auth(anon):
    assert anon.get("/api/notifications").status_code == 401
    assert anon.put("/api/notifications/read-all").status_code == 401
    assert anon.put("/api/notifications/" + "0" * 24 + "/read").status_code == 401


def test_notifications_empty_for_new_user(fresh_user):
    assert fresh_user.get("/api/notifications").json() == {"notifications": [], "unread_count": 0}


def test_notification_read_invalid_id_not_500(buyer1):
    assert buyer1.put("/api/notifications/notanid/read").status_code < 500


# ---------------- sniper ----------------

def test_sniper_bid(seller, admin, buyer1):
    lst = active_listing(seller, admin)
    r = buyer1.post(f"/api/listings/{lst['_id']}/sniper-bid", json={"max_bid": 100, "minutes_before_end": 3})
    assert r.status_code == 200
    assert r.json() == {"message": "Sniper bid scheduled for 3 minutes before auction end"}
    r = buyer1.post(f"/api/listings/{lst['_id']}/sniper-bid", json={"max_bid": 100})  # default 5
    assert r.json()["message"] == "Sniper bid scheduled for 5 minutes before auction end"
    # sniper bids are stored only
    assert get_listing(lst["_id"])["bid_count"] == 0


def test_sniper_bid_guards(seller, admin, buyer1, anon):
    lst = active_listing(seller, admin)
    url = f"/api/listings/{lst['_id']}/sniper-bid"
    assert anon.post(url, json={"max_bid": 5}).status_code == 401
    assert buyer1.post(url, json={"max_bid": 5, "minutes_before_end": 4}).status_code == 422
    assert buyer1.post(url, json={}).status_code == 422
    r = seller.post(url, json={"max_bid": 5})
    assert r.status_code == 400 and r.json()["detail"] == "You cannot bid on your own auction"
    pending = create_listing(seller)
    r = buyer1.post(f"/api/listings/{pending['_id']}/sniper-bid", json={"max_bid": 5})
    assert r.status_code == 400 and r.json()["detail"] == "Listing not available"
    assert buyer1.post("/api/listings/notanid/sniper-bid", json={"max_bid": 5}).status_code == 404
    assert buyer1.post("/api/listings/" + "0" * 24 + "/sniper-bid", json={"max_bid": 5}).status_code == 400


# ---------------- buy it now ----------------

def test_buy_it_now_flow(seller, admin, buyer1):
    lst = active_listing(seller, admin, starting_bid=10, buy_it_now_price=100, listing_type="auction_bin")
    r = buyer1.post(f"/api/listings/{lst['_id']}/buy-now")
    assert r.status_code == 200 and r.json() == {"message": "Purchase successful!", "price": 100}
    l = get_listing(lst["_id"])
    assert l["status"] == "sold" and l["sold_price"] == 100 and l["winner_id"] == buyer1.id
    assert l["sold_via"] == "buy_it_now"
    # transaction exists on buyer's purchases and seller's sales
    p = [t for t in buyer1.get("/api/users/me/purchases").json()["purchases"] if t["listing_id"] == lst["_id"]]
    assert len(p) == 1
    t = p[0]
    assert t["type"] == "buy_it_now" and t["status"] == "pending_payment" and t["amount"] == 100
    assert t["buyer_id"] == buyer1.id and t["seller_id"] == seller.id and isinstance(t["_id"], str)
    assert is_iso_(t["created_at"]) and t["listing"]["_id"] == lst["_id"]
    s = [t for t in seller.get("/api/users/me/sales").json()["sales"] if t["listing_id"] == lst["_id"]]
    assert len(s) == 1 and s[0]["buyer_name"] == buyer1.name and s[0]["listing"]["status"] == "sold"
    # seller notified
    assert any(n["type"] == "item_sold" and n["listing_id"] == lst["_id"]
               for n in seller.get("/api/notifications").json()["notifications"])
    # no longer active -> cannot buy again or bid
    r = buyer1.post(f"/api/listings/{lst['_id']}/buy-now")
    assert r.status_code == 400 and r.json()["detail"] == "This listing is not active"
    assert bid(buyer1, lst["_id"], 500).status_code == 400


def test_buy_it_now_updates_buyer_stats(seller, admin):
    b = register_user("binstats")
    lst = active_listing(seller, admin, starting_bid=10, buy_it_now_price=60)
    assert b.post(f"/api/listings/{lst['_id']}/buy-now").status_code == 200
    me = b.get("/api/auth/me").json()
    assert me["total_purchases"] == 1 and me["auctions_won"] == 1


def test_buy_it_now_updates_seller_stats(seller, admin):
    b = register_user("binstats2")
    lst = active_listing(seller, admin, starting_bid=10, buy_it_now_price=60)
    before = seller.get("/api/auth/me").json()
    assert b.post(f"/api/listings/{lst['_id']}/buy-now").status_code == 200
    after = seller.get("/api/auth/me").json()
    assert after["total_sales"] == before["total_sales"] + 1
    assert after["total_sales_amount"] == before["total_sales_amount"] + 60


def test_buy_it_now_guards(seller, admin, buyer1, anon):
    plain = active_listing(seller, admin)
    r = buyer1.post(f"/api/listings/{plain['_id']}/buy-now")
    assert r.status_code == 400 and r.json()["detail"] == "This listing does not have a Buy It Now option"
    withbin = active_listing(seller, admin, buy_it_now_price=99)
    r = seller.post(f"/api/listings/{withbin['_id']}/buy-now")
    assert r.status_code == 400 and r.json()["detail"] == "You cannot buy your own listing"
    assert anon.post(f"/api/listings/{withbin['_id']}/buy-now").status_code == 401
    pending = create_listing(seller, buy_it_now_price=99)
    assert buyer1.post(f"/api/listings/{pending['_id']}/buy-now").status_code == 400
    assert buyer1.post("/api/listings/notanid/buy-now").status_code == 404
    assert buyer1.post("/api/listings/" + "0" * 24 + "/buy-now").status_code == 404
    # unaffected listing is still active
    assert get_listing(withbin["_id"])["status"] == "active"


def test_buy_it_now_fixed_price_listing(seller, admin, buyer1):
    lst = active_listing(seller, admin, listing_type="fixed_price", buy_it_now_price=45)
    assert buyer1.post(f"/api/listings/{lst['_id']}/buy-now").json()["price"] == 45


# ---------------- best offer ----------------

def test_offer_guards(seller, admin, buyer1, anon):
    plain = active_listing(seller, admin)
    r = buyer1.post(f"/api/listings/{plain['_id']}/best-offer", json={"offer_amount": 5})
    assert r.status_code == 400 and r.json()["detail"] == "This listing does not accept offers"
    lst = active_listing(seller, admin, accepts_best_offer=True)
    url = f"/api/listings/{lst['_id']}/best-offer"
    r = seller.post(url, json={"offer_amount": 5})
    assert r.status_code == 400 and r.json()["detail"] == "You cannot make an offer on your own listing"
    assert anon.post(url, json={"offer_amount": 5}).status_code == 401
    assert buyer1.post(url, json={}).status_code == 422
    assert buyer1.post("/api/listings/notanid/best-offer", json={"offer_amount": 5}).status_code == 404
    assert buyer1.post("/api/listings/" + "0" * 24 + "/best-offer", json={"offer_amount": 5}).status_code == 400


def test_offer_accept_flow(seller, admin):
    b = register_user("offer_acc")
    lst = active_listing(seller, admin, starting_bid=50, accepts_best_offer=True)
    r = b.post(f"/api/listings/{lst['_id']}/best-offer", json={"offer_amount": 42.5, "message": "pls"})
    assert r.status_code == 200
    d = r.json()
    assert d["message"] == "Offer submitted" and isinstance(d["offer_id"], str)
    assert any(n["type"] == "new_offer" and "42.50" in n["message"]
               for n in seller.get("/api/notifications").json()["notifications"])
    # only the seller may respond
    r = b.put(f"/api/offers/{d['offer_id']}/respond", params={"action": "accept"})
    assert r.status_code == 403 and r.json()["detail"] == "Only the seller can respond to offers"
    r = seller.put(f"/api/offers/{d['offer_id']}/respond", params={"action": "accept"})
    assert r.status_code == 200 and r.json() == {"message": "Offer accepted"}
    l = get_listing(lst["_id"])
    assert l["status"] == "sold" and l["sold_price"] == 42.5 and l["winner_id"] == b.id
    assert l["sold_via"] == "best_offer"
    assert any(n["type"] == "offer_accepted" for n in b.get("/api/notifications").json()["notifications"])


def test_offer_decline_flow(seller, admin):
    b = register_user("offer_dec")
    lst = active_listing(seller, admin, accepts_best_offer=True)
    oid = b.post(f"/api/listings/{lst['_id']}/best-offer", json={"offer_amount": 3}).json()["offer_id"]
    r = seller.put(f"/api/offers/{oid}/respond", params={"action": "decline"})
    assert r.status_code == 200 and r.json() == {"message": "Offer declineed"}  # sic
    assert get_listing(lst["_id"])["status"] == "active"
    assert any(n["type"] == "offer_declined" for n in b.get("/api/notifications").json()["notifications"])


def test_offer_counter_flow(seller, admin):
    b = register_user("offer_ctr")
    lst = active_listing(seller, admin, accepts_best_offer=True)
    oid = b.post(f"/api/listings/{lst['_id']}/best-offer", json={"offer_amount": 3}).json()["offer_id"]
    r = seller.put(f"/api/offers/{oid}/respond", params={"action": "counter"})
    assert r.status_code == 400 and r.json()["detail"] == "Counter amount required"
    r = seller.put(f"/api/offers/{oid}/respond", params={"action": "counter", "counter_amount": 8})
    assert r.status_code == 200 and r.json() == {"message": "Offer countered"}
    assert any(n["type"] == "counter_offer" and "8.00" in n["message"]
               for n in b.get("/api/notifications").json()["notifications"])


def test_offer_respond_errors(seller, anon):
    assert anon.put("/api/offers/" + "0" * 24 + "/respond", params={"action": "accept"}).status_code == 401
    assert seller.put("/api/offers/" + "0" * 24 + "/respond", params={"action": "accept"}).status_code == 404
    assert seller.put("/api/offers/notanid/respond", params={"action": "accept"}).status_code == 404
    assert seller.put("/api/offers/" + "0" * 24 + "/respond", params={"action": "nope"}).status_code == 422
    assert seller.put("/api/offers/" + "0" * 24 + "/respond").status_code == 422


# ---------------- proxy max secrecy ----------------

def test_leader_max_bid_is_secret(seller, admin, buyer1, buyer2):
    lst = active_listing(seller, admin, starting_bid=10)
    lid = lst["_id"]
    bid(buyer1, lid, 500)
    bid(buyer2, lid, 30)  # outbid by buyer1's proxy
    anon = get_listing(lid)
    assert anon["highest_bidder_id"] == buyer1.id
    assert anon["highest_bidder_max_bid"] is None
    assert anon["highest_bidder_name"] != buyer1.name and "***" in anon["highest_bidder_name"]
    rival = get_listing(lid, buyer2)
    assert rival["highest_bidder_max_bid"] is None and "***" in rival["highest_bidder_name"]
    own = get_listing(lid, seller)
    assert own["highest_bidder_max_bid"] is None and own["highest_bidder_name"] == buyer1.name
    mine = get_listing(lid, buyer1)
    assert mine["highest_bidder_max_bid"] == 500
    browse = new_client().get("/api/listings", params={"seller_id": seller.id, "limit": 100}).json()["listings"]
    row = next(x for x in browse if x["_id"] == lid)
    assert row["highest_bidder_max_bid"] is None and "***" in row["highest_bidder_name"]


def test_listings_filter_by_seller(seller, admin, buyer1):
    lst = active_listing(seller, admin, starting_bid=10)
    rows = new_client().get("/api/listings", params={"seller_id": seller.id, "limit": 100}).json()["listings"]
    assert rows and all(x["seller_id"] == seller.id for x in rows)
    assert any(x["_id"] == lst["_id"] for x in rows)
    none = new_client().get("/api/listings", params={"seller_id": buyer1.id}).json()
    assert all(x["seller_id"] == buyer1.id for x in none["listings"])


# ---------------- latest bids for the home page ----------------

def test_listing_bids_are_masked_and_do_not_count_a_view(seller, admin, buyer1, buyer2, anon):
    lst = active_listing(seller, admin)
    views = get_listing(lst["_id"])["views_count"]
    assert anon.get(f"/api/listings/{lst['_id']}/bids").json() == {"bids": []}
    price = lst["starting_bid"]
    assert buyer1.post(f"/api/listings/{lst['_id']}/bid", json={"max_bid": price}).status_code == 200
    assert buyer2.post(f"/api/listings/{lst['_id']}/bid", json={"max_bid": price + 50}).status_code == 200
    bids = anon.get(f"/api/listings/{lst['_id']}/bids?limit=1").json()["bids"]
    assert len(bids) == 1 and bids[0]["amount"] >= price
    assert set(bids[0]) == {"amount", "bidder_name", "created_at"} and "***" in bids[0]["bidder_name"]
    assert get_listing(lst["_id"])["views_count"] == views + 1  # only the two GET /listings/{id} calls count


def test_listing_bids_hidden_until_live(seller, anon):
    pending = create_listing(seller)
    assert anon.get(f"/api/listings/{pending['_id']}/bids").json() == {"bids": []}
