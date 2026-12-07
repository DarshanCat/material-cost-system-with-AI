# Test isolation: proposed change for review (P0)

Status: **prepared and verified on a scratch copy; not applied to the real checkout.** The real files (`conftest.py` and the two test files) are unchanged, and nothing touched the primary database or the sandbox. Patch file: `PHASE_2B2M_TEST_ISOLATION_PROPOSED.patch` (same folder; 6 files, 281 lines). To apply it, run `git apply docs/reports/phase_2b2m/PHASE_2B2M_TEST_ISOLATION_PROPOSED.patch` from the repository root, in the CLI session (this session cannot write to the real checkout).

## What the change does
1. **`tests/conftest.py`:** before the application is imported, it sets `DATABASE_URL` to `sqlite:///:memory:` (assigned, never `setdefault`, so a value already exported in the shell cannot win) and removes the `POSTGRES_*` variables, so `backend/.env` can no longer decide the target. After importing the app it calls the guard on the real application engine (`app.db.session.engine`); if the target is not permitted, collection aborts and nothing runs.
2. **`tests/isolation_guard.py` (new):** `assert_safe_test_target(url)` parses the URL (no substring matching) and allows only in-memory SQLite or exactly `127.0.0.1:55432/vspl_mm_test`. It refuses anything with a Supabase host, the UAT sandbox (`127.0.0.1:5434`), the local non-production database (`127.0.0.1:5439`), `localhost` aliases, other hosts and file-based SQLite. Error messages contain host, port and database only, never credentials.
3. **`tests/test_isolation_guard.py` (new, 14 tests):** allowed and refused URLs, no credential leakage, the live application engine is a permitted target, and `settings.sync_database_url` is a permitted target.
4. **The two live-primary tests are removed from pytest** (`test_audit_findings_remediation.py` and `test_authoritative_costing_engine.py`), replaced by a comment pointing to the new script.
5. **`scripts/verify_primary_ledger_invariants.py` (new):** the same three invariants (43 ledger entries, 116,979.0000 mixed-UOM delta, revision 007) as an opt-in, read-only script. It never reads `.env`; it needs `PRIMARY_READONLY_URL` and `--confirm-read-only-primary`, runs in a read-only transaction, and prints host, port and database only.

## Verification (on a scratch copy of `backend/`, with a fake `.env` pointing at `db.fake-supabase.invalid`, no real credentials)
- **Before the patch:** the two live tests built their engine from that `.env` URL and tried to resolve the remote host. This demonstrates the root cause with a fake host.
- **After the patch:** the 14 isolation tests pass; they still pass when the shell exports a remote `DATABASE_URL`.
- **Negative proof:** with the override line disabled in the scratch copy, the run aborts at conftest import with `UnsafeTestDatabase: Refusing Supabase host in a test run` (the override line was restored afterwards).
- **Full suite on the copy:** 1293 passed and the two removed tests no longer fail; the other failures are the ones already known. Six extra failures appeared only because the scratch copy has no sibling `frontend/` folder and uses a fake `PROJECT_NAME` in its `.env` (file-not-found and a title mismatch); they are not caused by the patch. The suite was not re-run in the real checkout.
- `git apply --check` of the patch against untouched copies of the three real files reported no errors.

## Not covered by this change
- No application-level guard: `Settings` itself still accepts any URL in `ENVIRONMENT=test`. Recommended as a second layer (parse host, port and database); not included here.
- `test_configuration_defaults` (expects a PostgreSQL default) still fails when `DATABASE_URL` is forced; it needs rewriting to test the default without the override. Not changed.
- The UAT guard in `auth.py` (substring check, AH-08) is separate.
- The `pg_session_factory` fixture is unchanged; it already enforces the disposable PostgreSQL target.
- Behaviour when someone sets `TEST_POSTGRES_URL` is unchanged.

## Risks
`conftest.py` affects every test; a developer who relied on `.env` for tests will now always get SQLite; the removed tests need a replacement habit (run the script before and after sensitive work).

## Decisions for you
Approve applying the patch in the real checkout (via the CLI session); whether to add the application-level guard; whether the primary invariant script belongs in `backend/scripts/` (currently untracked).
