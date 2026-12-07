# Phase 2B-2M: test isolation review

No test configuration was changed.

## Root cause (confirmed)
- `tests/conftest.py` sets `ENVIRONMENT`, `AUTH_PROVIDER` and `SECRET_KEY` before importing the app, and builds an in-memory SQLite engine for its own fixtures. It does **not** set `DATABASE_URL`.
- `app/db/session.py` creates the module-level `engine` and `SessionLocal` at import time from `settings.sync_database_url`, which reads `backend/.env`. That file currently resolves to the Supabase primary database (host `aws-0-ap-southeast-2.pooler.supabase.com`, `ENVIRONMENT=development`).
- The `get_db` override in `conftest.py` only affects requests made through the test client. Two tests call `SessionLocal()` directly: `test_live_primary_database_ledger_invariants_preserved` (`test_audit_findings_remediation.py:580`) and `test_live_primary_database_ledger_invariants` (`test_authoritative_costing_engine.py:286`). Without an environment override they open a session on the primary database and run `SELECT count`, `SUM` and `alembic_version` queries.
- Both are read-only queries and neither wrote anything, but a test run connects to the production data store by default. I never ran them without a `DATABASE_URL=sqlite` override.
- Also: a session fixture `pg_session_factory` for live PostgreSQL tests already enforces host, port and database (127.0.0.1:55432/vspl_mm_test), so the pattern exists; it is just not applied to `SessionLocal`.

## Recommended fail-closed isolation (not implemented)
1. **Force the target in `conftest.py` before importing the app:** set `DATABASE_URL` to an in-memory SQLite URL (or the explicit disposable PostgreSQL test URL), so `.env` can never be consulted.
2. **Validate after import:** an autouse session fixture asserts `engine.url` is SQLite or exactly `127.0.0.1:55432/vspl_mm_test`, and fails the whole run otherwise. Reject any host containing `supabase` and any non-loopback host.
3. **Guard in application code:** when `ENVIRONMENT == "test"`, `Settings` refuses a remote host (a parsed host, port and database check, not a substring match; the UAT guard in `auth.py` uses a substring match, see AH-08).
4. **Move the two "live primary" tests out of pytest** into an opt-in script that requires an explicit flag and prints the target, because a unit test run should never touch the primary.
5. **Document the command** (working directory and environment) in the repository, since the graph test depends on the working directory.

## Regression tests for the isolation itself
- A test that sets a Supabase-looking `DATABASE_URL` and asserts the run aborts.
- A test that `SessionLocal().get_bind().url` is local in every run.
- A test that removing `DATABASE_URL` from the environment still does not fall back to `.env`.

## Risks of implementing
Changing `conftest.py` affects every test; the two live tests would need rewriting against fixtures; the opt-in primary-invariant script must stay read-only.

**Confirmed:** the mechanism. **Not demonstrated:** an actual connection to the primary from the test run (deliberately avoided).
