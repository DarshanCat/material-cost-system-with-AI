"""
Service-to-service sign-in for OMS (and later other systems) calling MMS.

The caller is a Google service account. It sends a Google-signed ID token (`Authorization: Bearer <token>`) whose audience
is this service. We accept it only when the signature verifies, the audience matches, the token is not expired, the e-mail
is verified and equals the one configured caller. No passwords or shared secrets cross between the systems.
Missing configuration answers 503 (nothing is accepted); a bad or missing token answers 401.
"""

from __future__ import annotations

import logging
from typing import Any, Callable, Mapping

from fastapi import HTTPException, Request, status

from app.core.config import settings

logger = logging.getLogger("vspl.auth.service")

GOOGLE_ISSUERS = ("accounts.google.com", "https://accounts.google.com")

# (token, audience) -> claims; raises on any failure. Replaced in tests.
Verifier = Callable[[str, str], Mapping[str, Any]]


def _google_verifier(token: str, audience: str) -> Mapping[str, Any]:
    from google.auth.transport import requests as google_requests
    from google.oauth2 import id_token

    return id_token.verify_oauth2_token(token, google_requests.Request(), audience=audience)


_verifier: Verifier = _google_verifier


def set_verifier(fn: Verifier | None) -> None:
    """Test hook."""
    global _verifier
    _verifier = fn or _google_verifier


def _unauthorized(detail: str) -> HTTPException:
    return HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=detail, headers={"WWW-Authenticate": "Bearer"})


def require_oms_service(request: Request) -> str:
    """Dependency for the OMS notice endpoint. Returns the verified caller e-mail."""
    caller = (settings.OMS_NOTICE_CALLER_EMAIL or "").strip().lower()
    audience = (settings.OMS_NOTICE_AUDIENCE or "").strip()
    if not settings.OMS_NOTICE_ENABLED or not caller or not audience:
        raise HTTPException(status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail="OMS notices are not configured.")
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer ") or not header[7:].strip():
        raise _unauthorized("Service token required.")
    try:
        claims = _verifier(header[7:].strip(), audience)
    except Exception:
        logger.warning("OMS service token rejected (signature, audience or expiry)")
        raise _unauthorized("Invalid service token.")
    if claims.get("iss") not in GOOGLE_ISSUERS or not claims.get("email_verified") \
            or str(claims.get("email", "")).strip().lower() != caller:
        logger.warning("OMS service token rejected (caller not allowed)")
        raise _unauthorized("Invalid service token.")
    return caller
