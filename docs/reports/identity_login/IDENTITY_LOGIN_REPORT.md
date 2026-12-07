# Admin-managed sign-in (Identity Platform) and the MMS deployment

Date: 2026-11-22. Deployed to project `vspl-mms-prod` (Cloud Run service `vspl-mms`, region asia-south1).

## What it does
- Sign-in is by e-mail and password through Google Identity Platform. Public sign-up is off; the Admin creates users.
- Admin screen (module "User Management", Admin only): create a user with a temporary password shown once; approve or reject people who signed in without being registered (Pending); change role; disable/enable; reset password; recent activity log.
- A new person without a record is Pending and has no access until an Admin approves them and picks a role.
- Temporary and reset passwords force a password change at first login. The server checks that the password really changed (Identity Platform `passwordUpdatedAt`), so the screen cannot be skipped.
- The user record in the database (`app_users`) is the authority on every request: disabling takes effect at once.
- Admins cannot change, disable or reset their own account.
- Microsoft sign-in: the backend and screens are prepared, the button stays off (`MICROSOFT_SIGNIN_ENABLED=false`) until IT provides a Microsoft Entra app registration.

## Deployed settings (names only)
`AUTH_PROVIDER=identity`, `IDENTITY_PROJECT_ID`, secrets `vspl-identity-api-key`, `vspl-bootstrap-admins`, `vspl-secret-key`, `vspl-database-url`, `vspl-allowed-origins`. Cloud Run is public (`--allow-unauthenticated`, IAP off); every API route still requires a verified token and an active user. The web API key is restricted to the app address and to the Identity Toolkit and Secure Token APIs. Password policy: at least 10 characters with upper case, lower case and a number.

## Verified
- Backend: 29 new tests (`backend/tests/test_identity_auth.py`) pass; frontend 112 of 112; type check and build clean.
- Live: a real Identity Platform token is accepted (role Admin), business routes and the user list answer 401 until the temporary password is replaced, `/docs` is not served, security headers are present, the API key is refused without the app's referrer.
- Not tested in a signed-in browser session: the Users screen, approval and create-user flows against the live service.

## Fixes made only in the deployed copy (apply to the main checkout too)
1. `backend/app/services/duplicate_detector.py`: missing `Any` import (the app could not start).
2. `backend/app/api/v1/endpoints/material_returns.py`: removed `Base.metadata.create_all` at import (it created tables outside Alembic).
3. Migration 010 revision id shortened to `010_item_reconciliation_cat` (the original is longer than the 32-character `alembic_version` column); migrations 009 to 012 copied from `migrations/proposed/`; new migration `013_app_users`.
4. `tests/test_security_routes.py`: new routes classified.
All of these are in `IDENTITY_LOGIN_AND_DEPLOY_FIXES.patch` (diff of the deployed tree against the main checkout plus the three earlier patches; paths start with `base/` and `new/`).

## Open
- Microsoft sign-in needs the Entra app registration (tenant ID, client ID, client secret).
- The role rules (QA-05, QA-06) are still undecided; the demo data is still bundled in the frontend.
- OMS, TMS and DC are untouched; a shared directory across the four apps is future work.
