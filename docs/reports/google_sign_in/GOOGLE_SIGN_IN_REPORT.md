# Google sign-in and security layer: patches and results

Date: 2026-11-22. Two patches, **not applied**. Nothing was deployed and nothing in Google Cloud was touched. Edits to the main checkout are blocked from this session, so you apply the patches yourself.

## What was built
**Backend** (`GOOGLE_SIGN_IN_BACKEND.patch`: 6 files, `git apply --check` OK against the main checkout)
- New provider `AUTH_PROVIDER=iap` (`app/core/iap_auth.py`). It trusts only the signed token Google's Identity-Aware Proxy adds to each request (`X-Goog-IAP-JWT-Assertion`): signature checked against Google's published keys (ES256, by key id), issuer `https://cloud.google.com/iap`, audience equal to this service, not expired, and an e-mail present. The unsigned `X-Goog-Authenticated-User-*` headers are never read.
- The verified e-mail must be in an administrator list (`IAP_ROLE_MAP`) that assigns exactly one of the five roles. An e-mail that is not listed gets no access even if its Google sign-in works.
- Every failure means "not authenticated" (HTTP 401). A key-fetch failure, a broken configuration or an unknown key id never authenticates anyone, and unknown key ids cannot trigger unlimited key downloads.
- The service refuses to start with Google sign-in missing its audience or role list, or in production with the default secret.
- Hardening in `main.py` and `auth.py`: API documentation pages off in production, nosniff, no framing, no caching of API responses, HSTS in production, and the optional single-origin serving of the built frontend (unknown `/api` paths stay 404, files outside the frontend folder are never served). Credential login (`/auth/login`) now answers "not configured" unless the development provider is active, because the source contains built-in development passwords.
- Adds `PyJWT[crypto]` to `requirements.txt` (imported only when `iap` is used).

**Frontend** (`GOOGLE_SIGN_IN_FRONTEND.patch`: 4 files, `git apply --check` OK)
- In proxy mode the app reads the identity from the backend without a bearer token, shows a short "VSPL Account" panel instead of the role switcher and credential form, shows a clear message when a Google account has no role, and signs out through the proxy (`/_gcp_iap/clear_login_cookie`).

Apply order (the earlier `UI_ROLE_ALIGNMENT.patch` touches different files and applies cleanly alongside both):
```
cd "C:\VSPL_MM\Material managment system"
git apply --check <patch>   # then without --check; each of the three patches
```

## Test results (scratch copies of the current main checkout)
- New backend tests `tests/test_iap_auth.py`: **32 passed.** They cover a valid token, role and department mapping, wrong audience, wrong issuer, expired, missing claims, unlisted e-mail, unknown key, tampered payload, a token signed by another key, HS256 and `alg=none` tokens, spoofed Google headers, dev login and credential login refused in this mode, key-loader failure, key-refresh limiting, end-to-end role enforcement (a Stores user gets 403 on costing), startup validation, and the production hardening in a fresh interpreter.
- **Full backend suite, patched against unpatched baseline:** baseline 67 failed, 1405 passed, 16 skipped; patched 67 failed, **1437 passed**, 16 skipped. The failing tests are the same 48 distinct names in both runs, so the patch adds no failure and fixes none.
- New frontend tests `src/api/client.iap.test.ts`: 6 passed. Full frontend suite **68 of 68**, `tsc -b` clean, lint clean, production build built.

## Important finding about the current main checkout
The current main backend, with no patch applied, fails **67 tests (48 distinct names)**. Examples: 29 cases of `test_route_by_role_matrix`, the Admin-cannot-approve test, costing response-shape tests, `test_frontend_api_paths_match_backend_routes_exactly`, and the two tests that open the live database. This is the state of the working tree as other sessions are changing it; it needs attention before any release, whatever the sign-in design.

## Not done or not verified
- **The container image was not built or run.** Docker Desktop's engine was not running on this PC.
- **IAP itself was not exercised.** The tests use a generated test key in place of Google's keys; real behaviour (the audience value, `gcloud run deploy --iap`, the sign-out address) can only be confirmed in your project.
- Nothing was run against your Google account; the saved `gcloud` login has expired.
- The development passwords in the source are still there; the patch only stops them working with other providers.
- The frontend's 2-minute cache of `/api/v1/auth/status` means a change of sign-in mode can take up to two minutes to appear.
