from fastapi import APIRouter, HTTPException, Depends
from sqlalchemy import select, update, delete, func, case, literal, cast, Float
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.pg import get_session
from app.models import Listing, Watchlist, SavedSearch, Notification, Transaction, Feedback, User
from app.serialize import to_dict, to_dicts
from app.deps import get_current_user, get_verified_user
from app.serialize import public_name
from app.schemas import SavedSearchCreate, FeedbackCreate, DeliveryUpdate
from app.realtime import create_notification

router = APIRouter()


# Watchlist
@router.post("/listings/{listing_id}/watch")
async def watch_listing(listing_id: str, user: dict = Depends(get_current_user),
                        session: AsyncSession = Depends(get_session)):
    exists = (await session.execute(select(Listing.id).where(Listing.id == listing_id))).first()
    if not exists:
        raise HTTPException(status_code=404, detail="Listing not found")

    # Atomic toggle: try to insert; if the unique (user, listing) row exists, remove it instead.
    inserted = (await session.execute(
        pg_insert(Watchlist).values(user_id=user["_id"], listing_id=listing_id)
        .on_conflict_do_nothing(constraint="uq_watchlist_user_listing")
        .returning(Watchlist.id)
    )).first()
    if inserted:
        await session.execute(
            update(Listing).where(Listing.id == listing_id).values(watchers_count=Listing.watchers_count + 1))
        await session.commit()
        return {"watching": True, "message": "Added to watchlist"}

    deleted = await session.execute(
        delete(Watchlist).where(Watchlist.user_id == user["_id"], Watchlist.listing_id == listing_id))
    if deleted.rowcount:
        await session.execute(
            update(Listing).where(Listing.id == listing_id).values(watchers_count=Listing.watchers_count - 1))
    await session.commit()
    return {"watching": False, "message": "Removed from watchlist"}


@router.get("/users/me/watchlist")
async def get_watchlist(user: dict = Depends(get_current_user), session: AsyncSession = Depends(get_session)):
    rows = (await session.execute(
        select(Listing).join(Watchlist, Watchlist.listing_id == Listing.id)
        .where(Watchlist.user_id == user["_id"])
        .order_by(Watchlist.created_at.desc())
    )).scalars().all()
    return {"watchlist": to_dicts(rows)}


# Saved Searches
@router.post("/saved-searches")
async def create_saved_search(search: SavedSearchCreate, user: dict = Depends(get_current_user),
                              session: AsyncSession = Depends(get_session)):
    obj = SavedSearch(user_id=user["_id"], name=search.name, query=search.query, category=search.category,
                      min_price=search.min_price, max_price=search.max_price, notify=True)
    session.add(obj)
    await session.commit()
    return {"message": "Search saved", "id": obj.id}


@router.get("/saved-searches")
async def get_saved_searches(user: dict = Depends(get_current_user), session: AsyncSession = Depends(get_session)):
    rows = (await session.execute(
        select(SavedSearch).where(SavedSearch.user_id == user["_id"]).order_by(SavedSearch.created_at)
    )).scalars().all()
    return {"saved_searches": to_dicts(rows)}


@router.delete("/saved-searches/{search_id}")
async def delete_saved_search(search_id: str, user: dict = Depends(get_current_user),
                              session: AsyncSession = Depends(get_session)):
    await session.execute(delete(SavedSearch).where(SavedSearch.id == search_id, SavedSearch.user_id == user["_id"]))
    await session.commit()
    return {"message": "Search deleted"}


# Transactions
@router.get("/transactions/{transaction_id}")
async def get_transaction(transaction_id: str, user: dict = Depends(get_current_user),
                          session: AsyncSession = Depends(get_session)):
    t = (await session.execute(select(Transaction).where(Transaction.id == transaction_id))).scalar_one_or_none()
    if not t:
        raise HTTPException(status_code=404, detail="Transaction not found")
    if user["_id"] not in (t.buyer_id, t.seller_id):
        raise HTTPException(status_code=403, detail="Not authorized")
    listing = await session.get(Listing, t.listing_id) if t.listing_id else None
    seller = await session.get(User, t.seller_id)
    buyer = await session.get(User, t.buyer_id)
    left = (await session.execute(
        select(Feedback.id).where(Feedback.transaction_id == t.id, Feedback.from_user_id == user["_id"])
    )).first() is not None
    d = to_dict(t)
    d["listing"] = to_dict(listing)
    d["seller"] = {"id": seller.id, "full_name": public_name(seller), "city": seller.city,
                   "seller_rating": seller.seller_rating, "total_ratings": seller.total_ratings}
    d["buyer"] = {"id": buyer.id, "full_name": public_name(buyer), "city": buyer.city}
    d["my_feedback_left"] = left
    return d


