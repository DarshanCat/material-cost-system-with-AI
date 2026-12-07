# Test isolation: patch regenerated for the active worktree

Worktree: `C:\VSPL_MM\Material managment system\.claude\worktrees\material-management-impl-e89b77` (branch `claude/material-management-impl-e89b77`, HEAD `75eaca1`). Patch: `PHASE_2B2M_TEST_ISOLATION_WORKTREE.patch` (same folder). **Not applied.** The earlier patch `PHASE_2B2M_TEST_ISOLATION_PROPOSED.patch` was generated against the other checkout and is left untouched; it does not apply here.

## Files inspected (active worktree)
`backend/tests/conftest.py` (158 lines), `backend/tests/test_config.py`, `backend/tests/test_health.py`, all other `backend/tests/*.py` (searched for `create_engine`, `DATABASE_URL`, `SessionLocal`, `TEST_POSTGRES_URL`, `os.environ`), `backend/app/db/session.py`, `backend/app/core/config.py`, `backend/app/core/auth.py`, `backend/app/main.py`, `backend/app/api/v1/endpoints/health.py`, `backend/.env.example`.

## What is actually in this worktree
- **No `backend/.env`.** Only `.env.example`. `AUTH_PROVIDER` defaults to `none` and there is no UAT mode in `auth.py` (zero matches).
- **No test creates its own engine or reads `DATABASE_URL`** outside `conftest.py`. `conftest.py` builds an in-memory SQLite `TEST_ENGINE` and an opt-in `pg_session_factory` that already enforces `127.0.0.1:55432/vspl_mm_test`.
- **The two live-primary tests do not exist here** (`test_audit_findings_remediation.py` and `test_authoritative_costing_engine.py` are absent). Nothing is removed by this patch, and no opt-in script is needed in this worktree.
- **Confirmed accidental-connection path (by reading, deliberately not executed):** `app/db/session.py` builds the module-level `engine` at import from settings. With no `.env` the URL is the default `postgresql+psycopg://postgres:***@localhost:5432/vspl_material_management` (I printed the lazily created engine URL without connecting). `tests/test_health.py::test_health_endpoint_response_structure` calls `/api/v1/health` with no mock, and `check_database_connection()` runs `SELECT 1` through that engine. On this machine something else (another project's Postgres container) listens on `localhost:5432`, so an unpatched run can connect to an unrelated database using default credentials. With a `.env` present it would be whatever the file says (in the other checkout, the Supabase primary). The other health tests patch `check_database_connection`.

## Design (fail-closed)
1. **`conftest.py`:** before the app is imported, assign `DATABASE_URL = sqlite:///:memory:` (assignment, not `setdefault`) and remove `POSTGRES_*`. After importing the app, call `assert_safe_test_target(app.db.session.engine.url)`; a refusal aborts collection.
2. **`tests/isolation_guard.py` (new):** parses the URL (no substring matching on the full string). Allows only in-memory SQLite or exactly `127.0.0.1:55432/vspl_mm_test`. Refuses Supabase hosts, `localhost:5432` (the application default), `127.0.0.1:5434` (UAT sandbox), `127.0.0.1:5439`, `localhost` aliases for the test database, other hosts, file-based SQLite and unknown backends. Messages show host, port and database, never credentials.
3. **`tests/test_isolation_guard.py` (new, 16 tests):** 3 allowed and 10 refused URLs (including credential non-leak), the live application engine, `settings.sync_database_url`, and a subprocess test that exports a remote `DATABASE_URL` in the child's environment and shows the child run still targets a permitted database.
4. **`tests/test_config.py` (corrected `test_configuration_defaults`):** the PostgreSQL-default assertions now use a fresh `Settings(_env_file=None, DATABASE_URL=None)`, because the forced SQLite override would otherwise (legitimately) fail them. The `PROJECT_NAME` and `COSTING_START_DATE` assertions still use the real `settings` object. The hunk is separable if you prefer to review it alone.

## Results (all on a scratch copy of the worktree; the worktree itself was not modified)
- **Baseline (unpatched worktree, `DATABASE_URL` forced to SQLite in the shell so the default target was never used):** 897 passed, **1 failed** (`test_configuration_defaults`), 15 skipped.
- **Patched copy, fake remote `.env` (`db.fake-supabase.invalid`) present, no `DATABASE_URL` in the shell:** isolation and config tests 19 passed; **full suite 914 passed, 0 failed, 15 skipped** (897 + 1 fixed + 16 new).
- **Negative proof:** with the override line disabled in the copy, the run aborts at conftest import: `UnsafeTestDatabase: Refusing Supabase host in a test run`. The line was restored.
- `git apply --check` of the patch from the worktree root: exit code 0. `git diff --stat` in the worktree afterwards shows no modified tracked file; `tests/isolation_guard.py` does not exist in the worktree.
- The 15 skipped tests are the opt-in live-PostgreSQL tests (`TEST_POSTGRES_URL` unset). They were not run.

## AH-08 review (UAT guard; not modified, and not present in this worktree)
Reviewed in the other checkout's `app/core/auth.py` (lines 132 to 142, read-only): in `ENVIRONMENT=uat` the app refuses the production Supabase target, and otherwise accepts any URL string that merely **contains** `5434` or `vspl_mm_uat_sandbox`. Weaknesses: the match runs on the whole URL string (a password, query parameter or unrelated host containing those characters passes), and nothing checks the host. Recommended replacement: parse with `make_url` and require host `127.0.0.1` or `localhost`, port `5434` and database `vspl_mm_uat_sandbox`, reject Supabase hosts explicitly, and share one validator with the test guard. Separate change, separate approval.

## Remaining risks
- The guard covers pytest only. Running the application, scripts or Alembic against a wrong URL is unaffected.
- `Settings` has no application-level refusal in `ENVIRONMENT=test`; recommended as a second layer.
- The patch assumes the layout of this worktree. The other checkout needs its own patch (the earlier one), and the two checkouts' `conftest.py` files differ.
- The subprocess test adds about 3 seconds and nests a pytest run.
- Developers who relied on `.env` in tests will now always get SQLite.

## Confirmations
- **No real database was contacted** in this task: no Supabase, no primary, no sandbox, no `localhost:5432`. The engine URLs were printed from lazily created engines (no connect), the baseline used a forced SQLite URL, and the patched run used the forced SQLite URL. The only hostnames used were the non-resolving fake `db.fake-supabase.invalid` in scratch files.
- No migrations, transactions, approvals or ledger posts. No file in the worktree was modified; the only additions are the untracked report files under `docs/reports/`. Nothing was staged, committed, pushed, reset, stashed or discarded. `.env` files, seed files and the other checkout were not touched.
