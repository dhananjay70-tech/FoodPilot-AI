"""Order tracking endpoints."""

import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.tracking import (
    PartnerAssignment, PickupDone, Position, RiderPosition, StatusChange, TrackingOut,
)
from app.services import tracking_service
from app.services.tracking_service import TrackingError

router = APIRouter(prefix="/api/v1/orders/{order_id}/tracking", tags=["tracking"])


def _run(action, *args):
    try:
        return action(*args)
    except TrackingError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from None


def _view(db: Session, user: User, order_id: uuid.UUID) -> dict:
    data = _run(tracking_service.snapshot, db, user, order_id)
    # give the connection back before waiting on the routing server
    db.close()
    return tracking_service.describe(data)


@router.get("", response_model=TrackingOut)
def get_tracking(order_id: uuid.UUID, user: User = Depends(get_current_user),
                 db: Session = Depends(get_db)) -> dict:
    return _view(db, user, order_id)


@router.put("/destination", response_model=TrackingOut)
def set_destination(order_id: uuid.UUID, body: Position, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)) -> dict:
    """The customer's own delivery point, until the order is picked up."""
    _run(tracking_service.set_destination, db, user, order_id, body.lat, body.lng)
    return _view(db, user, order_id)


@router.post("/partner", status_code=204)
def assign_partner(order_id: uuid.UUID, body: PartnerAssignment, user: User = Depends(get_current_user),
                   db: Session = Depends(get_db)) -> None:
    """Admin only."""
    _run(tracking_service.assign_partner, db, user, order_id, body.partner_user_id,
         body.partner_name, body.partner_phone, body.vehicle_type, body.restaurant_ids)


@router.post("/location")
def update_location(order_id: uuid.UUID, body: RiderPosition, user: User = Depends(get_current_user),
                    db: Session = Depends(get_db)) -> dict:
    """An assigned delivery partner (or an admin) reports the rider's position."""
    at = _run(tracking_service.update_location, db, user, order_id, body.lat, body.lng,
              body.partner_user_id)
    return {"updated_at": at}


@router.post("/pickup", status_code=204)
def pick_up(order_id: uuid.UUID, body: PickupDone, user: User = Depends(get_current_user),
            db: Session = Depends(get_db)) -> None:
    """One restaurant's food has been collected (its partner, or an admin)."""
    _run(tracking_service.pick_up, db, user, order_id, body.restaurant_id)


@router.post("/status", status_code=204)
def update_status(order_id: uuid.UUID, body: StatusChange, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)) -> None:
    """Move an order forward (admin; partners may mark pickup and delivery)."""
    _run(tracking_service.update_status, db, user, order_id, body.status)
