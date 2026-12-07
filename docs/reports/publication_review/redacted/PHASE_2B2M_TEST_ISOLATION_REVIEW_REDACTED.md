> **[REDACTED DRAFT — FOR MANAGEMENT REVIEW ONLY]**  
> **Original File:** `docs/reports/phase_2b2m/PHASE_2B2M_TEST_ISOLATION_REVIEW.md`  
> **Classification:** `NEEDS_APPROVAL` | **Draft Recommendation:** `APPROVAL_REQUIRED`

# Phase 2B-2M: Test Isolation Review [Redacted Draft]

## Confirmed Root Cause
- Prior to Phase 2B-2M remediation, `tests/conftest.py` set `ENVIRONMENT`, `AUTH_PROVIDER`, and `SECRET_KEY`, but did **not** force `DATABASE_URL` before importing `app.db.session`.
- Consequently, module-level `engine` and `SessionLocal` read `[REDACTED: environment file database URL pointing to primary managed PostgreSQL host]`.
- Any test invoking `SessionLocal()` directly (or invoking `/api/v1/health` without an environment override) risked hitting a configured/default PostgreSQL endpoint instead of an isolated test target.

## Recommended Controls (Implemented in Phase 2B-2M Patch)
1. Force `DATABASE_URL = sqlite:///:memory:` (and clear `POSTGRES_*`) in `conftest.py` before app import.
2. Validate `app.db.session.engine.url` post-import via structured URL parsing (`isolation_guard.py`), allowing only in-memory SQLite or the designated local isolated PostgreSQL test target, rejecting remote/non-test hosts without leaking credentials.
3. Add regression tests (`test_isolation_guard.py`) covering allowed/refused URLs and subprocess environment overrides.
4. Recommend adding a complementary runtime startup guard in `Settings` / `auth.py` and converting live primary-invariant checks into opt-in read-only tooling.
