"""Contract tests for the redesign endpoints: offers/snipes lists, counter-response, transaction detail and
delivery, profile update, account deletion, contact form, register password rule.

Contact tests need the server started with EMAIL_DEV_CAPTURE_DIR (same dir as test_password.py).
"""
import time
import uuid

from conftest import PASSWORD, active_listing, get_listing, new_client, register_user
from test_password import wait_mails

SUPPORT = "support@bidca.ca"


def make_offer(buyer, lst, amount=30):
    r = buyer.post(f"/api/listings/{lst['_id']}/best-offer", json={"offer_amount": amount})
    assert r.status_code == 200, r.text
    return r.json()["offer_id"]


def tx_for(buyer, listing_id):
    ps = [p for p in buyer.get("/api/users/me/purchases").json()["purchases"] if p["listing_id"] == listing_id]
    assert len(ps) == 1, ps
    return ps[0]


def bc_seller():
    return register_user("rseller")


# ---------------- offers lists ----------------

def test_my_offers_and_incoming(admin):
    s = bc_seller()
    b = register_user("roffer")
    l1 = active_listing(s, admin, accepts_best_offer=True)
    l2 = active_listing(s, admin, accepts_best_offer=True)
    o1 = make_offer(b, l1, 20)
    o2 = make_offer(b, l2, 25)
    mine = b.get("/api/users/me/offers").json()["offers"]
    assert [o["_id"] for o in mine] == [o2, o1]  # newest first
    assert mine[0]["listing"]["_id"] == l2["_id"] and mine[0]["amount"] == 25
    inc = s.get("/api/users/me/offers/incoming").json()["offers"]
    assert [o["_id"] for o in inc] == [o2, o1]
    assert inc[0]["listing"]["_id"] == l2["_id"]
    # declined offers drop out of incoming but stay in my offers
    assert s.put(f"/api/offers/{o1}/respond", params={"action": "decline"}).status_code == 200
    assert [o["_id"] for o in s.get("/api/users/me/offers/incoming").json()["offers"]] == [o2]
    assert {o["_id"] for o in b.get("/api/users/me/offers").json()["offers"]} == {o1, o2}
    # buyer sees nothing incoming; seller has made no offers
    assert b.get("/api/users/me/offers/incoming").json()["offers"] == []
    assert s.get("/api/users/me/offers").json()["offers"] == []


def test_offer_lists_require_auth(anon):
    assert anon.get("/api/users/me/offers").status_code == 401
    assert anon.get("/api/users/me/offers/incoming").status_code == 401


# ---------------- counter-response ----------------

def counter(s, oid, amount=8):
    r = s.put(f"/api/offers/{oid}/respond", params={"action": "counter", "counter_amount": amount})
    assert r.status_code == 200, r.text


def test_counter_accept_creates_sale(admin):
    s, b = bc_seller(), register_user("rcbuyer")
    lst = active_listing(s, admin, starting_bid=50, accepts_best_offer=True)
    oid = make_offer(b, lst, 20)
    counter(s, oid, 35)
    r = b.put(f"/api/offers/{oid}/counter-response", json={"action": "accept"})
    assert r.status_code == 200, r.text
    l = get_listing(lst["_id"])
    assert l["status"] == "sold" and l["sold_price"] == 35 and l["winner_id"] == b.id and l["sold_via"] == "best_offer"
    t = tx_for(b, lst["_id"])
    assert t["amount"] == 35 and t["type"] == "best_offer" and t["status"] == "pending_payment"
    assert any(n["type"] == "offer_accepted" and "35.00" in n["message"]
               for n in s.get("/api/notifications").json()["notifications"])
    assert b.get("/api/users/me/offers").json()["offers"][0]["status"] == "accepted"
    # cannot answer twice
    assert b.put(f"/api/offers/{oid}/counter-response", json={"action": "accept"}).status_code == 400


