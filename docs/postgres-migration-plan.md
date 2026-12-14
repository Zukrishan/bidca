# BidCa: MongoDB → PostgreSQL migration plan

Stack stays FastAPI + React. Only the backend data layer changes.
**The API contract does not change**: same paths, same JSON field names (including `_id`), same status codes. The frontend must not need edits.

## Ground rules for every agent

- Work on branch `feat/postgres` (cut from `fix/image-uploads` after it is committed).
- Touch **only the files your workstream owns** (listed below). If you need a change in a shared file (`app/models.py`, `app/db.py`, `app/serialize.py`), stop and report it instead of editing.
- No browser testing (`testi`). Verify with the API contract tests (`backend/tests/contract/`) and `curl`.
- Do not connect to Atlas, the Hostinger VPS or zomoto. Local Docker only.
- Do not commit; the coordinator commits after each phase.

## Decisions already made

| Topic | Decision |
|---|---|
| ORM / driver | SQLAlchemy 2.0 async + `asyncpg` |
| Migrations | Alembic, one initial revision for all tables |
| Primary keys | `TEXT`. Migrated rows keep their Mongo ObjectId hex (old auction links keep working); new rows get `uuid4().hex` via `app.ids.new_id()` |
| JSON shape | Responses keep `_id` (string) and ISO-8601 datetime strings, via `app/serialize.py` |
| Datetimes | `TIMESTAMPTZ` in the DB, serialized as ISO strings |
| Lists (`images`, keywords) | `JSONB` columns. Nested/irregular blobs (verification docs, report details) also `JSONB` |
| Search | `ILIKE` on title/description now. A `pg_trgm` GIN index later if needed |
| Money | `NUMERIC(12,2)`, serialized as float (matches the current JSON) |
| Bidding concurrency | `place_bid`, `buy_it_now`, `respond_to_offer` run in one transaction with `SELECT … FOR UPDATE` on the listing row |
| Local Postgres | Docker container `bidca-pg`, postgres:16, `127.0.0.1:5433`, db `bidca` |

## Tables (13)

users, listings, bids, sniper_bids, offers, transactions, feedback, watchlist, saved_searches, notifications, verifications, reports, login_attempts.
Indexes mirror the current Mongo ones (see `startup()` in the old `server.py`): unique `users.email`, unique `(watchlist.user_id, listing_id)`, `listings(status,end_time)`, `listings(category,status)`, `listings(seller_id)`, `bids(listing_id,created_at)`, `bids(bidder_id)`, `notifications(user_id,created_at)`, `feedback(to_user_id,created_at)`, `transactions(buyer_id)`, `transactions(seller_id)`, `login_attempts(identifier)`.
The denormalized seller fields on listings (`seller_name`, `seller_rating`, …) stay as columns for now. The goal is parity, not redesign.

---

## Phase 0: baseline (coordinator, sequential)

1. Commit the current `fix/image-uploads` work. Cut `feat/postgres`.
2. Start `bidca-pg` alongside the existing `bidca-mongo`.

## Phase 1: two agents in parallel

**Agent T: API contract tests** (owns `backend/tests/contract/**`)
- pytest + `httpx` against `BASE_URL` (default `http://localhost:8001`).
- Cover all 53 endpoints: status codes, required JSON keys and types, auth/admin guards, and the bid flow (proxy bidding, increments, reserve, buy-now, best offer and respond, watch, feedback).
- Fixtures register fresh users per run (unique emails); admin via `ADMIN_EMAIL`/`ADMIN_PASSWORD` env.
- Must pass green **against the current Mongo backend**. That is the baseline.

**Agent S: split `server.py` into a package, still on Mongo** (owns `backend/app/**`, `backend/server.py`)
- `app/config.py`, `app/security.py` (hash/JWT), `app/deps.py` (get_current_user, require_admin), `app/constants.py` (provinces, cities, categories, bid increments, postal check), `app/schemas.py` (Pydantic models), `app/realtime.py` (socket.io), `app/routers/{auth,listings,bidding,engagement,dashboard,admin,uploads,meta}.py`.
- `server.py` becomes a thin entrypoint (`server:app` still works).
- Pure move, no logic changes. Contract tests must still pass.

## Phase 2: foundation (one agent, sequential)

**Agent F** (owns `app/db.py`, `app/models.py`, `app/ids.py`, `app/serialize.py`, `alembic/**`, `requirements.txt`)
- Async engine/session (`DATABASE_URL`), `get_session` dependency, `new_id()`.
- SQLAlchemy models for all 13 tables + Alembic initial revision. `alembic upgrade head` works on `bidca-pg`.
- `serialize.py`: model → dict matching today's JSON exactly (`_id`, ISO dates, floats).
- Admin seed moves to a startup helper using the session.

## Phase 3: port routers (6 Sonnet agents in parallel)

Each agent replaces Mongo calls with SQLAlchemy in **its own router file only**.

| Agent | Owns | Notes |
|---|---|---|
| A | `routers/auth.py`, `deps.py`, profile endpoint | login_attempts brute-force (429 on 5th), refresh, `/users/{id}/profile` |
| B | `routers/listings.py` | create, browse/search/filter/sort/paginate, featured, ending-soon, detail + similar, relist, report |
| C | `routers/bidding.py` | proxy bid, sniper-bid (store only), buy-now, best-offer, offer respond. **Transactions + row locks** |
| D | `routers/engagement.py`, `routers/dashboard.py` | watchlist, saved searches, notifications, feedback, me/bids, listings, purchases, sales, seller-stats (replace the 2 aggregations with SQL `GROUP BY`) |
| E | `routers/admin.py`, `routers/uploads.py` | admin stats/listings/users/verifications/reports, verification submit/status, uploads |
| M | `backend/scripts/migrate_mongo_to_pg.py` | One-off copy Mongo → PG. Keeps ids, converts ISO strings → timestamptz, idempotent (upsert), `--dry-run`, prints row counts per table |

`create_notification` / `send_user_notification` live in `app/realtime.py`. Agent D ports that helper first; others import it.

## Phase 4: integrate (coordinator, sequential)

1. Remove `motor`/`pymongo` imports and requirements. `grep -r "db\.\w\+\." app` returns nothing.
2. `alembic upgrade head`, then run `migrate_mongo_to_pg.py` against local `bidca-mongo` → `bidca-pg`. Row counts must match.
3. Contract tests green against the Postgres backend.
4. curl smoke test, then one quick manual look in the browser by the user.
5. Commit, then open a PR to `main`.

## Phase 5: deploy (later, needs user go-ahead)

Postgres on the Hostinger VPS, `DATABASE_URL` in the VPS `.env`, `alembic upgrade head`, run the migration script once against Atlas (read-only on the Atlas side). This removes the pending Atlas allowlist step.

---

## Out of scope (found during planning, do next)

- **Auctions never end.** No job moves expired listings to `sold`/`unsold`, picks winners or creates transactions. Needs a scheduler (an APScheduler loop or a cron'd endpoint).
- **Sniper bids are never executed.** Same scheduler.
- Missing pages: forgot/reset password, edit listing, offer accept/reject screen, Terms, Privacy, How It Works, Safety Tips, Contact.
- Backend features with no UI: saved searches, purchases/sales, seller stats, leave feedback, token refresh.
- Email (outbid, won, reset), payments.
- Default admin password `admin123` when `ADMIN_PASSWORD` is unset.
