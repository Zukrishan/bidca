"""One-off copy of the BidCa MongoDB data into PostgreSQL.

Usage:
    python -m scripts.migrate_mongo_to_pg --mongo-url URL --mongo-db NAME \
        [--pg-url URL] [--dry-run] [--tables users,listings]

Read-only on Mongo (only find()/count). Idempotent: upserts on id.
"""
import argparse
import asyncio
import os
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation

from bson import ObjectId
from dotenv import load_dotenv
from pymongo import MongoClient
from sqlalchemy import literal_column, Boolean, DateTime, Float, Integer, Numeric, Text
from sqlalchemy.dialects.postgresql import JSONB, insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import create_async_engine

from app.models import Base

load_dotenv()

# FK-dependency order (parent tables first). Mongo collection name == table name.
ORDER = [
    "users", "listings", "transactions", "bids", "sniper_bids", "offers", "feedback",
    "watchlist", "saved_searches", "notifications", "verifications", "reports", "login_attempts",
]
EXAMPLES = 5


def to_str_id(v):
    if v is None or v == "":
        return None
    return str(v)


def to_dt(v):
    if v is None or v == "":
        return None
    if isinstance(v, str):
        s = v.strip()
        if s.endswith("Z") or s.endswith("z"):
            s = s[:-1] + "+00:00"
        v = datetime.fromisoformat(s)
    if not isinstance(v, datetime):
        raise ValueError(f"not a date: {v!r}")
    return v.replace(tzinfo=timezone.utc) if v.tzinfo is None else v


def to_dec(v):
    if v is None or v == "":
        return None
    try:
        return Decimal(str(v))
    except InvalidOperation:
        raise ValueError(f"not a number: {v!r}")


def convert(col, v, is_ref):
    t = col.type
    if is_ref or col.primary_key:
        return to_str_id(v)
    if v is None:
        return None
    if isinstance(t, DateTime):
        return to_dt(v)
    if isinstance(t, Numeric):
        return to_dec(v)
    if isinstance(t, Boolean):
        return bool(v)
    if isinstance(t, Integer):
        return int(v)
    if isinstance(t, Float):
        return float(v)
    if isinstance(t, JSONB):
        return v
    if isinstance(t, Text):
        return str(v) if isinstance(v, ObjectId) else v
    return v


def fill_default(col):
    """Value for a missing/None field: model default, else None."""
    d = col.default
    if d is not None:
        return d.arg(None) if d.is_callable else d.arg
    return None


def build_row(table, doc, valid_ids, stats):
    """Returns (row, None) or (None, reason). Updates stats counters."""
    tname = table.name
    cols = {c.name: c for c in table.columns}
    known = set(cols) | {"_id"}
    for k in doc:
        if k not in known:
            stats["dropped"][k] += 1
    fk_cols = {c.name: next(iter(c.foreign_keys)) for c in table.columns if c.foreign_keys}
    row = {}
    for name, col in cols.items():
        raw = doc.get("_id") if name == "id" else doc.get(name)
        try:
            val = convert(col, raw, name in fk_cols)
        except (ValueError, TypeError) as e:
            if col.nullable:
                val = None
                stats["bad_values"].append(f"{doc.get('_id')}.{name}: {e}")
            else:
                return None, f"bad required value {name}: {e}"
        if name in fk_cols and val is not None:
            parent = fk_cols[name].column.table.name
            if val not in valid_ids.get(parent, set()):
                if col.nullable:
                    stats["nulled"].append(f"{doc['_id']}.{name}->{val}")
                    val = None
                else:
                    return None, f"dangling {name}={val} (no {parent})"
        if val is None and name != "id":
            if col.nullable and col.default is None:
                pass
            else:
                val = fill_default(col)
            if val is None and not col.nullable:
                return None, f"missing required {name}"
        row[name] = val
    if not row["id"]:
        return None, "missing _id"
    return row, None


def unique_keys(table):
    """Column tuples with a unique constraint/column (excluding the pk)."""
    keys = []
    for c in table.columns:
        if c.unique:
            keys.append((c.name,))
    for con in table.constraints:
        if con.__class__.__name__ == "UniqueConstraint":
            keys.append(tuple(c.name for c in con.columns))
    return keys