def test_counter_decline(admin):
    s, b = bc_seller(), register_user("rcdec")
    lst = active_listing(s, admin, accepts_best_offer=True)
    oid = make_offer(b, lst, 5)
    counter(s, oid)
    r = b.put(f"/api/offers/{oid}/counter-response", json={"action": "decline"})
    assert r.status_code == 200
    assert get_listing(lst["_id"])["status"] == "active"
    assert b.get("/api/users/me/offers").json()["offers"][0]["status"] == "declined"
    assert any(n["type"] == "offer_declined" for n in s.get("/api/notifications").json()["notifications"])


def test_counter_response_refusals(admin, anon):
    s, b, other = bc_seller(), register_user("rcref"), register_user("rcref2")
    lst = active_listing(s, admin, accepts_best_offer=True)
    oid = make_offer(b, lst, 5)
    url = f"/api/offers/{oid}/counter-response"
    assert anon.put(url, json={"action": "accept"}).status_code == 401
    # not countered yet
    assert b.put(url, json={"action": "accept"}).status_code == 400
    counter(s, oid)
    assert other.put(url, json={"action": "accept"}).status_code == 403
    assert s.put(url, json={"action": "accept"}).status_code == 403
    assert b.put(url, json={"action": "maybe"}).status_code == 422
    assert b.put("/api/offers/" + "0" * 24 + "/counter-response", json={"action": "accept"}).status_code == 404
    # listing sold elsewhere -> accept refused
    assert s.put(f"/api/offers/{oid}/respond", params={"action": "decline"}).status_code == 200
    assert b.put(url, json={"action": "accept"}).status_code == 400


def test_counter_accept_on_inactive_listing(admin):
    s, b = bc_seller(), register_user("rcina")
    lst = active_listing(s, admin, accepts_best_offer=True)
    oid = make_offer(b, lst, 5)
    counter(s, oid)
    assert admin.put(f"/api/admin/listings/{lst['_id']}", json={"status": "ended"}).status_code == 200
    r = b.put(f"/api/offers/{oid}/counter-response", json={"action": "accept"})
    assert r.status_code == 400


# ---------------- accept offer creates transaction ----------------

def test_respond_accept_creates_transaction_and_declines_others(admin):
    s, b1, b2, b3 = bc_seller(), register_user("rab1"), register_user("rab2"), register_user("rab3")
    lst = active_listing(s, admin, starting_bid=50, accepts_best_offer=True)
    o1, o2, o3 = make_offer(b1, lst, 40), make_offer(b2, lst, 30), make_offer(b3, lst, 20)
    counter(s, o3, 45)
    assert s.put(f"/api/offers/{o1}/respond", params={"action": "accept"}).status_code == 200
    t = tx_for(b1, lst["_id"])
    assert t["amount"] == 40 and t["type"] == "best_offer" and t["status"] == "pending_payment"
    assert t["seller_id"] == s.id and t["buyer_id"] == b1.id
    assert [x for x in s.get("/api/users/me/sales").json()["sales"] if x["listing_id"] == lst["_id"]]
    assert b2.get("/api/users/me/offers").json()["offers"][0]["status"] == "declined"
    assert b3.get("/api/users/me/offers").json()["offers"][0]["status"] == "declined"
    assert any(n["type"] == "offer_declined" for n in b2.get("/api/notifications").json()["notifications"])
    assert s.get("/api/users/me/offers/incoming").json()["offers"] == []
    # a resolved offer cannot be accepted again
    assert s.put(f"/api/offers/{o2}/respond", params={"action": "accept"}).status_code == 400
    # buyer can now check out / leave feedback
    r = b1.post(f"/api/transactions/{t['_id']}/feedback", json={"rating": "positive", "comment": "ok"})
    assert r.status_code == 200, r.text


# ---------------- snipes ----------------

def snipe(b, lst, max_bid=100):
    r = b.post(f"/api/listings/{lst['_id']}/sniper-bid", json={"max_bid": max_bid, "minutes_before_end": 5})
    assert r.status_code == 200, r.text


