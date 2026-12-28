"""SQLAlchemy models for all tables. Columns derived from the Mongo documents/router usage."""
from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    Boolean, DateTime, Float, ForeignKey, Index, Integer, Numeric, Text, UniqueConstraint, text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

from app.ids import new_id

Money = Numeric(12, 2)


def _now():
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


def default_email_prefs():
    return {"outbid": True, "ending_soon": True, "won": True, "offers": True, "newsletter": False}


def pk():
    return mapped_column(Text, primary_key=True, default=new_id)


def created():
    return mapped_column(DateTime(timezone=True), nullable=False, default=_now, server_default=text("now()"))


def counter():
    return mapped_column(Integer, nullable=False, default=0, server_default="0")


def flag(default=False):
    return mapped_column(Boolean, nullable=False, default=default, server_default=text("true" if default else "false"))


class User(Base):
    __tablename__ = "users"
    id: Mapped[str] = pk()
    email: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    full_name: Mapped[str] = mapped_column(Text, nullable=False)
    city: Mapped[Optional[str]] = mapped_column(Text)
    postal_code: Mapped[Optional[str]] = mapped_column(Text)
    province: Mapped[Optional[str]] = mapped_column(Text)
    role: Mapped[str] = mapped_column(Text, nullable=False, default="user", server_default="user")
    verification_status: Mapped[str] = mapped_column(Text, nullable=False, default="unverified", server_default="unverified")
    verification_badge: Mapped[bool] = flag()
    is_suspended: Mapped[bool] = flag()
    is_banned: Mapped[bool] = flag()
    seller_rating: Mapped[float] = mapped_column(Float, nullable=False, default=0, server_default="0")
    total_ratings: Mapped[int] = counter()
    positive_ratings: Mapped[int] = counter()
    neutral_ratings: Mapped[int] = counter()
    negative_ratings: Mapped[int] = counter()
    total_sales: Mapped[int] = counter()
    total_sales_amount: Mapped[Decimal] = mapped_column(Money, nullable=False, default=0, server_default="0")
    total_purchases: Mapped[int] = counter()
    total_bids_placed: Mapped[int] = counter()
    auctions_won: Mapped[int] = counter()
    email_prefs: Mapped[dict] = mapped_column(
        JSONB, nullable=False, default=default_email_prefs,
        server_default=text("'{\"outbid\": true, \"ending_soon\": true, \"won\": true, \"offers\": true, \"newsletter\": false}'::jsonb"))
    deleted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    # client spec v1.0 (0004)
    display_name: Mapped[Optional[str]] = mapped_column(Text)  # public handle; full_name shown when null
    avatar_url: Mapped[Optional[str]] = mapped_column(Text)
    email_verified: Mapped[bool] = flag()
    email_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    age_confirmed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    terms_accepted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    onboarding_completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    # 'cash_pickup' | 'etransfer' | 'meet_public'
    preferred_exchange: Mapped[list] = mapped_column(JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb"))
    created_at: Mapped[datetime] = created()


class Listing(Base):
    __tablename__ = "listings"
    id: Mapped[str] = pk()
    title: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(Text, nullable=False)
    subcategory: Mapped[Optional[str]] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    city: Mapped[Optional[str]] = mapped_column(Text)
    province: Mapped[Optional[str]] = mapped_column(Text)
    images: Mapped[list] = mapped_column(JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb"))
    condition: Mapped[Optional[str]] = mapped_column(Text)
    listing_type: Mapped[str] = mapped_column(Text, nullable=False, default="auction", server_default="auction")
    starting_bid: Mapped[Decimal] = mapped_column(Money, nullable=False)
    current_bid: Mapped[Decimal] = mapped_column(Money, nullable=False)
    reserve_price: Mapped[Optional[Decimal]] = mapped_column(Money)
    reserve_met: Mapped[bool] = flag(True)
    buy_it_now_price: Mapped[Optional[Decimal]] = mapped_column(Money)
    accepts_best_offer: Mapped[bool] = flag()
    shipping_cost: Mapped[Optional[Decimal]] = mapped_column(Money)
    shipping_from: Mapped[Optional[str]] = mapped_column(Text)
    duration_days: Mapped[Optional[int]] = mapped_column(Integer)
    start_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    end_time: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    seller_id: Mapped[str] = mapped_column(Text, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    # denormalized seller snapshot (parity with Mongo)
    seller_name: Mapped[Optional[str]] = mapped_column(Text)
    seller_city: Mapped[Optional[str]] = mapped_column(Text)
    seller_verified: Mapped[bool] = flag()
    seller_rating: Mapped[float] = mapped_column(Float, nullable=False, default=0, server_default="0")
    seller_total_ratings: Mapped[int] = counter()
    seller_positive_pct: Mapped[float] = mapped_column(Float, nullable=False, default=100, server_default="100")
    bid_count: Mapped[int] = counter()
    bid_increment: Mapped[Optional[Decimal]] = mapped_column(Money)
    highest_bidder_id: Mapped[Optional[str]] = mapped_column(Text, ForeignKey("users.id", ondelete="SET NULL"))
    highest_bidder_name: Mapped[Optional[str]] = mapped_column(Text)
    highest_bidder_max_bid: Mapped[Optional[Decimal]] = mapped_column(Money)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="pending", server_default="pending")
    winner_id: Mapped[Optional[str]] = mapped_column(Text, ForeignKey("users.id", ondelete="SET NULL"))
    sold_price: Mapped[Optional[Decimal]] = mapped_column(Money)
    sold_via: Mapped[Optional[str]] = mapped_column(Text)  # set by buy-now / accepted offer
    watchers_count: Mapped[int] = counter()
    views_count: Mapped[int] = counter()
    # client spec v1.0 (0004)
    exchange_methods: Mapped[list] = mapped_column(JSONB, nullable=False, default=list, server_default=text("'[]'::jsonb"))
    attributes: Mapped[dict] = mapped_column(JSONB, nullable=False, default=dict, server_default=text("'{}'::jsonb"))
    duplicate_of: Mapped[Optional[str]] = mapped_column(Text, ForeignKey("listings.id", ondelete="SET NULL"))
    submitted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))  # null while status == 'draft'
    created_at: Mapped[datetime] = created()

    __table_args__ = (
        Index("ix_listings_status_end_time", "status", "end_time"),
        Index("ix_listings_category_status", "category", "status"),
        Index("ix_listings_seller_id", "seller_id"),
        Index("ix_listings_seller_id_submitted_at", "seller_id", "submitted_at"),
    )


