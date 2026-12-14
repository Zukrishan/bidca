# Phase B brief: auction lifecycle and account features (agents L, P, E2)

The backend is on PostgreSQL (merged in PR #18). This phase adds the backend features the new pages need. The frontend is **not** touched: page designs are still under review.

## Where

- Worktree `/home/loofy/Work/clsidea/bidca/.claude/worktrees/lifecycle` (branch `feat/auction-lifecycle`). Run commands from `backend/`. Python: `/home/loofy/Work/clsidea/bidca/backend/.venv/bin/python`.
- Database: `bidca_agents` on 127.0.0.1:5433 (its `DATABASE_URL` is in `backend/.env`). It is empty, migrated to Alembic `0001`, and belongs to you three. **Never touch the `bidca` database**: it holds the user's local data.
- Never touch `/home/loofy/Work/clsidea/bidca` itself, or ports 8001 / 3000. Do not commit.

## Read first

`app/pg.py` (`get_session` does **not** auto-commit; `session_scope()` commits), `app/models.py`, `app/serialize.py` (`to_dict`), `app/deps.py`, `app/realtime.py` (`create_notification`, `broadcast_auction_end`, `broadcast_bid_update`), and your own router.

## Rules

1. **Edit only the files your prompt assigns you.** The others are working in this worktree at the same time.
2. Keep every file importable at all times (complete edits). If the server fails because of another agent's file, wait 30 s and retry. Never edit their file.
3. **No change to existing endpoint behaviour**, except where your prompt says so. Existing contract tests in `tests/contract/test_*.py` must keep passing. Do not edit existing test files. Add your tests in **new** files you own (named in your prompt), in the same style (see `conftest.py` fixtures; you may read but not edit `conftest.py`).
4. Use your own port only. Start with `…/python -m uvicorn server:app --host 127.0.0.1 --port <PORT>` and stop it by PID at the end. Never `pkill uvicorn`.
5. Run tests with `BASE_URL=http://localhost:<PORT> …/python -m pytest tests/contract -q -p no:cacheprovider`. The full suite must pass, plus your new file.
6. Atomic DB updates (`col = col + n`), one transaction per state change, notifications and socket emits **after** commit.
7. Never connect to Atlas, any remote host, or the `bidca` database.

## Report back (concise)

New and changed endpoints (method, path, request, response, error codes), files touched, test results (full suite + yours), any change you needed in a file you don't own, and anything the frontend must know.
