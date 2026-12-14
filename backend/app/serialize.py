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
    return out


def to_dicts(objs: Iterable, *, exclude: Iterable[str] = ()) -> list:
    exclude = tuple(exclude)
    return [to_dict(o, exclude=exclude) for o in objs]
