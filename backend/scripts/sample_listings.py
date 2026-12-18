"""Sample listings for a preview site, so pages are not empty before real sellers arrive.

    python -m scripts.sample_listings add PHOTO_DIR    # create sample sellers, bidders and listings
    python -m scripts.sample_listings remove           # delete every sample user, listing and photo

Run from backend/ (or /app in the API container) against a running API. Needs:
  BASE_URL (default http://localhost:8001), DATABASE_URL, ADMIN_EMAIL, ADMIN_PASSWORD, UPLOAD_DIR (for photo clean-up).
Everything goes through the public API (upload, create, admin approve, bid), so the normal rules apply.
The database is used only to mark sample accounts as email-confirmed and to remove them again.
Sample accounts use the addresses in SAMPLE_EMAILS; each description starts with SAMPLE_NOTE.
"""
import asyncio
import os
import secrets
import sys
from pathlib import Path

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

BASE_URL = os.environ.get("BASE_URL", "http://localhost:8001").rstrip("/")
SAMPLE_NOTE = "Sample listing to preview BidCa. This is not a real item for sale."

SELLERS = [
    dict(key="s1", email="sample.seller1@bidca.ca", display_name="Sample seller - Victoria", city="Victoria", postal_code="V8W 1P6"),
    dict(key="s2", email="sample.seller2@bidca.ca", display_name="Sample seller - Vancouver", city="Vancouver", postal_code="V6B 1A1"),
    dict(key="s3", email="sample.seller3@bidca.ca", display_name="Sample seller - Kelowna", city="Kelowna", postal_code="V1Y 1A1"),
]
BIDDERS = [
    dict(key="b1", email="sample.bidder1@bidca.ca", display_name="Sample bidder 1", city="Surrey", postal_code="V3T 1A1"),
    dict(key="b2", email="sample.bidder2@bidca.ca", display_name="Sample bidder 2", city="Burnaby", postal_code="V5H 1A1"),
    dict(key="b3", email="sample.bidder3@bidca.ca", display_name="Sample bidder 3", city="Kamloops", postal_code="V2C 1A1"),
]
SAMPLE_EMAILS = [u["email"] for u in SELLERS + BIDDERS]

