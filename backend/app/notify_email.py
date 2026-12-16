"""Email copies of in-app notifications, sent according to each user's email_prefs.

create_notification() calls queue_notification_email(); the email goes out in a background task so a
bid or offer request never waits on SMTP. Never raises.
"""
import asyncio
from typing import Optional

from app.config import logger
from app.email import send_email
from app.email_templates import render_email, site_url
from app.models import User
from app.pg import session_scope

# type -> (email_prefs key or None for always-send account email, subject, cta label, cta path)
# cta path may contain {listing}; it falls back to the dashboard path when there is no listing id.
EMAILS = {
    "outbid":          ("outbid", "You've been outbid", "Bid again", "/auctions/{listing}"),
    "auction_won":     ("won", "You won the auction", "Arrange pickup or shipping", "/dashboard"),
    "offer_accepted":  ("won", "Your offer was accepted", "See your purchases", "/dashboard"),
    "offer_declined":  ("won", "Your offer was declined", "View the listing", "/auctions/{listing}"),
    "counter_offer":   ("won", "You have a counter offer", "Answer the counter offer", "/dashboard"),
    "new_offer":       ("offers", "New offer on your listing", "Review the offer", "/seller"),
    "item_sold":       ("offers", "Your item sold", "Open your seller dashboard", "/seller"),
    "item_unsold":     ("offers", "Your auction ended without a sale", "Relist it", "/seller"),
    "delivery_chosen": ("offers", "The buyer chose how to get the item", "See the order", "/seller"),
    "verification":    (None, "Your BidCa verification", "Open verification", "/verification"),
    "listing_status":  (None, "An update on your listing", "Open your seller dashboard", "/seller"),
}

_tasks: set = set()


def queue_notification_email(user_id: str, type: str, message: str, listing_id: Optional[str]) -> None:
    if type not in EMAILS:
        return
    try:
        task = asyncio.get_running_loop().create_task(_send(user_id, type, message, listing_id))
    except RuntimeError:
        return
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)


async def _send(user_id: str, type: str, message: str, listing_id: Optional[str]) -> None:
    try:
        pref, subject, cta_label, cta_path = EMAILS[type]
        async with session_scope() as session:
            user = await session.get(User, user_id)
            if user is None or user.deleted_at is not None or user.is_banned:
                return
            email, name, prefs = user.email, user.full_name, dict(user.email_prefs or {})
        if pref is not None and prefs.get(pref, True) is False:
            return
        path = cta_path.format(listing=listing_id) if listing_id or "{listing}" not in cta_path else "/dashboard"
        first = (name or "").split(" ")[0]
        text, html = render_email(
            subject,
            [f"Hi {first}," if first else "Hi,", message],
            cta_label,
            site_url(path),
            footnote="You get this email because of your BidCa notification settings."
            if pref else None,
        )
        await send_email(email, f"{subject} | BidCa", text, html)
    except Exception as e:
        logger.error("notification email failed for %s (%s): %s", user_id, type, e)
