"""
Conversion material for OMS.

GET   /integration/oms/conversion-stock                 OMS only (service-account token): pieces available per item and GRN lot.
POST  /integration/oms/reservations                     OMS only: hold pieces of a lot for a work order and OAR (safe to resend).
GET   /integration/oms/reservations                     OMS only: status of reservations (RESERVED / ISSUED / CANCELLED).
POST  /integration/oms/reservations/{id}/cancel         OMS only: release reserved pieces, reason required.
GET   /conversion-reservations                          Stores and readers: reservations waiting to be issued.
POST  /conversion-reservations/{id}/issue               Stores: issue exactly the reserved pieces (posts a normal issue slip).
"""

from typing import List, Optional

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.core.security import AuthenticatedUser, Permission, require_permission
from app.core.service_auth import require_oms_service
from app.db.session import get_db
from app.schemas.conversion_stock import (
    ConversionStockResponse,
    ReservationCancelIn,
    ReservationIn,
    ReservationIssueIn,
    ReservationOut,
)
from app.services import conversion_reservation_service as svc
from app.services.conversion_stock_service import get_conversion_stock

oms_router = APIRouter()
stores_router = APIRouter()


@oms_router.get("/conversion-stock", response_model=ConversionStockResponse)
def conversion_stock(db: Session = Depends(get_db), _caller: str = Depends(require_oms_service)):
    return get_conversion_stock(db)


@oms_router.post("/reservations", response_model=List[ReservationOut], status_code=status.HTTP_201_CREATED)
def post_reservation(body: ReservationIn, response: Response, db: Session = Depends(get_db), caller: str = Depends(require_oms_service)):
    """201 when stored, 200 when the same reservation already exists, 404 unknown part or lot, 409 not enough pieces."""
    rows, created = svc.create_reservations(db, body, caller)
    if not created:
        response.status_code = status.HTTP_200_OK
    return [svc.serialize(db, r) for r in rows]


@oms_router.get("/reservations", response_model=List[ReservationOut])
def get_reservations_for_oms(oms_wo_id: Optional[str] = Query(None), db: Session = Depends(get_db), _caller: str = Depends(require_oms_service)):
    return svc.list_reservations(db, oms_wo_id=oms_wo_id)


@oms_router.post("/reservations/{reservation_id}/cancel", response_model=ReservationOut)
def cancel_from_oms(reservation_id: int, body: ReservationCancelIn, db: Session = Depends(get_db), caller: str = Depends(require_oms_service)):
    return svc.serialize(db, svc.cancel_reservation(db, reservation_id, body.reason, caller))


@stores_router.get("", response_model=List[ReservationOut])
def list_for_stores(
    reservation_status: Optional[str] = Query(None, alias="status"),
    db: Session = Depends(get_db),
    _user: AuthenticatedUser = Depends(require_permission(Permission.ISSUE_READ)),
):
    return svc.list_reservations(db, status_filter=reservation_status)


@stores_router.post("/{reservation_id}/issue", response_model=ReservationOut)
def issue_from_stores(
    reservation_id: int,
    body: ReservationIssueIn,
    db: Session = Depends(get_db),
    user: AuthenticatedUser = Depends(require_permission(Permission.ISSUE_CREATE)),
):
    return svc.serialize(db, svc.issue_reservation(db, reservation_id, body.receiving_department_id, body.issue_date, user.user_id))