# photo: file name in PHOTO_DIR. bids: max bids placed in turn by b1, b2, b3, b1, ...
ITEMS = [
    dict(photo="item-camera.jpg", seller="s1", title="35mm film camera with 50mm lens",
         category="Electronics", subcategory="Cameras", condition="good", starting_bid=120, duration_days=3,
         bids=[130, 150, 175, 190, 210],
         text="Shutter fires at all speeds and the light meter works. Light wear on the top plate. Comes with the lens cap and strap."),
    dict(photo="item-bike.jpg", seller="s2", title="White city bike, 56 cm frame",
         category="Sports & Outdoors", subcategory="Cycling", condition="good", starting_bid=300, buy_it_now_price=650,
         listing_type="auction_bin", duration_days=5, attributes={"size": "56 cm"}, bids=[320, 360],
         text="Rides smoothly, new tubes and brake pads this spring. Fits riders about 5'9\" to 6'0\"."),
    dict(photo="item-guitar.jpg", seller="s3", title="Dreadnought acoustic guitar",
         category="Musical Instruments", subcategory="Guitars", condition="like_new", starting_bid=90, duration_days=1,
         bids=[95, 110, 125, 140],
         text="Barely played, no cracks or buzzing. Fresh strings."),
    dict(photo="item-watch.jpg", seller="s1", title="Stainless steel dive watch",
         category="Jewelry & Watches", subcategory="Vintage", condition="good", starting_bid=80, duration_days=3,
         attributes={"material": "Stainless steel"}, bids=[85, 100, 115],
         text="Keeps good time. Small scuffs on the bracelet. Fits a 7 inch wrist, extra links included."),
    dict(photo="item-chair.jpg", seller="s1", title="Wood-frame lounge armchair", listing_type="fixed_price",
         category="Home & Garden", subcategory="Furniture", condition="good", buy_it_now_price=275, duration_days=10,
         text="Solid frame, clean upholstery, no pets or smoke. Pick up in James Bay."),
    dict(photo="item-drill.jpg", seller="s3", title="Cordless drill with two batteries and charger",
         category="Tools & Equipment", subcategory="Power Tools", condition="good", starting_bid=60, duration_days=5,
         attributes={"brand": "DeWalt", "model": "DCD771"}, bids=[65, 75],
         text="Both batteries hold a full charge. Used for one home renovation."),
    dict(photo="item-vinyl.jpg", seller="s2", title="Turntable with 40 vinyl records",
         category="Books & Media", subcategory="Music", condition="good", starting_bid=50, duration_days=7, bids=[55],
         text="Belt-drive turntable in good working order, plus 40 records in sleeves. Full list on request."),
    dict(photo="item-sneakers.jpg", seller="s2", title="White canvas high-top sneakers, size 10", listing_type="fixed_price",
         category="Fashion", subcategory="Shoes", condition="like_new", buy_it_now_price=110, duration_days=10,
         attributes={"brand": "Converse", "size": "10"},
         text="Worn twice indoors, still have the box."),
    dict(photo="item-toy.jpg", seller="s3", title="Box of 25 die-cast toy cars",
         category="Toys & Games", subcategory=None, condition="good", starting_bid=40, duration_days=3, bids=[45, 50, 60],
         text="Mixed makes and sizes, all wheels roll. From a smoke-free home."),
    dict(photo="item-painting.jpg", seller="s1", title="Set of 14 framed art prints",
         category="Collectibles & Art", subcategory="Art", condition="like_new", starting_bid=150, duration_days=10, bids=[160],
         text="Mixed sizes, all frames have hanging hardware. Great for a gallery wall."),
    dict(photo="item-outdoor.jpg", seller="s3", title="Two-person dome tent",
         category="Sports & Outdoors", subcategory="Camping", condition="good", starting_bid=120, duration_days=7,
         attributes={"size": "2 person"}, bids=[130, 145],
         text="Used on three summer trips. Poles, pegs and fly all included. Dry and clean."),
    dict(photo="item-electronics.jpg", seller="s2", title="Laptop with wireless game controller",
         category="Electronics", subcategory="Computers", condition="good", starting_bid=150, buy_it_now_price=320,
         listing_type="auction_bin", duration_days=5, attributes={},
         bids=[160, 180, 200], text="Battery holds about 5 hours. Factory reset. Controller pairs over Bluetooth."),
]


def die(msg):
    sys.exit(f"error: {msg}")


def check(r: httpx.Response, what: str):
    if r.status_code >= 400:
        die(f"{what}: HTTP {r.status_code} {r.text[:300]}")
    return r.json() if r.content else {}


def _engine():
    # One short-lived engine per call: each asyncio.run() has its own event loop, so a shared pool would break.
    return create_async_engine(os.environ["DATABASE_URL"], poolclass=NullPool)


async def db(sql: str, **params):
    engine = _engine()
    try:
        async with engine.begin() as conn:
            res = await conn.execute(text(sql), params)
            return res.fetchall() if res.returns_rows else None
    finally:
        await engine.dispose()


def client() -> httpx.Client:
    return httpx.Client(base_url=BASE_URL, timeout=30)


def use_token(c: httpx.Client, r: httpx.Response):
    # Cookies are Secure on https sites, so a client talking plain http inside the container would drop them.
    token = r.cookies.get("access_token")
    if not token:
        die("no access token in the login response")
    c.headers["Authorization"] = f"Bearer {token}"


def login(email: str, password: str) -> httpx.Client:
    c = client()
    r = c.post("/api/auth/login", json={"email": email, "password": password})
    check(r, f"login {email}")
    use_token(c, r)
    return c


def make_user(u: dict) -> httpx.Client:
    password = secrets.token_urlsafe(18)  # never reused: removal goes through the database
    c = client()
    r = c.post("/api/auth/register", json=dict(
        email=u["email"], password=password, full_name="Sample Account", city=u["city"],
        postal_code=u["postal_code"], province="British Columbia", age_confirmed=True, terms_accepted=True,
    ))
    check(r, f"register {u['email']}")
    use_token(c, r)
    asyncio.run(db(
        "UPDATE users SET email_verified = true, email_verified_at = now(), onboarding_completed_at = now() WHERE email = :e",
        e=u["email"]))
    check(c.put("/api/users/me", json={"display_name": u["display_name"]}), f"profile {u['email']}")
    return c


