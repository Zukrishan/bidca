"""Email copies of notifications. Needs the server started with EMAIL_DEV_CAPTURE_DIR (SMTP_HOST unset)."""
import json
import os
import time
from pathlib import Path

from conftest import active_listing, register_user

MAIL_DIR = os.environ.get("EMAIL_DEV_CAPTURE_DIR", "/tmp/claude-1000/s/621042197685/scratchpad/mail")


def mails_for(email, wait=4.0, expect=1):
    deadline = time.time() + wait
    while True:
        out = []
        d = Path(MAIL_DIR)
        for f in sorted(d.glob("*.json")) if d.exists() else []:
            try:
                m = json.loads(f.read_text())
            except ValueError:
                continue
            if m["to"].lower() == email.lower() and not m["subject"].startswith("Confirm your BidCa email"):  # sign-up confirmation mail is tested in test_spec_auth
                out.append(m)
        if len(out) >= expect or time.time() > deadline:
            return out
        time.sleep(0.2)


def bid(actor, listing_id, amount):
    r = actor.post(f"/api/listings/{listing_id}/bid", json={"max_bid": amount})
    assert r.status_code == 200, r.text


def test_outbid_sends_branded_email(seller, admin):
    b1, b2 = register_user("mb1"), register_user("mb2")
    lst = active_listing(seller, admin, starting_bid=10)
    bid(b1, lst["_id"], 30)
    bid(b2, lst["_id"], 90)
    mails = mails_for(b1.email)
    assert len(mails) == 1
    m = mails[0]
    assert m["subject"] == "You've been outbid | BidCa"
    assert f"/auctions/{lst['_id']}" in m["text"] and "Bid again" in m["html"]
    assert "<script" not in m["html"]


def test_email_prefs_off_means_no_email(seller, admin):
    b1, b2 = register_user("mq1"), register_user("mq2")
    r = b1.put("/api/users/me", json={"email_prefs": {"outbid": False}})
    assert r.status_code == 200, r.text
    lst = active_listing(seller, admin, starting_bid=10)
    bid(b1, lst["_id"], 30)
    bid(b2, lst["_id"], 90)
    assert b1.get("/api/notifications").json()["unread_count"] == 1  # still notified in the app
    assert mails_for(b1.email, wait=2.0) == []


def test_listing_title_is_escaped_in_email(seller, admin):
    b1, b2 = register_user("me1"), register_user("me2")
    lst = active_listing(seller, admin, starting_bid=10, title="Lamp <b>bold</b> & co")
    bid(b1, lst["_id"], 30)
    bid(b2, lst["_id"], 90)
    html = mails_for(b1.email)[0]["html"]
    assert "<b>bold</b>" not in html and "&lt;b&gt;bold&lt;/b&gt; &amp; co" in html
