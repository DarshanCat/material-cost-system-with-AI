"""
OMS rejection notices and their rejection GRN.

POST  /oms-notices/decision           called by OMS only: the Planner's decision (conversion / melting)
POST  /oms-notices                    called by OMS only (Google service-account token, see app/core/service_auth.py).
GET   /oms-notices                    everyone who can read receipts: lots OMS reported as rejected, with their GRN once booked.
POST  /oms-notices/{id}/grn           Stores only (not even Admin): book the goods receipt of one lot (pieces counted + weight typed by hand).
POST  /oms-notices/grn-sync/retry     Stores: resend GRNs that OMS has not taken yet.
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.security import AuthenticatedUser, Permission, require_permission
from app.core.service_auth import require_oms_service
from app.db.session import get_db
from app.services import oms_status_sync
from app.services.oms_decision_service import RejectionDecisionIn, receive_decision
from app.services.oms_notice_service import (
    RejectionGrnIn,
    RejectionGrnOut,
    RejectionNoticeIn,
    RejectionNoticeOut,
    create_rejection_grn,
    list_notices,
    receive_notice,
)

router = APIRouter()


@router.post("", response_model=RejectionNoticeOut, status_code=status.HTTP_201_CREATED)
def post_notice(body: RejectionNoticeIn, response: Response, db: Session = Depends(get_db), _caller: str = Depends(require_oms_service)):
    """201 when stored, 200 when the same notice was already stored (safe to resend), 409 if the same MRB id differs."""
    row, created = receive_notice(db, body)
    if not created:
        response.status_code = status.HTTP_200_OK
    return row


@router.post("/decision")
def post_decision(body: RejectionDecisionIn, response: Response, db: Session = Depends(get_db), _caller: str = Depends(require_oms_service)):
    """
    The OMS Planner's decision for a rejected lot (called by OMS only). CONVERSION is recorded; MELTING also adds the lot's weight
    to stock. 201 stored, 200 already stored (safe to resend), 404 unknown lot, 409 GRN not booked / different decision already
    stored, 503 the melting stock item is not configured (nothing saved; OMS keeps it queued).
    """
    row, created = receive_decision(db, body)
    if not created:
        response.status_code = status.HTTP_200_OK
    else:
        response.status_code = status.HTTP_201_CREATED
    return {"mrb_id": body.mrb_id, "decision": row.decision, "stored": created, "in_melting_stock": row.notice.melting_stock is not None}


@router.get("", response_model=List[RejectionNoticeOut])
def get_notices(
    notice_status: Optional[str] = Query(default=None, alias="status"),
    limit: int = Query(default=200, ge=1, le=1000),
    db: Session = Depends(get_db),
    _user: AuthenticatedUser = Depends(require_permission(Permission.RECEIPT_READ)),
):
    return list_notices(db, notice_status, limit)


@router.post("/grn-sync/retry")
def retry_grn_sync(db: Session = Depends(get_db), _user: AuthenticatedUser = Depends(require_permission(Permission.RECEIPT_CREATE, admin_bypass=False))):
    """Resend every rejection GRN that OMS has not taken yet."""
    return {"sent": oms_status_sync.send_pending(db), "enabled": oms_status_sync.enabled()}


@router.post("/{notice_id}/grn", response_model=RejectionGrnOut, status_code=status.HTTP_201_CREATED)
def post_rejection_grn(
    notice_id: int,
    body: RejectionGrnIn,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission(Permission.RECEIPT_CREATE, admin_bypass=False)),
):
    grn = create_rejection_grn(db, notice_id, body, created_by=user.user_id)
    oms_status_sync.send_in_background(grn.id)   # never raises; a failure leaves the GRN pending for "Resend to OMS"
    return grn
