"""Outgoing email. SMTP when SMTP_HOST is set; otherwise dev mode (log, optional JSON capture). Never raises."""
import asyncio
import json
import os
import smtplib
import ssl
import time
import uuid
from email.message import EmailMessage
from pathlib import Path
from typing import Optional

from app.config import logger


def _send_smtp(msg: EmailMessage) -> None:
    host = os.environ["SMTP_HOST"]
    port = int(os.environ.get("SMTP_PORT", "587"))
    user = os.environ.get("SMTP_USER")
    password = os.environ.get("SMTP_PASSWORD")
    starttls = os.environ.get("SMTP_STARTTLS", "true").lower() not in ("0", "false", "no")
    with smtplib.SMTP(host, port, timeout=20) as smtp:
        if starttls:
            smtp.starttls(context=ssl.create_default_context())
        if user:
            smtp.login(user, password or "")
        smtp.send_message(msg)


async def send_email(to: str, subject: str, text: str, html: Optional[str] = None,
                     reply_to: Optional[str] = None) -> None:
    try:
        if os.environ.get("SMTP_HOST"):
            msg = EmailMessage()
            msg["From"] = os.environ.get("SMTP_FROM") or os.environ.get("SMTP_USER") or "no-reply@bidca.ca"
            msg["To"] = to
            msg["Subject"] = subject
            if reply_to:
                msg["Reply-To"] = reply_to
            msg.set_content(text)
            if html:
                msg.add_alternative(html, subtype="html")
            await asyncio.to_thread(_send_smtp, msg)
            logger.info("Email sent to %s: %s", to, subject)
            return
        logger.info("[dev email] to=%s subject=%s\n%s", to, subject, text)
        capture = os.environ.get("EMAIL_DEV_CAPTURE_DIR")
        if capture:
            d = Path(capture)
            d.mkdir(parents=True, exist_ok=True)
            path = d / f"{time.time_ns()}_{uuid.uuid4().hex[:6]}.json"
            path.write_text(json.dumps({"to": to, "subject": subject, "text": text, "html": html, "reply_to": reply_to}))
    except Exception as e:
        logger.error("Failed to send email to %s: %s", to, e)
