"""Reputation: ratings summary, the Verified / ID checked badges and the auto-awarded tiers.

Every rule that the client may change lives in this file (the constants and the two small
`is_verified` / `is_id_checked` functions). Nothing here is ever toggled by hand: the numbers are
computed from the `transactions` and `feedback` tables.

Stored rating values stay `positive` / `neutral` / `negative`; people see them as
green "Completed", yellow "Disputed" and red "Didn't complete".
"""
from typing import Iterable

from sqlalchemy import select, func, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User, Listing, Transaction, Feedback

# ---- rules (spec section 5) ----
VERIFIED_MIN_COMPLETED = 2          # "Verified" = this many completed transactions, buyer or seller
TOP_SELLER_MIN_SALES = 10           # completed sales
TOP_SELLER_MIN_GREEN_PCT = 95.0     # % green among ratings received as a seller
POWER_BIDDER_MIN_PURCHASES = 10     # completed purchases
POWER_BIDDER_MIN_GREEN_PCT = 95.0   # % green among ratings received as a buyer

TIER_TOP_SELLER = "top_seller"
TIER_POWER_BIDDER = "power_bidder"

RATING_COLOUR = {"positive": "green", "neutral": "yellow", "negative": "red"}
RATING_LABEL = {"positive": "Completed", "neutral": "Disputed", "negative": "Didn't complete"}


def is_verified(completed_transactions: int) -> bool:
    """The Verified badge. Earned, never set by hand."""
    return completed_transactions >= VERIFIED_MIN_COMPLETED


def is_id_checked(verification_badge: bool) -> bool:
    """Shown separately as "ID checked". Does not count towards Verified (client has not decided)."""
    return bool(verification_badge)


def green_pct(green: int, total: int):
    return round(green * 100.0 / total, 1) if total else None


def _tiers(sales: int, purchases: int, seller_counts: dict, buyer_counts: dict) -> list:
    tiers = []
    s_total = sum(seller_counts.values())
    b_total = sum(buyer_counts.values())
    if sales >= TOP_SELLER_MIN_SALES and s_total and green_pct(seller_counts["green"], s_total) >= TOP_SELLER_MIN_GREEN_PCT:
        tiers.append(TIER_TOP_SELLER)
    if purchases >= POWER_BIDDER_MIN_PURCHASES and b_total and green_pct(buyer_counts["green"], b_total) >= POWER_BIDDER_MIN_GREEN_PCT:
        tiers.append(TIER_POWER_BIDDER)
    return tiers


async def reputations(session: AsyncSession, user_ids: Iterable[str]) -> dict:
    """Reputation for several users with four grouped queries (no per-user loop)."""
    ids = list(dict.fromkeys(user_ids))
    if not ids:
        return {}
    sales = dict((await session.execute(
        select(Transaction.seller_id, func.count()).where(Transaction.status == "completed", Transaction.seller_id.in_(ids))
        .group_by(Transaction.seller_id))).all())
    purchases = dict((await session.execute(
        select(Transaction.buyer_id, func.count()).where(Transaction.status == "completed", Transaction.buyer_id.in_(ids))
        .group_by(Transaction.buyer_id))).all())
    rated = (await session.execute(
        select(Feedback.to_user_id, Feedback.feedback_type, Feedback.rating, func.count())
        .where(Feedback.to_user_id.in_(ids)).group_by(Feedback.to_user_id, Feedback.feedback_type, Feedback.rating))).all()
    badge = dict((await session.execute(select(User.id, User.verification_badge).where(User.id.in_(ids)))).all())

    zero = lambda: {"green": 0, "yellow": 0, "red": 0}  # noqa: E731
    as_seller = {i: zero() for i in ids}
    as_buyer = {i: zero() for i in ids}
    for uid, ftype, rating, n in rated:
        colour = RATING_COLOUR.get(rating)
        if not colour:
            continue
        # a rating received from a buyer is a seller rating, and the other way round
        (as_seller if ftype == "buyer_to_seller" else as_buyer)[uid][colour] += n

    out = {}
    for i in ids:
        s, b = as_seller[i], as_buyer[i]
        n_sales, n_purchases = sales.get(i, 0), purchases.get(i, 0)
        green, yellow, red = (s[k] + b[k] for k in ("green", "yellow", "red"))
        total = green + yellow + red
        completed = n_sales + n_purchases
        out[i] = {
            "completed_transactions": completed,
            "completed_sales": n_sales,
            "completed_purchases": n_purchases,
            "green": green, "yellow": yellow, "red": red,
            "total_ratings": total,
            "green_percentage": green_pct(green, total),
            "verified": is_verified(completed),
            "id_checked": is_id_checked(badge.get(i, False)),
            "tiers": _tiers(n_sales, n_purchases, s, b),
        }
    return out


async def reputation(session: AsyncSession, user_id: str) -> dict:
    return (await reputations(session, [user_id]))[user_id]


async def refresh_seller_snapshot(session: AsyncSession, user_ids: Iterable[str]) -> None:
    """Keep `listings.seller_verified` equal to the computed Verified badge for these sellers.
    Called whenever a transaction outcome changes. Only rows that differ are written."""
    for uid, rep in (await reputations(session, user_ids)).items():
        await session.execute(
            update(Listing).where(Listing.seller_id == uid, Listing.seller_verified.is_(not rep["verified"]))
            .values(seller_verified=rep["verified"]))
