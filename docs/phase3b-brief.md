# Phase 3b brief: port routers to PostgreSQL (shared by agents B, C, D, E)

Read `docs/postgres-migration-plan.md` first. Its decisions are binding.

## Where

Worktree `/home/loofy/Work/clsidea/bidca/.claude/worktrees/pg-migration` (branch `feat/postgres-work`). Python: `/home/loofy/Work/clsidea/bidca/backend/.venv/bin/python`. Run commands from `backend/`. Do not commit. Never touch `/home/loofy/Work/clsidea/bidca` itself or other worktrees.

## Already done (read these first)

- `app/pg.py`: `get_session` dependency (**no auto-commit**: call `await session.commit()`), `session_scope()` context manager (commits on success), `engine`.
- `app/models.py`: all 13 tables. `app/ids.py`: `new_id()`. `app/serialize.py`: `to_dict(obj, exclude=())` / `to_dicts(list)` gives Mongo-identical JSON (`"_id"` string, ISO dates, float money).
- `app/deps.py`: `get_current_user` returns a plain dict: `user["_id"]` (hex string), `full_name`, `city`, `role`, `verification_badge`, etc. `password_hash` is excluded.
- `app/realtime.py`: `await create_notification(user_id, type, message, listing_id=None)` persists to Postgres and emits the socket event. `broadcast_bid_update` / `broadcast_auction_end` / `send_user_notification` are unchanged.
- `app/routers/auth.py` is already on Postgres. Users live only in Postgres now.

## Rules

1. **Edit only the files your prompt assigns you.** Other agents are editing the other router files in this same worktree at the same time. If you need a change in a shared file (`models.py`, `pg.py`, `serialize.py`, `deps.py`, `realtime.py`, `main.py`), do **not** edit it: work around it locally and list it in your report.
2. **Keep your file importable at all times.** Make each edit complete, so the module never sits half-written. If the server fails to start because of *another* agent's file, wait 30 s and retry. Never edit their file.
3. **Same API contract:** same paths, methods, status codes, error `detail` strings, and JSON keys (including `"_id"`). Use `to_dict` for documents. Replace every `db.<collection>` / ObjectId / bson usage in your files. When you finish, `grep -nE "db\.|ObjectId|bson" <your files>` must return nothing.
4. **Malformed or unknown ids:** where the Mongo code crashed with a 500 (InvalidId / ObjectId), return the 404 (or 400) the endpoint gives for a missing record. Don't reproduce crashes. Some strict-xfail tests will then XPASS. That is expected; report which ones.
5. **Mongo operators → SQL:** `$regex` → `ILIKE` (escape `%`/`_`), `$in` → `IN`, `$inc` → `col = col + n` in the UPDATE statement (atomic, not read-modify-write), `$or` → `or_()`, aggregation `$group` → `GROUP BY`, `.sort/.skip/.limit` → `order_by/offset/limit`, `count_documents` → `select(func.count())`, `modified_count` checks → `result.rowcount`. Keep the pinned quirks exactly: e.g. setting a status that already equals the current value returns 404 because the Mongo code checked `modified_count`. In Postgres, compare the old value to reproduce it.
6. Every request must use a session from `Depends(get_session)`, or `session_scope()` in helpers. No module-level sessions.
7. **Your own server:** use only your assigned port (listed in your prompt). Never stop ports 8001, 8002 or another agent's port, and never `pkill uvicorn`. Start it with `/home/loofy/Work/clsidea/bidca/backend/.venv/bin/python -m uvicorn server:app --host 127.0.0.1 --port <PORT>`. Stop it at the end by its PID.
8. **Tests:** the contract suite is in `backend/tests/contract/`. **Do not edit it.** Run your files with `BASE_URL=http://localhost:<PORT> …/python -m pytest tests/contract/<file> -q -p no:cacheprovider`. Some tests touch routers another agent is still porting. Failures caused only by an unported router are expected; say which. To test your logic in isolation, you may insert rows directly through the models with a throwaway script in `/tmp/claude-1000/s/621042197685/scratchpad/` (not in the repo). Clean up the rows it created.
9. The databases are local only: Postgres at 127.0.0.1:5433 (`DATABASE_URL` in `backend/.env`). Never connect to Atlas or any remote host.

## Report back (concise)

What changed per endpoint group; the `grep` result from rule 3; test results for your file(s), with every failure classified (yours / another agent's unported router / test expectation); any XPASS; anything another agent or the coordinator must change in a shared file.
