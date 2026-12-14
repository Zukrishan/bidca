"""Background auction lifecycle jobs: execute due sniper bids, then close expired auctions.

Safe with multiple workers: rows are claimed with FOR UPDATE SKIP LOCKED, one transaction
per listing / sniper; notifications and socket emits happen after commit.
"""
import asyncio
import os
from datetime import datetime, timezone

from sqlalchemy import select, update

from app.config import logger
from app.pg import SessionLocal
from app.models import Listing, SniperBid, Transaction, User
from app.realtime import broadcast_auction_end, create_notification
from app.routers.bidding import BidError, _money, apply_bid, publish_bid_result

BATCH_SIZE = 50


def _now():
    return datetime.now(timezone.utc)


# ---------------- closing expired auctions ----------------

async def _close_one(session, listing):
    """Close a locked listing. Returns the post-commit actions, or None."""
    has_bids = (listing.bid_count or 0) > 0 and listing.highest_bidder_id
    reserve_ok = not listing.reserve_price or listing.reserve_met
    seller_id = str(listing.seller_id)
    title = listing.title

    if has_bids and reserve_ok:
        buyer_id = str(listing.highest_bidder_id)
        price = _money(listing.current_bid)
        listing.status = "sold"
        listing.winner_id = buyer_id
        listing.sold_price = price
        listing.sold_via = "auction"
        session.add(Transaction(
            listing_id=listing.id, seller_id=seller_id, buyer_id=buyer_id,
            amount=price, type="auction", status="pending_payment",
        ))
        await session.execute(
            update(User).where(User.id == buyer_id)
            .values(total_purchases=User.total_purchases + 1, auctions_won=User.auctions_won + 1))
        await session.execute(
            update(User).where(User.id == seller_id)
            .values(total_sales=User.total_sales + 1, total_sales_amount=User.total_sales_amount + price))
        p = float(price)
        return [
            (seller_id, "item_sold", f"Your item '{title}' was sold at auction for ${p:.2f}!"),
            (buyer_id, "auction_won", f"You won the auction for '{title}' at ${p:.2f}!"),
        ], {"listing_id": listing.id, "sold_via": "auction", "price": p}

    listing.status = "unsold"
    reason = "reserve price not met" if has_bids else "no bids"
    return [
        (seller_id, "item_unsold", f"Your auction '{title}' ended without a sale ({reason})."),
    ], {"listing_id": listing.id, "sold_via": None, "price": None, "status": "unsold"}


async def close_expired_auctions() -> int:
    closed = 0
    while True:
        async with SessionLocal() as session:
            ids = (await session.execute(
                select(Listing.id)
                .where(Listing.status == "active", Listing.end_time <= _now())
                .limit(BATCH_SIZE)
            )).scalars().all()
        if not ids:
            break
        progressed = 0
        for lid in ids:
            try:
                async with SessionLocal() as session:
                    listing = (await session.execute(
                        select(Listing).where(Listing.id == lid, Listing.status == "active",
                                              Listing.end_time <= _now())
                        .with_for_update(skip_locked=True)
                    )).scalar_one_or_none()
                    if listing is None:
                        continue  # closed by another worker, or locked (bid / buy-now in flight)
                    notes, payload = await _close_one(session, listing)
                    listing_id = listing.id
                    await session.commit()
                for uid, ntype, msg in notes:
                    await create_notification(uid, ntype, msg, listing_id)
                await broadcast_auction_end(listing_id, payload)
                closed += 1
                progressed += 1
            except Exception:
                logger.exception(f"close_expired_auctions: failed on listing {lid}")
        if progressed == 0 or len(ids) < BATCH_SIZE:
            break
    return closed


# ---------------- sniper bids ----------------

async def _run_sniper(sniper_id: str) -> str:
    async with SessionLocal() as session:
        sniper = (await session.execute(
            select(SniperBid).where(SniperBid.id == sniper_id, SniperBid.status == "pending")
            .with_for_update(skip_locked=True)
        )).scalar_one_or_none()
        if sniper is None:
            return "skipped"
        # Lock order matches place_bid: listing first. (The sniper row is held, so re-check below.)
        listing = (await session.execute(
            select(Listing).where(Listing.id == sniper.listing_id).with_for_update()
        )).scalar_one_or_none()
        result = None
        if listing is None:
            sniper.status = "failed"
        else:
            user = (await session.execute(select(User).where(User.id == sniper.user_id))).scalar_one_or_none()
            if user is None:
                sniper.status = "failed"
            else:
                try:
                    result = await apply_bid(session, listing, str(user.id), user.full_name,
                                             float(sniper.max_bid))
                    sniper.status = "executed"
                except BidError as e:
                    logger.info(f"sniper {sniper_id} failed: {e.detail}")
                    sniper.status = "failed"  # SniperBid has no reason column
        status = sniper.status
        listing_id = sniper.listing_id
        await session.commit()
    if result is not None:
        await publish_bid_result(listing_id, result)
    return status


async def execute_due_sniper_bids() -> int:
    executed = 0
    while True:
        async with SessionLocal() as session:
            ids = (await session.execute(
                select(SniperBid.id)
                .where(SniperBid.status == "pending", SniperBid.execute_at <= _now())
                .order_by(SniperBid.execute_at).limit(BATCH_SIZE)
            )).scalars().all()
        if not ids:
            break
        progressed = 0
        for sid in ids:
            try:
                st = await _run_sniper(sid)
                if st != "skipped":
                    progressed += 1
                if st == "executed":
                    executed += 1
            except Exception:
                logger.exception(f"execute_due_sniper_bids: failed on sniper {sid}")
        if progressed == 0 or len(ids) < BATCH_SIZE:
            break
    return executed


async def run_once():
    # Snipers first, so a sniper due right at the end lands before the auction closes.
    await execute_due_sniper_bids()
    await close_expired_auctions()


async def run_scheduler():
    if os.environ.get("SCHEDULER_ENABLED", "true").strip().lower() not in ("1", "true", "yes", "on"):
        logger.info("Auction scheduler disabled (SCHEDULER_ENABLED)")
        return
    try:
        interval = float(os.environ.get("SCHEDULER_INTERVAL_SECONDS", "15"))
    except ValueError:
        interval = 15.0
    interval = max(interval, 0.1)
    logger.info(f"Auction scheduler started (every {interval}s)")
    try:
        while True:
            try:
                await run_once()
            except asyncio.CancelledError:
                raise
            except Exception:
                logger.exception("scheduler tick failed")
            await asyncio.sleep(interval)
    except asyncio.CancelledError:
        logger.info("Auction scheduler stopped")
        raise