def test_snipes_list_and_cancel(admin):
    s, b, other = bc_seller(), register_user("rsn"), register_user("rsn2")
    l1, l2 = active_listing(s, admin), active_listing(s, admin)
    snipe(b, l1, 60)
    snipe(b, l2, 70)
    snipes = b.get("/api/users/me/snipes").json()["snipes"]
    assert [x["listing"]["_id"] for x in snipes] == [l2["_id"], l1["_id"]]  # newest first
    assert snipes[0]["max_bid"] == 70 and snipes[0]["status"] == "pending"
    assert other.get("/api/users/me/snipes").json()["snipes"] == []
    sid = snipes[0]["_id"]
    assert other.delete(f"/api/sniper-bids/{sid}").status_code == 404
    assert b.delete(f"/api/sniper-bids/{sid}").status_code == 200
    assert b.get("/api/users/me/snipes").json()["snipes"][0]["status"] == "cancelled"
    assert b.delete(f"/api/sniper-bids/{sid}").status_code == 400
    assert b.delete("/api/sniper-bids/" + "0" * 24).status_code == 404


def test_snipes_require_auth(anon):
    assert anon.get("/api/users/me/snipes").status_code == 401
    assert anon.delete("/api/sniper-bids/abc").status_code == 401


# ---------------- transaction detail / delivery ----------------

def sold_tx(admin, **kw):
    s, b = bc_seller(), register_user("rtx")
    lst = active_listing(s, admin, buy_it_now_price=25, listing_type="auction_bin", **kw)
    assert b.post(f"/api/listings/{lst['_id']}/buy-now").status_code == 200
    return s, b, lst, tx_for(b, lst["_id"])


def test_transaction_detail(admin):
    s, b, lst, t = sold_tx(admin)
    r = b.get(f"/api/transactions/{t['_id']}")
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["_id"] == t["_id"] and d["amount"] == 25 and d["listing"]["_id"] == lst["_id"]
    assert set(d["seller"]) == {"id", "full_name", "city", "seller_rating", "total_ratings"}
    assert d["seller"]["id"] == s.id and d["seller"]["full_name"] == s.name
    assert set(d["buyer"]) == {"id", "full_name", "city"} and d["buyer"]["id"] == b.id
    assert d["my_feedback_left"] is False and d["delivery_method"] is None and d["buyer_note"] is None
    assert "password_hash" not in str(d)
    assert b.post(f"/api/transactions/{t['_id']}/feedback", json={"rating": "positive", "comment": "great"}).status_code == 200
    assert b.get(f"/api/transactions/{t['_id']}").json()["my_feedback_left"] is True
    sd = s.get(f"/api/transactions/{t['_id']}").json()  # seller may read; their own feedback not yet left
    assert sd["my_feedback_left"] is False


def test_transaction_detail_refusals(admin, anon):
    _, b, _, t = sold_tx(admin)
    stranger = register_user("rtxs")
    assert stranger.get(f"/api/transactions/{t['_id']}").status_code == 403
    assert anon.get(f"/api/transactions/{t['_id']}").status_code == 401
    assert b.get("/api/transactions/" + "0" * 24).status_code == 404


def test_delivery(admin):
    s, b, lst, t = sold_tx(admin)
    url = f"/api/transactions/{t['_id']}/delivery"
    r = b.put(url, json={"delivery_method": "cash_pickup", "buyer_note": "  Saturday morning  "})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["_id"] == t["_id"] and d["delivery_method"] == "cash_pickup" and d["buyer_note"] == "Saturday morning"
    assert any(n["type"] == "delivery_chosen" and "Cash on pickup" in n["message"] and "Saturday" in n["message"]
               for n in s.get("/api/notifications").json()["notifications"])
    r = b.put(url, json={"delivery_method": "cash_pickup", "buyer_note": None})
    assert r.json()["delivery_method"] == "cash_pickup" and r.json()["buyer_note"] is None
    assert b.get(f"/api/transactions/{t['_id']}").json()["delivery_method"] == "cash_pickup"
    assert any("Cash on pickup" in n["message"] for n in s.get("/api/notifications").json()["notifications"])