async def run(args):
    mongo = MongoClient(args.mongo_url, serverSelectionTimeoutMS=8000)
    mdb = mongo[args.mongo_db]
    engine = create_async_engine(args.pg_url)
    tables = [t for t in ORDER if not args.tables or t in args.tables]
    valid_ids = defaultdict(set)
    report = []

    async with engine.connect() as conn:
        trans = await conn.begin()
        try:
            for tname in tables:
                table = Base.metadata.tables[tname]
                docs = list(mdb[tname].find())
                st = {"dropped": Counter(), "nulled": [], "bad_values": []}
                skipped, conflicts = [], []
                inserted = updated = 0
                seen = {k: set() for k in unique_keys(table)}
                for doc in docs:
                    row, reason = build_row(table, doc, valid_ids, st)
                    if row is None:
                        skipped.append(f"{doc.get('_id')}: {reason}")
                        continue
                    dup = None
                    for k in seen:
                        val = tuple(row[c] for c in k)
                        if None not in val and val in seen[k]:
                            dup = f"{row['id']}: duplicate {'/'.join(k)}={val}"
                            break
                    if dup:
                        conflicts.append(dup)
                        continue
                    stmt = insert(table).values(**row)
                    upd = {c: stmt.excluded[c] for c in row if c != "id"}
                    stmt = stmt.on_conflict_do_update(index_elements=["id"], set_=upd) if upd else \
                        stmt.on_conflict_do_nothing(index_elements=["id"])
                    stmt = stmt.returning(literal_column("(xmax = 0)").label("ins"))
                    sp = await conn.begin_nested()
                    try:
                        res = (await conn.execute(stmt)).one()
                        await sp.commit()
                    except IntegrityError as e:
                        await sp.rollback()
                        conflicts.append(f"{row['id']}: {str(e.orig).splitlines()[0][:120]}")
                        continue
                    for k in seen:
                        val = tuple(row[c] for c in k)
                        if None not in val:
                            seen[k].add(val)
                    valid_ids[tname].add(row["id"])
                    if res.ins:
                        inserted += 1
                    else:
                        updated += 1
                report.append(dict(table=tname, mongo=len(docs), inserted=inserted, updated=updated,
                                   skipped=skipped, conflicts=conflicts, nulled=st["nulled"],
                                   dropped=st["dropped"], bad=st["bad_values"]))
            if args.dry_run:
                await trans.rollback()
            else:
                await trans.commit()
        except BaseException:
            await trans.rollback()
            raise
    await engine.dispose()
    mongo.close()
    return report


def ex(lst):
    return "; ".join(lst[:EXAMPLES]) + (f" (+{len(lst) - EXAMPLES} more)" if len(lst) > EXAMPLES else "")


def print_report(report, dry):
    print(f"\n=== Migration report {'(DRY RUN, rolled back)' if dry else ''} ===")
    print(f"{'table':16}{'mongo':>7}{'inserted':>10}{'updated':>9}{'skipped':>9}{'conflict':>10}{'nulledFK':>10}")
    ok = True
    for r in report:
        print(f"{r['table']:16}{r['mongo']:>7}{r['inserted']:>10}{r['updated']:>9}"
              f"{len(r['skipped']):>9}{len(r['conflicts']):>10}{len(r['nulled']):>10}")
        if r["inserted"] + r["updated"] + len(r["skipped"]) + len(r["conflicts"]) != r["mongo"]:
            ok = False
    print("\n--- Details ---")
    for r in report:
        t = r["table"]
        if r["dropped"]:
            print(f"[{t}] dropped unknown fields: {dict(r['dropped'])}")
        if r["nulled"]:
            print(f"[{t}] nulled dangling FKs ({len(r['nulled'])}): {ex(r['nulled'])}")
        if r["skipped"]:
            print(f"[{t}] skipped ({len(r['skipped'])}): {ex(r['skipped'])}")
        if r["conflicts"]:
            print(f"[{t}] unique conflicts ({len(r['conflicts'])}): {ex(r['conflicts'])}")
        if r["bad"]:
            print(f"[{t}] unparseable optional values set NULL ({len(r['bad'])}): {ex(r['bad'])}")
    lossless = all(not r["skipped"] and not r["conflicts"] for r in report)
    print("\n" + ("OK: every Mongo row accounted for, none skipped"
                  if ok and lossless else
                  "MISMATCH: " + ("counts do not add up" if not ok else "some rows were skipped/conflicted (see above)")))


def main():
    p = argparse.ArgumentParser(description="Copy BidCa data from MongoDB to PostgreSQL (Mongo is read-only).")
    p.add_argument("--mongo-url", default=os.environ.get("MONGO_URL"))
    p.add_argument("--mongo-db", default=os.environ.get("DB_NAME"))
    p.add_argument("--pg-url", default=os.environ.get("DATABASE_URL"))
    p.add_argument("--dry-run", action="store_true", help="do everything, then roll back")
    p.add_argument("--tables", default="", help="comma-separated subset (FK parents must exist or rows are skipped/nulled)")
    a = p.parse_args()
    if not (a.mongo_url and a.mongo_db and a.pg_url):
        p.error("mongo-url, mongo-db and pg-url are required (or MONGO_URL/DB_NAME/DATABASE_URL env)")
    a.tables = [t for t in a.tables.split(",") if t]
    bad = [t for t in a.tables if t not in ORDER]
    if bad:
        p.error(f"unknown tables: {bad}")
    report = asyncio.run(run(a))
    print_report(report, a.dry_run)


if __name__ == "__main__":
    sys.exit(main())