class Bid(Base):
    __tablename__ = "bids"
    id: Mapped[str] = pk()
    listing_id: Mapped[str] = mapped_column(Text, ForeignKey("listings.id", ondelete="CASCADE"), nullable=False)
    bidder_id: Mapped[str] = mapped_column(Text, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    bidder_name: Mapped[Optional[str]] = mapped_column(Text)
    amount: Mapped[Decimal] = mapped_column(Money, nullable=False)
    max_bid: Mapped[Optional[Decimal]] = mapped_column(Money)
    is_auto_bid: Mapped[bool] = flag()
    created_at: Mapped[datetime] = created()

    __table_args__ = (
        Index("ix_bids_listing_id_created_at", "listing_id", "created_at"),
        Index("ix_bids_bidder_id", "bidder_id"),
    )


class SniperBid(Base):
    __tablename__ = "sniper_bids"
    id: Mapped[str] = pk()
    listing_id: Mapped[str] = mapped_column(Text, ForeignKey("listings.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[str] = mapped_column(Text, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    max_bid: Mapped[Decimal] = mapped_column(Money, nullable=False)
    minutes_before_end: Mapped[int] = mapped_column(Integer, nullable=False)
    execute_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="pending", server_default="pending")
    created_at: Mapped[datetime] = created()

    __table_args__ = (Index("ix_sniper_bids_status_execute_at", "status", "execute_at"),)


class Offer(Base):
    __tablename__ = "offers"
    id: Mapped[str] = pk()
    listing_id: Mapped[str] = mapped_column(Text, ForeignKey("listings.id", ondelete="CASCADE"), nullable=False)
    buyer_id: Mapped[str] = mapped_column(Text, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    buyer_name: Mapped[Optional[str]] = mapped_column(Text)
    amount: Mapped[Decimal] = mapped_column(Money, nullable=False)
    message: Mapped[Optional[str]] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="pending", server_default="pending")
    counter_amount: Mapped[Optional[Decimal]] = mapped_column(Money)
    created_at: Mapped[datetime] = created()

    __table_args__ = (Index("ix_offers_listing_id", "listing_id"),)


class Transaction(Base):
    __tablename__ = "transactions"
    id: Mapped[str] = pk()
    # nullable + SET NULL: financial record survives admin_delete_listing
    listing_id: Mapped[Optional[str]] = mapped_column(Text, ForeignKey("listings.id", ondelete="SET NULL"))
    seller_id: Mapped[str] = mapped_column(Text, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    buyer_id: Mapped[str] = mapped_column(Text, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    amount: Mapped[Decimal] = mapped_column(Money, nullable=False)
    type: Mapped[Optional[str]] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="pending_payment", server_default="pending_payment")
    delivery_method: Mapped[Optional[str]] = mapped_column(Text)  # 'pickup' | 'ship'
    buyer_note: Mapped[Optional[str]] = mapped_column(Text)
    # 'pending_payment' -> 'completed' | 'disputed' | 'failed', from the ratings (0004)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created()

    __table_args__ = (
        Index("ix_transactions_buyer_id", "buyer_id"),
        Index("ix_transactions_seller_id", "seller_id"),
    )


class Feedback(Base):
    __tablename__ = "feedback"
    id: Mapped[str] = pk()
    transaction_id: Mapped[str] = mapped_column(Text, ForeignKey("transactions.id", ondelete="RESTRICT"), nullable=False)
    listing_id: Mapped[Optional[str]] = mapped_column(Text, ForeignKey("listings.id", ondelete="SET NULL"))
    from_user_id: Mapped[str] = mapped_column(Text, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    from_user_name: Mapped[Optional[str]] = mapped_column(Text)
    to_user_id: Mapped[str] = mapped_column(Text, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    rating: Mapped[str] = mapped_column(Text, nullable=False)  # 'positive' | 'neutral' | 'negative'
    comment: Mapped[Optional[str]] = mapped_column(Text)
    feedback_type: Mapped[Optional[str]] = mapped_column(Text)
    created_at: Mapped[datetime] = created()

    __table_args__ = (Index("ix_feedback_to_user_id_created_at", "to_user_id", "created_at"),)


class Watchlist(Base):
    __tablename__ = "watchlist"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = mapped_column(Text, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    listing_id: Mapped[str] = mapped_column(Text, ForeignKey("listings.id", ondelete="CASCADE"), nullable=False)
    created_at: Mapped[datetime] = created()

    __table_args__ = (UniqueConstraint("user_id", "listing_id", name="uq_watchlist_user_listing"),)


class SavedSearch(Base):
    __tablename__ = "saved_searches"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = mapped_column(Text, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    name: Mapped[str] = mapped_column(Text, nullable=False)
    query: Mapped[Optional[str]] = mapped_column(Text)
    category: Mapped[Optional[str]] = mapped_column(Text)
    min_price: Mapped[Optional[Decimal]] = mapped_column(Money)
    max_price: Mapped[Optional[Decimal]] = mapped_column(Money)
    notify: Mapped[bool] = flag(True)
    created_at: Mapped[datetime] = created()

    __table_args__ = (Index("ix_saved_searches_user_id", "user_id"),)


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = mapped_column(Text, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    type: Mapped[str] = mapped_column(Text, nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    listing_id: Mapped[Optional[str]] = mapped_column(Text, ForeignKey("listings.id", ondelete="SET NULL"))
    read: Mapped[bool] = flag()
    created_at: Mapped[datetime] = created()

    __table_args__ = (Index("ix_notifications_user_id_created_at", "user_id", "created_at"),)


class Verification(Base):
    __tablename__ = "verifications"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = mapped_column(Text, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    user_email: Mapped[Optional[str]] = mapped_column(Text)
    user_name: Mapped[Optional[str]] = mapped_column(Text)
    government_id_url: Mapped[str] = mapped_column(Text, nullable=False)
    selfie_url: Mapped[str] = mapped_column(Text, nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="pending", server_default="pending")
    reviewed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created()

    __table_args__ = (Index("ix_verifications_status_created_at", "status", "created_at"),)


class Report(Base):
    __tablename__ = "reports"
    id: Mapped[str] = pk()
    listing_id: Mapped[Optional[str]] = mapped_column(Text, ForeignKey("listings.id", ondelete="SET NULL"))
    listing_title: Mapped[Optional[str]] = mapped_column(Text)
    reporter_id: Mapped[Optional[str]] = mapped_column(Text, ForeignKey("users.id", ondelete="SET NULL"))
    reporter_email: Mapped[Optional[str]] = mapped_column(Text)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, nullable=False, default="pending", server_default="pending")
    # 'dismissed' | 'resolved' | 'listing_removed' | 'seller_suspended' (0004)
    resolution: Mapped[Optional[str]] = mapped_column(Text)
    admin_note: Mapped[Optional[str]] = mapped_column(Text)
    resolved_by: Mapped[Optional[str]] = mapped_column(Text, ForeignKey("users.id", ondelete="SET NULL"))
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created()

    __table_args__ = (Index("ix_reports_status_created_at", "status", "created_at"),)


class LoginAttempt(Base):
    __tablename__ = "login_attempts"
    id: Mapped[str] = pk()
    identifier: Mapped[str] = mapped_column(Text, nullable=False)
    count: Mapped[int] = mapped_column(Integer, nullable=False, default=1, server_default="1")
    locked_until: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))

    __table_args__ = (Index("ix_login_attempts_identifier", "identifier"),)


class PasswordResetToken(Base):
    __tablename__ = "password_reset_tokens"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = mapped_column(Text, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    token_hash: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created()

    __table_args__ = (Index("ix_password_reset_tokens_user_id", "user_id"),)


class EmailVerificationToken(Base):
    __tablename__ = "email_verification_tokens"
    id: Mapped[str] = pk()
    user_id: Mapped[str] = mapped_column(Text, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    token_hash: Mapped[str] = mapped_column(Text, nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = created()

    __table_args__ = (Index("ix_email_verification_tokens_user_id", "user_id"),)


class SiteSetting(Base):
    """Choices admins make for the whole site, one row per setting."""
    __tablename__ = "site_settings"

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    updated_by: Mapped[Optional[str]] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    updated_at: Mapped[datetime] = created()