def test_delivery_refusals(admin, anon):
    s, b, _, t = sold_tx(admin)
    url = f"/api/transactions/{t['_id']}/delivery"
    assert anon.put(url, json={"delivery_method": "cash_pickup"}).status_code == 401
    assert s.put(url, json={"delivery_method": "cash_pickup"}).status_code == 403
    assert register_user("rdel").put(url, json={"delivery_method": "cash_pickup"}).status_code == 403
    assert b.put(url, json={"delivery_method": "teleport"}).status_code == 422
    assert b.put(url, json={"delivery_method": "cash_pickup", "buyer_note": "x" * 1001}).status_code == 422
    assert b.put(url, json={"delivery_method": "cash_pickup", "buyer_note": "x" * 1000}).status_code == 200
    assert b.put("/api/transactions/" + "0" * 24 + "/delivery", json={"delivery_method": "cash_pickup"}).status_code == 404


# ---------------- profile ----------------

PREFS = {"outbid", "ending_soon", "won", "offers", "newsletter"}


def test_me_includes_email_prefs(fresh_user):
    me = fresh_user.get("/api/auth/me").json()
    assert me["email_prefs"] == {"outbid": True, "ending_soon": True, "won": True, "offers": True, "newsletter": False}
    assert "password_hash" not in me
    c = new_client()
    r = c.post("/api/auth/login", json={"email": fresh_user.email, "password": PASSWORD})
    assert set(r.json()["email_prefs"]) == PREFS
    c2 = new_client()
    reg = c2.post("/api/auth/register", json={
        "email": f"contract_prefs_{uuid.uuid4().hex[:8]}@example.com", "password": PASSWORD,
        "full_name": "Prefs", "city": "Surrey", "postal_code": "V3T 1A1",
        "age_confirmed": True, "terms_accepted": True})
    assert set(reg.json()["email_prefs"]) == PREFS


def test_update_profile(admin):
    u = register_user("rprof")
    lst = active_listing(u, admin)
    r = u.put("/api/users/me", json={"full_name": "  New Name ", "city": "Victoria", "postal_code": "v8w1a1",
                                     "email_prefs": {"outbid": False, "newsletter": True}})
    assert r.status_code == 200, r.text
    d = r.json()
    assert d["full_name"] == "New Name" and d["city"] == "Victoria" and d["postal_code"] == "V8W 1A1"
    assert d["email_prefs"] == {"outbid": False, "ending_soon": True, "won": True, "offers": True, "newsletter": True}
    assert "password_hash" not in d and d["_id"] == u.id
    assert u.get("/api/auth/me").json()["full_name"] == "New Name"
    l = get_listing(lst["_id"])
    assert l["seller_name"] == "New Name" and l["seller_city"] == "Victoria"
    # partial update leaves the rest alone
    d = u.put("/api/users/me", json={"email_prefs": {"won": False}}).json()
    assert d["full_name"] == "New Name" and d["email_prefs"]["newsletter"] is True and d["email_prefs"]["won"] is False
    assert u.put("/api/users/me", json={}).status_code == 200


def test_update_profile_validation(fresh_user, anon):
    put = lambda body: fresh_user.put("/api/users/me", json=body)
    assert anon.put("/api/users/me", json={"city": "X"}).status_code == 401
    assert put({"full_name": "   "}).status_code == 400
    assert put({"full_name": "x" * 101}).status_code == 400
    assert put({"city": "x" * 81}).status_code == 400
    assert put({"postal_code": "M5V 2T6"}).status_code == 400
    assert put({"postal_code": "V6B1A"}).status_code == 400
    assert put({"postal_code": "VVV 1A1"}).status_code == 400
    assert put({"email_prefs": {"outbid": "maybe"}}).status_code == 422
    assert put({"full_name": "x" * 100, "postal_code": "V6B1A1"}).json()["postal_code"] == "V6B 1A1"


# ---------------- delete account ----------------

def delete_me(actor, password):
    return actor.c.request("DELETE", "/api/users/me", json={"password": password})


