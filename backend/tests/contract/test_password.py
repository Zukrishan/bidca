"""Password reset / change contract tests.

Needs the server started with EMAIL_DEV_CAPTURE_DIR (and SMTP_HOST unset); tests read DB via DATABASE_URL
only to expire a token. Set EMAIL_DEV_CAPTURE_DIR in the test env to the same directory.
"""
import json
import os
import re
import time
import uuid
from pathlib import Path

import pytest

from conftest import PASSWORD, new_client, register_user

MAIL_DIR = os.environ.get("EMAIL_DEV_CAPTURE_DIR", "/tmp/claude-1000/s/621042197685/scratchpad/mail")
GENERIC = "If that email is registered, a reset link has been sent."


def mails_for(email):
    d = Path(MAIL_DIR)
    out = []
    for f in sorted(d.glob("*.json")) if d.exists() else []:
        try:
            m = json.loads(f.read_text())
        except ValueError:
            continue
        if m["to"].lower() == email.lower() and not m["subject"].startswith("Confirm your BidCa email"):  # sign-up confirmation mail is tested in test_spec_auth
            out.append(m)
    return out


def wait_mails(email, n, timeout=5):
    end = time.time() + timeout
    while time.time() < end:
        m = mails_for(email)
        if len(m) >= n:
            return m
        time.sleep(0.1)
    return mails_for(email)


def token_from(mail):
    return re.search(r"token=([\w-]+)", mail["text"]).group(1)


def forgot(email):
    c = new_client()
    r = c.post("/api/auth/forgot-password", json={"email": email})
    c.close()
    return r


def reset(token, pw):
    c = new_client()
    r = c.post("/api/auth/reset-password", json={"token": token, "new_password": pw})
    c.close()
    return r


def login(email, pw):
    c = new_client()
    r = c.post("/api/auth/login", json={"email": email, "password": pw})
    c.close()
    return r


def test_forgot_unknown_email_same_response():
    email = f"nobody_{uuid.uuid4().hex[:10]}@example.com"
    r = forgot(email)
    assert r.status_code == 200
    assert r.json() == {"message": GENERIC}
    time.sleep(0.5)
    assert mails_for(email) == []


def test_reset_flow_and_single_use():
    u = register_user("pwreset")
    r = forgot(u.email)
    assert r.status_code == 200 and r.json() == {"message": GENERIC}
    mails = wait_mails(u.email, 1)
    assert len(mails) == 1
    assert "/reset-password?token=" in mails[0]["text"]
    token = token_from(mails[0])
    new_pw = "Brand-New-Pass-456"
    r = reset(token, new_pw)
    assert r.status_code == 200, r.text
    assert r.json() == {"message": "Password has been reset"}
    assert "access_token" not in r.cookies
    assert login(u.email, new_pw).status_code == 200
    assert login(u.email, PASSWORD).status_code == 401
    r = reset(token, "Another-Pass-789")
    assert r.status_code == 400
    assert r.json() == {"detail": "Invalid or expired reset link"}


def test_reset_unknown_token():
    r = reset("not-a-real-token", "Whatever-Pass-123")
    assert r.status_code == 400
    assert r.json() == {"detail": "Invalid or expired reset link"}


def test_reset_expired_token():
    import asyncio
    import asyncpg
    u = register_user("pwexp")
    forgot(u.email)
    token = token_from(wait_mails(u.email, 1)[0])
    url = os.environ["DATABASE_URL"].replace("+asyncpg", "")

    async def expire():
        conn = await asyncpg.connect(url)
        try:
            await conn.execute(
                "UPDATE password_reset_tokens SET expires_at = now() - interval '1 minute' WHERE user_id = $1", u.id
            )
        finally:
            await conn.close()

    asyncio.run(expire())
    r = reset(token, "Expired-Pass-123")
    assert r.status_code == 400
    assert r.json() == {"detail": "Invalid or expired reset link"}
    assert login(u.email, PASSWORD).status_code == 200


def test_reset_weak_password():
    u = register_user("pwweak")
    forgot(u.email)
    token = token_from(wait_mails(u.email, 1)[0])
    r = reset(token, "short")
    assert r.status_code == 400
    assert "at least 8" in r.json()["detail"]
    # token still usable after a rejected password
    assert reset(token, "Strong-Enough-123").status_code == 200


def test_newer_token_invalidates_older():
    u = register_user("pwold")
    forgot(u.email)
    forgot(u.email)
    mails = wait_mails(u.email, 2)
    assert len(mails) == 2
    assert reset(token_from(mails[0]), "Older-Token-Pass-1").status_code == 400
    assert reset(token_from(mails[1]), "Newer-Token-Pass-1").status_code == 200


def test_forgot_rate_limit_three_per_hour():
    u = register_user("pwrate")
    for _ in range(4):
        r = forgot(u.email)
        assert r.status_code == 200 and r.json() == {"message": GENERIC}
    time.sleep(1)
    assert len(wait_mails(u.email, 3)) == 3


def test_change_password():
    u = register_user("pwchange")
    r = u.post("/api/auth/change-password", json={"current_password": "wrong-pass-1", "new_password": "Changed-Pass-123"})
    assert r.status_code == 400
    assert r.json() == {"detail": "Current password is incorrect"}
    r = u.post("/api/auth/change-password", json={"current_password": PASSWORD, "new_password": "short"})
    assert r.status_code == 400
    r = u.post("/api/auth/change-password", json={"current_password": PASSWORD, "new_password": "Changed-Pass-123"})
    assert r.status_code == 200
    assert r.json() == {"message": "Password updated"}
    assert login(u.email, "Changed-Pass-123").status_code == 200
    assert login(u.email, PASSWORD).status_code == 401


def test_change_password_requires_login(anon):
    r = anon.post("/api/auth/change-password", json={"current_password": "x", "new_password": "Changed-Pass-123"})
    assert r.status_code == 401
