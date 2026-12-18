"""Seller edit / end-early endpoints."""
from conftest import active_listing, create_listing, register_user, new_client


def test_owner_edit_pending(seller):
    lst = create_listing(seller)
    r = seller.put(f"/api/listings/{lst['_id']}", json={"description": "New desc", "exchange_methods": ["etransfer", "meet_public"]})
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["description"] == "New desc" and b["exchange_methods"] == ["etransfer", "meet_public"]
    assert b["status"] == "pending" and b["requires_reapproval"] is False


def test_edit_start_bid_updates_current(seller):
    lst = create_listing(seller)
    r = seller.put(f"/api/listings/{lst['_id']}", json={"starting_bid": 50})
    assert r.status_code == 200, r.text
    assert r.json()["current_bid"] == 50 and r.json()["bid_increment"] == 5


def test_non_owner_403(seller, buyer1):
    lst = create_listing(seller)
    r = buyer1.put(f"/api/listings/{lst['_id']}", json={"description": "x"})
    assert r.status_code == 403 and r.json()["detail"] == "Not your listing"
    assert buyer1.post(f"/api/listings/{lst['_id']}/end").status_code == 403


def test_admin_can_edit(seller, admin):
    lst = create_listing(seller)
    r = admin.put(f"/api/listings/{lst['_id']}", json={"description": "by admin"})
    assert r.status_code == 200 and r.json()["description"] == "by admin"


def test_unknown_id_404(seller):
    assert seller.put("/api/listings/not-a-real-id", json={"title": "x"}).status_code == 404
    assert seller.post("/api/listings/not-a-real-id/end").status_code == 404


def test_pricing_locked_after_bid(seller, admin, buyer1):
    lst = active_listing(seller, admin)
    assert buyer1.post(f"/api/listings/{lst['_id']}/bid", json={"max_bid": 20}).status_code == 200
    r = seller.put(f"/api/listings/{lst['_id']}", json={"starting_bid": 5})
    assert r.status_code == 400
    assert r.json()["detail"] == "Pricing and format can't change once bids exist"
    r = seller.put(f"/api/listings/{lst['_id']}", json={"description": "still editable", "starting_bid": 10})
    assert r.status_code == 200, r.text
    assert r.json()["description"] == "still editable"


def test_reserve_below_start_400(seller):
    lst = create_listing(seller)
    r = seller.put(f"/api/listings/{lst['_id']}", json={"reserve_price": 5})
    assert r.status_code == 400


def test_active_title_edit_requires_reapproval(seller, admin):
    lst = active_listing(seller, admin)
    r = seller.put(f"/api/listings/{lst['_id']}", json={"title": "Brand new title"})
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "pending" and r.json()["requires_reapproval"] is True


def test_sold_listing_not_editable(seller, admin):
    lst = active_listing(seller, admin)
    assert admin.put(f"/api/admin/listings/{lst['_id']}", json={"status": "sold"}).status_code == 200
    r = seller.put(f"/api/listings/{lst['_id']}", json={"description": "x"})
    assert r.status_code == 400 and r.json()["detail"] == "This listing can no longer be edited"


def test_end_early_no_bids(seller, admin):
    lst = active_listing(seller, admin)
    r = seller.post(f"/api/listings/{lst['_id']}/end")
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "unsold"


def test_end_early_with_bids_400(seller, admin, buyer1):
    lst = active_listing(seller, admin)
    assert buyer1.post(f"/api/listings/{lst['_id']}/bid", json={"max_bid": 20}).status_code == 200
    r = seller.post(f"/api/listings/{lst['_id']}/end")
    assert r.status_code == 400
    assert r.json()["detail"] == "Listings with bids can't be ended early"


def test_fixed_price_edit_price(seller):
    lst = create_listing(seller, listing_type="fixed_price", starting_bid=80, buy_it_now_price=80)
    r = seller.put(f"/api/listings/{lst['_id']}", json={"starting_bid": 95, "buy_it_now_price": 95})
    assert r.status_code == 200, r.text
    assert r.json()["buy_it_now_price"] == 95 and r.json()["current_bid"] == 95
