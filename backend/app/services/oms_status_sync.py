"""MMS -> OMS: tell OMS that the rejection GRN of a lot is done (docs/oms-mms-contract.md, step 2).

Nothing is sent unless OMS_NOTICE_ENABLED and OMS_API_URL are set. Each GRN row is its own outbox entry
(oms_sync_status PENDING -> SENT). A failed send stays PENDING with the reason, and is retried by `send_pending`
(the "Resend to OMS" button). An OMS outage never blocks or undoes the GRN.
"""

import json
import logging
import threading
import urllib.error
import urllib.request
from datetime import datetime, timezone
from typing import Any, Callable, Dict, Optional

from sqlalchemy.orm import Session, joinedload

from app.core.config import settings
from app.models.oms_notice import OmsRejectionGrn

logger = logging.getLogger("vspl.oms_sync")
GRN_PATH = "/api/v1/integrations/mms/rejection-grn"

TokenProvider = Callable[[str], str]


def _google_token(audience: str) -> str:
    from google.auth.transport.requests import Request
    from google.oauth2 import id_token
    return id_token.fetch_id_token(Request(), audience)


_token_provider: TokenProvider = _google_token
_spawn: Callable[[Callable[[], None]], None] = lambda fn: threading.Thread(target=fn, daemon=True).start()


def set_token_provider(fn: Optional[TokenProvider]) -> None:
    global _token_provider
    _token_provider = fn or _google_token


def set_spawner(fn: Optional[Callable[[Callable[[], None]], None]]) -> None:
    global _spawn
    _spawn = fn or (lambda f: threading.Thread(target=f, daemon=True).start())


def enabled() -> bool:
    return bool(settings.OMS_NOTICE_ENABLED and (settings.OMS_API_URL or "").strip())


def _body(g: OmsRejectionGrn) -> Dict[str, Any]:
    n = g.notice
    return {
        "mrb_id": n.mrb_id, "mrb_number": n.mrb_number, "grn_number": g.grn_number,
        "pieces_notified": n.pieces, "pieces_received": g.pieces_received, "weight_kg": str(g.weight_kg),
        "remarks": g.remarks, "created_by": g.created_by, "created_at": g.created_at.isoformat() if g.created_at else None,
    }


def _post(body: Dict[str, Any]) -> Optional[str]:
    """POST one GRN to OMS. None on success, else a short reason. Never raises."""
    try:
        base = (settings.OMS_API_URL or "").rstrip("/")
        audience = (settings.OMS_API_AUDIENCE or base).strip()
        if not base:
            return "OMS_API_URL is not configured."
        token = _token_provider(audience)
        req = urllib.request.Request(
            base + GRN_PATH, data=json.dumps(body).encode("utf-8"), method="POST",
            headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json", "Accept": "application/json"})
        with urllib.request.urlopen(req, timeout=settings.OMS_API_TIMEOUT_SECONDS) as resp:
            return None if 200 <= resp.status < 300 else f"OMS answered {resp.status}."
    except urllib.error.HTTPError as e:
        try:
            detail = json.loads(e.read().decode("utf-8")).get("detail")
        except Exception:
            detail = None
        return f"OMS answered {e.code}" + (f": {str(detail)[:200]}" if detail else ".")
    except Exception as e:
        return f"Could not reach OMS: {str(e)[:200]}"


def send_pending(db: Session, grn_id: Optional[int] = None) -> int:
    """Send every GRN OMS has not taken yet, oldest first. Returns how many OMS took."""
    if not enabled():
        return 0
    q = db.query(OmsRejectionGrn).options(joinedload(OmsRejectionGrn.notice)).filter(OmsRejectionGrn.oms_sync_status == "PENDING")
    if grn_id is not None:
        q = q.filter(OmsRejectionGrn.id == grn_id)
    sent = 0
    for g in q.order_by(OmsRejectionGrn.id.asc()).all():
        err = _post(_body(g))
        g.oms_sync_attempts = (g.oms_sync_attempts or 0) + 1
        if err is None:
            g.oms_sync_status, g.oms_synced_at, g.oms_sync_error = "SENT", datetime.now(timezone.utc), None
            sent += 1
        else:
            g.oms_sync_error = err[:500]
    try:
        db.commit()
    except Exception:
        db.rollback()
    return sent


def send_in_background(grn_id: int) -> None:
    """Fire-and-forget after the GRN is committed. A failure leaves the GRN PENDING; it never reaches the caller."""
    if not enabled():
        return

    def work():
        try:
            from app.db.session import SessionLocal
            with SessionLocal() as db:
                send_pending(db, grn_id)
        except Exception:
            logger.exception("OMS GRN sync failed (it stays pending)")

    try:
        _spawn(work)
    except Exception:
        logger.exception("could not start the OMS GRN sync (it stays pending)")