@router.put("/transactions/{transaction_id}/delivery")
async def set_delivery(transaction_id: str, body: DeliveryUpdate, user: dict = Depends(get_current_user),
                       session: AsyncSession = Depends(get_session)):
    t = (await session.execute(
        select(Transaction).where(Transaction.id == transaction_id).with_for_update())).scalar_one_or_none()
    if not t:
        raise HTTPException(status_code=404, detail="Transaction not found")
    if t.buyer_id != user["_id"]:
        raise HTTPException(status_code=403, detail="Only the buyer can set the delivery method")
    t.delivery_method = body.delivery_method
    t.buyer_note = (body.buyer_note or "").strip() or None
    title = (await session.execute(select(Listing.title).where(Listing.id == t.listing_id))).scalar_one_or_none()
    seller_id, listing_id = t.seller_id, t.listing_id
    await session.commit()
    result = to_dict(t)

    how = "pickup" if body.delivery_method == "pickup" else "shipping"
    msg = f"{user['full_name']} chose {how} for '{title or 'your item'}'"
    if result["buyer_note"]:
        msg += f": {result['buyer_note'][:200]}"
    await create_notification(seller_id, "delivery_chosen", msg, listing_id)
    return result


# Feedback System
@router.post("/transactions/{transaction_id}/feedback")
async def leave_feedback(transaction_id: str, feedback: FeedbackCreate, user: dict = Depends(get_verified_user),
                         session: AsyncSession = Depends(get_session)):
    transaction = (await session.execute(
        select(Transaction).where(Transaction.id == transaction_id))).scalar_one_or_none()
    if not transaction:
        raise HTTPException(status_code=404, detail="Transaction not found")

    if transaction.buyer_id == user["_id"]:
        target_id = transaction.seller_id
        feedback_type = "buyer_to_seller"
    elif transaction.seller_id == user["_id"]:
        target_id = transaction.buyer_id
        feedback_type = "seller_to_buyer"
    else:
        raise HTTPException(status_code=403, detail="Not authorized")

    existing = (await session.execute(
        select(Feedback.id).where(Feedback.transaction_id == transaction_id, Feedback.from_user_id == user["_id"])
    )).first()
    if existing:
        raise HTTPException(status_code=400, detail="You have already left feedback for this transaction")

    session.add(Feedback(
        transaction_id=transaction_id, listing_id=transaction.listing_id, from_user_id=user["_id"],
        from_user_name=public_name(user), to_user_id=target_id, rating=feedback.rating,
        comment=feedback.comment, feedback_type=feedback_type,
    ))

    # One atomic UPDATE: bump counters and recompute rating from the new values.
    # Weighted score: positive=5, neutral=3, negative=1 -> (5p + 3n) / total
    dp = 1 if feedback.rating == "positive" else 0
    dn = 1 if feedback.rating == "neutral" else 0
    dg = 1 if feedback.rating == "negative" else 0
    new_total = User.total_ratings + 1
    new_pos = User.positive_ratings + dp
    new_neu = User.neutral_ratings + dn
    score = (cast(new_pos * 5 + new_neu * 3, Float) / cast(new_total, Float))
    await session.execute(
        update(User).where(User.id == target_id).values(
            total_ratings=new_total,
            positive_ratings=new_pos,
            neutral_ratings=new_neu,
            negative_ratings=User.negative_ratings + dg,
            seller_rating=func.round(score * 10) / 10.0,
        )
    )
    await session.commit()
    return {"message": "Feedback submitted"}


@router.get("/users/{user_id}/feedback")
async def get_user_feedback(user_id: str, page: int = 1, limit: int = 20, session: AsyncSession = Depends(get_session)):
    offset = max((page - 1) * limit, 0)
    rows = (await session.execute(
        select(Feedback).where(Feedback.to_user_id == user_id)
        .order_by(Feedback.created_at.desc()).offset(offset).limit(max(limit, 0))
    )).scalars().all()
    total = (await session.execute(
        select(func.count()).select_from(Feedback).where(Feedback.to_user_id == user_id))).scalar_one()
    return {"feedback": to_dicts(rows), "total": total}


@router.get("/notifications")
async def get_notifications(user: dict = Depends(get_current_user), limit: int = 50, skip: int = 0,
                            session: AsyncSession = Depends(get_session)):
    rows = (await session.execute(
        select(Notification).where(Notification.user_id == user["_id"])
        .order_by(Notification.created_at.desc(), Notification.id.desc())
        .offset(max(skip, 0)).limit(min(max(limit, 0), 100))
    )).scalars().all()
    unread = (await session.execute(
        select(func.count()).select_from(Notification)
        .where(Notification.user_id == user["_id"], Notification.read.is_(False)))).scalar_one()
    return {"notifications": to_dicts(rows), "unread_count": unread}


@router.put("/notifications/{notification_id}/read")
async def mark_notification_read(notification_id: str, user: dict = Depends(get_current_user),
                                 session: AsyncSession = Depends(get_session)):
    await session.execute(
        update(Notification).where(Notification.id == notification_id, Notification.user_id == user["_id"])
        .values(read=True))
    await session.commit()
    return {"message": "Marked as read"}


@router.put("/notifications/read-all")
async def mark_all_notifications_read(user: dict = Depends(get_current_user),
                                      session: AsyncSession = Depends(get_session)):
    await session.execute(update(Notification).where(Notification.user_id == user["_id"]).values(read=True))
    await session.commit()
    return {"message": "All marked as read"}