def add(photo_dir: Path):
    missing = [i["photo"] for i in ITEMS if not (photo_dir / i["photo"]).is_file()]
    if missing:
        die(f"missing photos in {photo_dir}: {', '.join(missing)}")
    existing = asyncio.run(db("SELECT email FROM users WHERE email = ANY(:e)", e=SAMPLE_EMAILS))
    if existing:
        die("sample accounts already exist; run `remove` first")
    admin = login(os.environ["ADMIN_EMAIL"], os.environ["ADMIN_PASSWORD"])
    users = {u["key"]: make_user(u) for u in SELLERS + BIDDERS}
    bidders = [users["b1"], users["b2"], users["b3"]]

    for item in ITEMS:
        seller = users[item["seller"]]
        city = next(s["city"] for s in SELLERS if s["key"] == item["seller"])
        with open(photo_dir / item["photo"], "rb") as f:
            url = check(seller.post("/api/uploads", files={"file": (item["photo"], f, "image/jpeg")}), "upload")["url"]
        body = dict(
            title=item["title"], category=item["category"], subcategory=item["subcategory"],
            description=f"{SAMPLE_NOTE}\n\n{item['text']}", city=city, province="British Columbia",
            starting_bid=item.get("starting_bid") or item.get("buy_it_now_price"),
            buy_it_now_price=item.get("buy_it_now_price"), duration_days=item["duration_days"], images=[url],
            condition=item["condition"], listing_type=item.get("listing_type", "auction"),
            exchange_methods=["cash_pickup", "etransfer", "meet_public"], attributes=item.get("attributes", {}),
        )
        listing = check(seller.post("/api/listings", json=body), f"create {item['title']}")
        check(admin.put(f"/api/admin/listings/{listing['_id']}", json={"status": "active"}), "approve")
        for n, amount in enumerate(item.get("bids", [])):
            check(bidders[n % 3].post(f"/api/listings/{listing['_id']}/bid", json={"max_bid": amount}), f"bid {amount}")
        print(f"added  {item['title']}  ({len(item.get('bids', []))} bids)")


def remove():
    rows = asyncio.run(db("SELECT id FROM users WHERE email = ANY(:e)", e=SAMPLE_EMAILS))
    ids = [r[0] for r in rows]
    if not ids:
        print("no sample accounts found")
        return
    images = asyncio.run(db("SELECT images FROM listings WHERE seller_id = ANY(:i)", i=ids))

    async def wipe():
        engine = _engine()
        async with engine.begin() as conn:
            for sql in (
                "DELETE FROM feedback WHERE from_user_id = ANY(:i) OR to_user_id = ANY(:i)",
                "DELETE FROM transactions WHERE seller_id = ANY(:i) OR buyer_id = ANY(:i)",
                "DELETE FROM listings WHERE seller_id = ANY(:i)",  # cascades to bids, offers, watchlist on them
                "DELETE FROM bids WHERE bidder_id = ANY(:i)",
                "DELETE FROM offers WHERE buyer_id = ANY(:i)",
                "DELETE FROM users WHERE id = ANY(:i)",
            ):
                await conn.execute(text(sql), {"i": ids})
        await engine.dispose()
    asyncio.run(wipe())

    upload_dir = Path(os.environ.get("UPLOAD_DIR", "uploads"))
    removed = 0
    for (urls,) in images:
        for url in urls or []:
            if url.startswith("/uploads/listings/"):
                p = upload_dir / "public" / "listings" / url.rsplit("/", 1)[1]
                if p.is_file():
                    p.unlink()
                    removed += 1
    print(f"removed {len(ids)} sample accounts, their listings and {removed} photos")


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "remove":
        remove()
    elif len(sys.argv) == 3 and sys.argv[1] == "add":
        add(Path(sys.argv[2]))
    else:
        die(__doc__)
