# MES (vspl-mes): security findings and hardening patch

Date: 2026-11-23. Source reviewed: `C:\VSPL\manufacturing-engineering` (read only). Nothing deployed yet.
Patch: `MES_SECURITY_HARDENING.patch` (diff of a scratch copy against your checkout; paths start with `mes_base/` and `mes_src/`).

## What MES already had
Native e-mail and password sign-in, admin-created users with a generated temporary password, a forced-change screen, an Admin
user screen. So no new login system was added; the existing one was hardened.

## Findings in the existing code
1. **CRITICAL: a fixed administrator password was in the source and was re-applied at every start.** `bootstrap_admins`
   (in `app/services/user_service.py`) created two administrator accounts with a password written in the code, and on every
   start-up reset their password to it, re-activated them and gave back the Admin role. Anyone who has ever seen the source
   or its git history could sign in as administrator to the public service. The old test suite asserted this.
2. A signed-in token was trusted for 7 days without checking the user record: a deactivated or deleted person, or a role
   change, did not take effect until the token expired.
3. The forced password change was only a browser redirect; the server did not enforce it.
4. No protection against password guessing; password hashing used 100,000 rounds.
5. Cloud Run ran with `ENVIRONMENT=development`, `CORS_ORIGINS=*` and `DEBUG` on, which exposes the interactive API pages.
6. No security headers; an administrator could deactivate or delete themselves or the last administrator; any text was
   accepted as a role when creating a user; a token that matched no verifier produced 503 instead of 401.
7. A second copy of MES may be deployed on Vercel (`vercel.json`) with the same source.

## What the patch changes
- Removed every password from the source. First administrators are created only if missing, from `BOOTSTRAP_ADMIN_EMAILS` and a
  secret `BOOTSTRAP_ADMIN_PASSWORD`, with a forced change. Start-up never modifies an existing account.
- Tokens issued by the app are checked against the live user record on every request: deactivation, deletion, role changes and
  a pending password change apply at once; roles come from the record, not from the token. Lifetime 8 hours (was 7 days).
- A temporary password allows only `/auth/me` and `/auth/change-password`; everything else answers 403.
- Lock-out after 5 wrong passwords for an account (15 minutes), identical answer to a wrong password, equal timing for unknown
  e-mails; hashes use 600,000 rounds and old hashes are upgraded at sign-in.
- New passwords need 10+ characters with upper case, lower case and a number, and must differ from the current one.
- Production refuses to start with a weak `SECRET_KEY`, CORS `*`, `AUTH_REQUIRED=false` or `DEBUG=true`; API docs are off in
  production; security headers on the API and the web pages; CORS no longer combines credentials with `*`.
- Admin safeguards: cannot deactivate or delete yourself or the last administrator; role names are validated.
- New one-off tool `app/maintenance/set_temp_password.py` to replace the known password of existing accounts.

## Tests
- 27 new tests (`tests/test_security_hardening.py`) pass: no passwords in source, hashing and policy, tokens, directory checks,
  forced change, lock-out, admin safeguards, bootstrap, production guard, headers.
- Existing tests that do not need a database: same results as the unmodified code (177 passed; the 14 that fail also fail
  on the unmodified code because no test PostgreSQL is running here).
- `tests/test_auth_admin.py` was rewritten for the new behaviour but could **not be run** (it needs the local test PostgreSQL).

## To do after deploying
- Replace the known password on the two existing administrator accounts (the tool above); anyone who knew it could have created
  other accounts: review the user list. Consider rotating `MES_SECRET_KEY` (signs out everyone).
- Check the Vercel copy of MES; if it is live, remove or update it. Change that password anywhere else it is used.
- Uploaded documents are stored on the container disk (`DOCUMENT_STORAGE_BACKEND=local`) and are lost when an instance restarts.
- MES shares the Cloud SQL instance `vspl-oms-db` with OMS (its own database `vspl_mes`).
