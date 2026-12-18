from fastapi import APIRouter, HTTPException, Depends
from typing import Optional, Literal
from datetime import datetime, timezone, timedelta
from decimal import Decimal

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.pg import get_session
from app.models import Listing, Bid, SniperBid, Offer, Transaction, User
from app.deps import get_current_user, get_verified_user
from app.serialize import public_name
from app.constants import get_bid_increment
from app.schemas import BidCreate, SniperBidCreate, BestOfferCreate, CounterResponse
from app.serialize import to_dict, to_dicts
from app.realtime import broadcast_bid_update, broadcast_auction_end, create_notification

router = APIRouter()


def _money(x) -> Decimal:
    return Decimal(str(round(float(x), 2)))


def _malformed_id(i: str) -> bool:
    """Legacy parity: ids that were not valid ObjectIds gave 404 where a well-formed
    missing id gave 400. Valid ids are 24-hex (migrated) or 32-hex (new_id())."""
    return len(i) not in (24, 32) or any(c not in "0123456789abcdefABCDEF" for c in i)


def _lock_listing(listing_id: str):
    return select(Listing).where(Listing.id == listing_id).with_for_update()


class BidError(Exception):
    """A bid was rejected (the route turns this into HTTP 400)."""
    def __init__(self, detail: str):
        super().__init__(detail)
        self.detail = detail


class BidResult:
    def __init__(self, response: dict, notifications: list, broadcast: Optional[dict]):
        self.response = response
        self.notifications = notifications  # [(user_id, type, message)]
        self.broadcast = broadcast


async def apply_bid(session: AsyncSession, listing: Listing, user_id: str, user_name: str,
                    max_bid: float) -> BidResult:
    """Validate and apply a proxy bid on an already row-locked listing. Does not commit.
    Raises BidError on rejection. Caller commits, then calls publish_bid_result()."""
    if listing.status != "active":
        raise BidError("This auction is not active")

    if listing.listing_type == "fixed_price":
        raise BidError("This is a fixed-price listing")

    # Check if auction has ended
    if datetime.now(timezone.utc) > listing.end_time:
        raise BidError("This auction has ended")

    # Check seller can't bid on own auction
    if str(listing.seller_id) == user_id:
        raise BidError("You cannot bid on your own auction")

    current_bid = float(listing.current_bid)
    bid_increment = get_bid_increment(current_bid)
    min_bid = current_bid + bid_increment if listing.bid_count > 0 else current_bid

    if max_bid < min_bid:
        raise BidError(f"Minimum bid is ${min_bid:.2f}")

    # Proxy bidding logic
    current_max_bid = float(listing.highest_bidder_max_bid or 0)
    current_highest_bidder = listing.highest_bidder_id

    if current_highest_bidder and str(current_highest_bidder) == user_id:
        # User is already highest bidder, just update their max
        if max_bid <= current_max_bid:
            raise BidError("Your new maximum must be higher than your current maximum bid")

        listing.highest_bidder_max_bid = _money(max_bid)
        return BidResult(
            {"message": "Maximum bid updated", "current_bid": current_bid, "your_max_bid": max_bid}, [], None)

    notifications = []

    # Calculate new current bid
    if current_max_bid > 0:
        if max_bid > current_max_bid:
            # New bidder wins, set price to previous max + increment
            new_current_bid = min(current_max_bid + bid_increment, max_bid)
            new_highest_bidder = user_id
            new_max_bid = max_bid

            # Notify outbid user
            if current_highest_bidder:
                notifications.append((
                    str(current_highest_bidder),
                    "outbid",
                    f"You've been outbid on '{listing.title}'! Current bid: ${new_current_bid:.2f}",
                ))
        else:
            # Current bidder stays, auto-bid up to new bid
            new_current_bid = min(max_bid + bid_increment, current_max_bid)
            new_highest_bidder = current_highest_bidder
            new_max_bid = current_max_bid

            # Notify the new bidder they were outbid immediately
            notifications.append((
                user_id,
                "outbid",
                f"You were outbid on '{listing.title}'. Current bid: ${new_current_bid:.2f}",
            ))
    else:
        new_current_bid = float(listing.starting_bid)
        new_highest_bidder = user_id
        new_max_bid = max_bid

    # Check reserve price
    reserve_met = True
    if listing.reserve_price:
        reserve_met = new_current_bid >= float(listing.reserve_price)

    new_bid_increment = get_bid_increment(new_current_bid)
    new_bid_count = listing.bid_count + 1

    # Bid record
    session.add(Bid(
        listing_id=listing.id,
        bidder_id=user_id,
        bidder_name=user_name,
        amount=_money(new_current_bid),
        max_bid=_money(max_bid),
        is_auto_bid=False,
    ))

    # Listing update
    listing.current_bid = _money(new_current_bid)
    listing.bid_increment = _money(new_bid_increment)
    listing.highest_bidder_id = new_highest_bidder
    if str(new_highest_bidder) == user_id:
        listing.highest_bidder_name = user_name
    listing.highest_bidder_max_bid = _money(new_max_bid)
    listing.reserve_met = reserve_met
    listing.bid_count = Listing.bid_count + 1

    # User stats (atomic increment)
    await session.execute(
        update(User).where(User.id == user_id).values(total_bids_placed=User.total_bids_placed + 1)
    )

    return BidResult({
        "message": "Bid placed successfully",
        "current_bid": new_current_bid,
        "your_max_bid": max_bid,
        "is_winning": str(new_highest_bidder) == user_id,
        "reserve_met": reserve_met
    }, notifications, {
        "listing_id": listing.id,
        "current_bid": new_current_bid,
        "bid_count": new_bid_count,
        "bid_increment": new_bid_increment,
        "reserve_met": reserve_met,
        "bidder_name": user_name[:1] + "***"
    })


