"""Model -> dict matching the legacy Mongo JSON (`_id`, ISO datetimes, float money)."""
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Iterable

from sqlalchemy import inspect as sa_inspect


def _value(v: Any) -> Any:
    if isinstance(v, Decimal):
        return float(v)
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    return v


def to_dict(obj, *, exclude: Iterable[str] = ()) -> dict:
    if obj is None:
        return None
    exclude = set(exclude)
    mapper = sa_inspect(obj).mapper
    out = {}
    for col in mapper.column_attrs:
        key = col.key
        if key in exclude:
            continue
        out["_id" if key == "id" else key] = _value(getattr(obj, key))
    if mapper.local_table.name == "listings":
        _hide_bidder(out, None)
    return out


def public_name(user) -> str:
    """The name other users see: the chosen display name, else the full name. Takes a User row or a user dict."""
    get = user.get if isinstance(user, dict) else (lambda k, d=None: getattr(user, k, d))
    return (get("display_name") or "").strip() or get("full_name") or ""


def user_payload(row) -> dict:
    """The signed-in user's own record: everything except the password hash, plus onboarding_completed."""
    d = to_dict(row, exclude=("password_hash",))
    d["onboarding_completed"] = row.onboarding_completed_at is not None
    return d


def mask_name(name: str) -> str:
    name = name or ""
    return name[:1] + "***" + name[-1:] if len(name) > 2 else "***"


def _hide_bidder(d: dict, viewer: dict | None) -> None:
    """The leader's proxy maximum is secret: only the leader (or an admin) sees it.
    The leader's name is shown in full to the leader, the seller and admins; masked otherwise."""
    if not d.get("highest_bidder_id"):
        return
    vid = viewer.get("_id") if viewer else None
    is_admin = bool(viewer) and viewer.get("role") == "admin"
    leader = vid is not None and vid == d.get("highest_bidder_id")
    if not (leader or is_admin):
        d["highest_bidder_max_bid"] = None
    if not (leader or is_admin or (vid is not None and vid == d.get("seller_id"))):
        d["highest_bidder_name"] = mask_name(d.get("highest_bidder_name"))


def listing_dict(obj, viewer: dict | None = None) -> dict:
    """Listing for a response, with bidder secrecy applied for this viewer."""
    if obj is None:
        return None
    out = to_dict(obj)
    if viewer:
        out["highest_bidder_max_bid"] = _value(obj.highest_bidder_max_bid)
        out["highest_bidder_name"] = obj.highest_bidder_name
        _hide_bidder(out, viewer)
    return out


def to_dicts(objs: Iterable, *, exclude: Iterable[str] = ()) -> list:
    exclude = tuple(exclude)
    return [to_dict(o, exclude=exclude) for o in objs]
