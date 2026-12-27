"""Saved delivery addresses of the authenticated user."""

import uuid

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User
from app.schemas.account import AddressIn, AddressOut
from app.services import address_service
from app.services.address_service import AddressError

router = APIRouter(prefix="/api/v1/addresses", tags=["addresses"])


def _run(action):
    try:
        return action()
    except AddressError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from None


@router.get("", response_model=list[AddressOut])
def list_addresses(
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    return address_service.list_addresses(db, current_user)


@router.post("", response_model=AddressOut, status_code=201)
def create_address(
    body: AddressIn,
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    return _run(lambda: address_service.create_address(db, current_user, body.model_dump()))


@router.put("/{address_id}", response_model=AddressOut)
def update_address(
    address_id: uuid.UUID, body: AddressIn,
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    return _run(lambda: address_service.update_address(db, current_user, address_id, body.model_dump()))


@router.post("/{address_id}/default", status_code=204)
def set_default(
    address_id: uuid.UUID,
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    _run(lambda: address_service.set_default(db, current_user, address_id))
    return Response(status_code=204)


@router.delete("/{address_id}", status_code=204)
def delete_address(
    address_id: uuid.UUID,
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    _run(lambda: address_service.delete_address(db, current_user, address_id))
    return Response(status_code=204)