async def publish_bid_result(listing_id: str, result: BidResult):
    for uid, ntype, msg in result.notifications:
        await create_notification(uid, ntype, msg, listing_id)
    if result.broadcast:
        await broadcast_bid_update(listing_id, result.broadcast)


# Proxy Bidding System
@router.post("/listings/{listing_id}/bid")
async def place_bid(listing_id: str, bid: BidCreate, user: dict = Depends(get_verified_user),
                    session: AsyncSession = Depends(get_session)):
    # One transaction: lock the listing row, read state, write everything, commit once.
    listing = (await session.execute(_lock_listing(listing_id))).scalar_one_or_none()

    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")

    try:
        result = await apply_bid(session, listing, user["_id"], public_name(user), bid.max_bid)
    except BidError as e:
        raise HTTPException(status_code=400, detail=e.detail)

    await session.commit()
    await publish_bid_result(listing_id, result)
    return result.response


# Sniper Bid (stored only; nothing executes them)
@router.post("/listings/{listing_id}/sniper-bid")
async def create_sniper_bid(listing_id: str, sniper: SniperBidCreate, user: dict = Depends(get_verified_user),
                            session: AsyncSession = Depends(get_session)):
    if _malformed_id(listing_id):
        raise HTTPException(status_code=404, detail="Listing not found")
    listing = (await session.execute(select(Listing).where(Listing.id == listing_id))).scalar_one_or_none()

    if not listing or listing.status != "active":
        raise HTTPException(status_code=400, detail="Listing not available")

    if str(listing.seller_id) == user["_id"]:
        raise HTTPException(status_code=400, detail="You cannot bid on your own auction")

    execute_time = listing.end_time - timedelta(minutes=sniper.minutes_before_end)

    if execute_time <= datetime.now(timezone.utc):
        raise HTTPException(status_code=400, detail="Sniper bid time has already passed")

    session.add(SniperBid(
        listing_id=listing.id,
        user_id=user["_id"],
        max_bid=_money(sniper.max_bid),
        minutes_before_end=sniper.minutes_before_end,
        execute_at=execute_time,
        status="pending",
    ))
    await session.commit()

    return {"message": f"Sniper bid scheduled for {sniper.minutes_before_end} minutes before auction end"}


# Buy It Now
@router.post("/listings/{listing_id}/buy-now")
async def buy_it_now(listing_id: str, user: dict = Depends(get_verified_user),
                     session: AsyncSession = Depends(get_session)):
    listing = (await session.execute(_lock_listing(listing_id))).scalar_one_or_none()

    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")

    if listing.status != "active":
        raise HTTPException(status_code=400, detail="This listing is not active")

    if not listing.buy_it_now_price:
        raise HTTPException(status_code=400, detail="This listing does not have a Buy It Now option")

    if str(listing.seller_id) == user["_id"]:
        raise HTTPException(status_code=400, detail="You cannot buy your own listing")

    bin_price = float(listing.buy_it_now_price)
    seller_id = str(listing.seller_id)
    title = listing.title

    # End auction immediately
    listing.status = "sold"
    listing.winner_id = user["_id"]
    listing.sold_price = _money(bin_price)
    listing.end_time = datetime.now(timezone.utc)
    listing.sold_via = "buy_it_now"

    session.add(Transaction(
        listing_id=listing.id,
        seller_id=seller_id,
        buyer_id=user["_id"],
        amount=_money(bin_price),
        type="buy_it_now",
        status="pending_payment",
    ))

    # Stats (atomic increments)
    await session.execute(
        update(User).where(User.id == user["_id"])
        .values(total_purchases=User.total_purchases + 1, auctions_won=User.auctions_won + 1)
    )
    await session.execute(
        update(User).where(User.id == seller_id)
        .values(total_sales=User.total_sales + 1, total_sales_amount=User.total_sales_amount + _money(bin_price))
    )

    await session.commit()

    # After commit
    await create_notification(
        seller_id,
        "item_sold",
        f"Your item '{title}' was sold via Buy It Now for ${bin_price:.2f}!",
        listing_id
    )
    await broadcast_auction_end(listing_id, {"listing_id": listing_id, "sold_via": "buy_it_now", "price": bin_price})

    return {"message": "Purchase successful!", "price": bin_price}