def test_delete_account(admin):
    s = bc_seller()
    u = register_user("rdelacc")
    lst = active_listing(s, admin)
    u.post(f"/api/listings/{lst['_id']}/watch")
    u.post("/api/saved-searches", json={"name": "n", "query": "q"})
    snipe(u, lst)
    r = delete_me(u, PASSWORD)
    assert r.status_code == 200 and r.json() == {"message": "Account deleted"}
    assert u.get("/api/auth/me").status_code == 401  # cookies cleared
    assert get_listing(lst["_id"])["watchers_count"] == 0
    # cannot log in with old credentials
    c = new_client()
    assert c.post("/api/auth/login", json={"email": u.email, "password": PASSWORD}).status_code == 401
    # fresh login as the anonymised address fails
    assert c.post("/api/auth/login", json={"email": f"deleted+{u.id}@bidca.invalid", "password": PASSWORD}).status_code in (401, 422)
    # email can be reused
    c2 = new_client()
    assert c2.post("/api/auth/register", json={
        "email": u.email, "password": PASSWORD, "full_name": "Again", "city": "Surrey",
        "postal_code": "V3T 1A1", "age_confirmed": True, "terms_accepted": True}).status_code == 200


def test_delete_account_refusals(admin, anon):
    s = bc_seller()
    assert anon.request("DELETE", "/api/users/me", json={"password": "x"}).status_code == 401
    assert delete_me(s, "wrong-password").status_code == 401
    assert s.get("/api/auth/me").status_code == 200
    lst = active_listing(s, admin)
    r = delete_me(s, PASSWORD)
    assert r.status_code == 400 and "active listings" in r.json()["detail"]
    # highest bidder on an active auction
    b = register_user("rdelbid")
    assert b.post(f"/api/listings/{lst['_id']}/bid", json={"max_bid": 30}).status_code == 200
    r = delete_me(b, PASSWORD)
    assert r.status_code == 400 and "highest bidder" in r.json()["detail"]
    assert b.get("/api/auth/me").status_code == 200
    assert delete_me(admin, "admin123").status_code == 400


# ---------------- contact ----------------

def contact(body, ip=None):
    c = new_client()
    r = c.post("/api/contact", json=body, headers={"X-Forwarded-For": ip or f"10.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250}"})
    c.close()
    return r


def contact_body(**kw):
    b = {"name": "Jo Tester", "email": f"jo_{uuid.uuid4().hex[:8]}@example.com", "topic": "bidding",
         "message": f"Hello, my bid vanished {uuid.uuid4().hex}"}
    b.update(kw)
    return b


def test_contact_sends_email():
    body = contact_body()
    r = contact(body)
    assert r.status_code == 200 and r.json() == {"message": "Thanks — we'll reply within 2 business days."}
    end = time.time() + 5
    found = None
    while time.time() < end and not found:
        found = [m for m in wait_mails(SUPPORT, 1, timeout=0.5) if body["message"] in m["text"]]
    assert found, "support email not captured"
    m = found[0]
    assert m["reply_to"] == body["email"] and "bidding" in m["subject"] and "Jo Tester" in m["subject"]


def test_contact_validation():
    for bad in (
        contact_body(name=""), contact_body(name="x" * 101), contact_body(email="nope"),
        contact_body(topic="spam"), contact_body(message="short"), contact_body(message="x" * 5001),
    ):
        assert contact(bad).status_code == 422, bad
    assert contact(contact_body(message="x" * 5000)).status_code == 200
    assert contact(contact_body(message="x" * 10)).status_code == 200


def test_contact_rate_limit():
    ip = f"172.31.{uuid.uuid4().int % 250}.{uuid.uuid4().int % 250}"
    for _ in range(5):
        assert contact(contact_body(), ip).status_code == 200
    assert contact(contact_body(), ip).status_code == 429
    assert contact(contact_body(), ip + "1").status_code == 200  # other IP unaffected


# ---------------- register password rule ----------------

def test_register_password_min_length():
    c = new_client()
    body = {"email": f"contract_pw_{uuid.uuid4().hex[:8]}@example.com", "password": "short12",
            "full_name": "Pw", "city": "Surrey", "postal_code": "V3T 1A1",
            "age_confirmed": True, "terms_accepted": True}
    r = c.post("/api/auth/register", json=body)
    assert r.status_code == 400 and "8 characters" in r.json()["detail"]
    body["password"] = "12345678"
    assert c.post("/api/auth/register", json=body).status_code == 200