# Best Offer
@router.post("/listings/{listing_id}/best-offer")
async def submit_best_offer(listing_id: str, offer: BestOfferCreate, user: dict = Depends(get_verified_user),
                            session: AsyncSession = Depends(get_session)):
    if _malformed_id(listing_id):
        raise HTTPException(status_code=404, detail="Listing not found")
    listing = (await session.execute(select(Listing).where(Listing.id == listing_id))).scalar_one_or_none()

    if not listing or not listing.accepts_best_offer:
        raise HTTPException(status_code=400, detail="This listing does not accept offers")

    if str(listing.seller_id) == user["_id"]:
        raise HTTPException(status_code=400, detail="You cannot make an offer on your own listing")

    offer_row = Offer(
        listing_id=listing.id,
        buyer_id=user["_id"],
        buyer_name=public_name(user),
        amount=_money(offer.offer_amount),
        message=offer.message,
        status="pending",
    )
    session.add(offer_row)
    seller_id = str(listing.seller_id)
    title = listing.title
    await session.commit()
    offer_id = offer_row.id

    await create_notification(
        seller_id,
        "new_offer",
        f"New offer of ${offer.offer_amount:.2f} on '{title}'",
        listing_id
    )

    return {"message": "Offer submitted", "offer_id": offer_id}


async def _complete_offer_sale(session: AsyncSession, listing: Listing, offer: Offer, price) -> list:
    """Sell a row-locked active listing to the offer's buyer at `price`: offer accepted, Transaction,
    counters, and the listing's other open offers declined. Does not commit.
    Returns notifications [(user_id, type, message)] for the declined buyers."""
    price = _money(price)
    seller_id = str(listing.seller_id)
    buyer_id = str(offer.buyer_id)
    offer.status = "accepted"
    listing.status = "sold"
    listing.winner_id = buyer_id
    listing.sold_price = price
    listing.sold_via = "best_offer"
    session.add(Transaction(
        listing_id=listing.id, seller_id=seller_id, buyer_id=buyer_id,
        amount=price, type="best_offer", status="pending_payment",
    ))
    await session.execute(
        update(User).where(User.id == buyer_id)
        .values(total_purchases=User.total_purchases + 1, auctions_won=User.auctions_won + 1))
    await session.execute(
        update(User).where(User.id == seller_id)
        .values(total_sales=User.total_sales + 1, total_sales_amount=User.total_sales_amount + price))
    others = (await session.execute(
        select(Offer).where(Offer.listing_id == listing.id, Offer.id != offer.id,
                            Offer.status.in_(("pending", "countered")))
        .with_for_update()
    )).scalars().all()
    notes = []
    for o in others:
        o.status = "declined"
        notes.append((str(o.buyer_id), "offer_declined",
                      f"Your offer of ${float(o.amount):.2f} on '{listing.title}' was declined (item sold)"))
    return notes


@router.put("/offers/{offer_id}/respond")
async def respond_to_offer(
    offer_id: str,
    action: Literal["accept", "decline", "counter"],
    counter_amount: Optional[float] = None,
    user: dict = Depends(get_verified_user),
    session: AsyncSession = Depends(get_session),
):
    offer = (await session.execute(select(Offer).where(Offer.id == offer_id))).scalar_one_or_none()
    if not offer:
        raise HTTPException(status_code=404, detail="Offer not found")

    # Lock the listing row first (same order as place_bid / buy_it_now), then the offer row.
    listing = (await session.execute(_lock_listing(offer.listing_id))).scalar_one_or_none()
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")
    if str(listing.seller_id) != user["_id"]:
        raise HTTPException(status_code=403, detail="Only the seller can respond to offers")

    offer = (await session.execute(
        select(Offer).where(Offer.id == offer_id).with_for_update().execution_options(populate_existing=True)
    )).scalar_one()

    buyer_id = offer.buyer_id
    offer_listing_id = offer.listing_id
    offer_amount = float(offer.amount)

    if offer.status in ("accepted", "declined"):
        raise HTTPException(status_code=400, detail=f"Offer was already {offer.status}")

    extra_notes = []
    if action == "accept":
        if listing.status != "active":
            raise HTTPException(status_code=400, detail="Listing is no longer active")
        extra_notes = await _complete_offer_sale(session, listing, offer, offer.amount)
        notification = ("offer_accepted", f"Your offer of ${offer_amount:.2f} was accepted!")

    elif action == "decline":
        offer.status = "declined"
        notification = ("offer_declined", f"Your offer of ${offer_amount:.2f} was declined")

    else:  # counter
        if not counter_amount:
            raise HTTPException(status_code=400, detail="Counter amount required")
        offer.status = "countered"
        offer.counter_amount = _money(counter_amount)
        notification = ("counter_offer", f"Seller countered with ${counter_amount:.2f}")

    await session.commit()

    await create_notification(buyer_id, notification[0], notification[1], offer_listing_id)
    for uid, ntype, msg in extra_notes:
        await create_notification(uid, ntype, msg, offer_listing_id)

    return {"message": f"Offer {action}ed"}



@router.put("/offers/{offer_id}/counter-response")
async def respond_to_counter(offer_id: str, body: CounterResponse, user: dict = Depends(get_verified_user),
                             session: AsyncSession = Depends(get_session)):
    offer = (await session.execute(select(Offer).where(Offer.id == offer_id))).scalar_one_or_none()
    if not offer:
        raise HTTPException(status_code=404, detail="Offer not found")
    if str(offer.buyer_id) != user["_id"]:
        raise HTTPException(status_code=403, detail="Only the buyer can respond to a counter offer")

    # Lock the listing first (same order as respond_to_offer), then the offer, and re-check state.
    listing = (await session.execute(_lock_listing(offer.listing_id))).scalar_one_or_none()
    if not listing:
        raise HTTPException(status_code=404, detail="Listing not found")
    offer = (await session.execute(
        select(Offer).where(Offer.id == offer_id).with_for_update().execution_options(populate_existing=True)
    )).scalar_one()
    if offer.status != "countered" or offer.counter_amount is None:
        raise HTTPException(status_code=400, detail="This offer has no pending counter offer")

    seller_id = str(listing.seller_id)
    listing_id = listing.id
    title = listing.title
    counter = float(offer.counter_amount)
    extra_notes = []

    if body.action == "accept":
        if listing.status != "active":
            raise HTTPException(status_code=400, detail="Listing is no longer active")
        extra_notes = await _complete_offer_sale(session, listing, offer, offer.counter_amount)
        notification = ("offer_accepted", f"{public_name(user)} accepted your counter offer of ${counter:.2f} on '{title}'!")
    else:
        offer.status = "declined"
        notification = ("offer_declined", f"{public_name(user)} declined your counter offer of ${counter:.2f} on '{title}'")

    await session.commit()

    await create_notification(seller_id, notification[0], notification[1], listing_id)
    for uid, ntype, msg in extra_notes:
        await create_notification(uid, ntype, msg, listing_id)

    return {"message": f"Counter offer {body.action}ed"}


# Sniper bids: list / cancel
@router.get("/users/me/snipes")
async def get_my_snipes(user: dict = Depends(get_current_user), session: AsyncSession = Depends(get_session)):
    rows = (await session.execute(
        select(SniperBid, Listing).join(Listing, Listing.id == SniperBid.listing_id)
        .where(SniperBid.user_id == user["_id"]).order_by(SniperBid.created_at.desc())
    )).all()
    out = []
    for sniper, listing in rows:
        d = to_dict(sniper)
        d["listing"] = to_dict(listing)
        out.append(d)
    return {"snipes": out}


@router.delete("/sniper-bids/{sniper_id}")
async def cancel_sniper_bid(sniper_id: str, user: dict = Depends(get_current_user),
                            session: AsyncSession = Depends(get_session)):
    # Row lock so a concurrent scheduler run cannot execute it while we cancel.
    sniper = (await session.execute(
        select(SniperBid).where(SniperBid.id == sniper_id, SniperBid.user_id == user["_id"]).with_for_update()
    )).scalar_one_or_none()
    if not sniper:
        raise HTTPException(status_code=404, detail="Sniper bid not found")
    if sniper.status != "pending":
        raise HTTPException(status_code=400, detail="Only pending sniper bids can be cancelled")
    sniper.status = "cancelled"
    await session.commit()
    return {"message": "Sniper bid cancelled"}
