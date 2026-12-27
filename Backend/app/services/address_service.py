"""Saved delivery addresses.

The default address is mirrored into the profile (address, locality, city),
which checkout, search and the assistant already read.
"""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.account import UserAddress
from app.models.user import User
from app.services import location_service, user_service

MAX_ADDRESSES = 10


class AddressError(Exception):
    def __init__(self, message: str, status_code: int = 400):
        super().__init__(message)
        self.message = message
        self.status_code = status_code


def list_addresses(session: Session, user: User) -> list[UserAddress]:
    return list(session.scalars(
        select(UserAddress)
        .where(UserAddress.user_id == user.id)
        .order_by(UserAddress.is_default.desc(), UserAddress.created_at)
    ))


def _lock(session: Session, user: User) -> None:
    """Serialize one user's address changes, so there is never a second default."""
    session.execute(select(User.id).where(User.id == user.id).with_for_update())


def _owned(session: Session, user: User, address_id: uuid.UUID) -> UserAddress:
    address = session.scalar(select(UserAddress).where(
        UserAddress.id == address_id, UserAddress.user_id == user.id))
    if address is None:
        raise AddressError("Address not found", 404)
    return address


def _sync_profile(session: Session, user: User, address: UserAddress | None) -> None:
    profile = user_service.get_or_create_profile(session, user)
    if address is None:
        profile.address = None
        return
    if (profile.city, profile.locality) != (address.city, address.locality):
        # coordinates belonged to the previous place
        profile.latitude = profile.longitude = None
    profile.address = address.address_line
    profile.city = address.city
    profile.locality = address.locality


def _make_default(session: Session, user: User, address: UserAddress) -> None:
    for other in list_addresses(session, user):
        if other.is_default and other.id != address.id:
            other.is_default = False
    session.flush()  # clear the old default before setting the new one
    address.is_default = True
    _sync_profile(session, user, address)


def _check_city(session: Session, data: dict) -> None:
    city = location_service.canonical_city(session, data["city"])
    if city is None:
        raise AddressError("We have no restaurants in that city.", 422)
    data["city"] = city


def create_address(session: Session, user: User, data: dict) -> UserAddress:
    _check_city(session, data)
    # the profile may need creating, which commits: do it before locking
    user_service.get_or_create_profile(session, user)
    _lock(session, user)
    count = session.scalar(select(func.count(UserAddress.id)).where(
        UserAddress.user_id == user.id)) or 0
    if count >= MAX_ADDRESSES:
        raise AddressError(f"You can save up to {MAX_ADDRESSES} addresses", 409)
    make_default = data.pop("make_default", False) or count == 0
    address = UserAddress(user_id=user.id, is_default=False, **data)
    session.add(address)
    session.flush()
    if make_default:
        _make_default(session, user, address)
    session.commit()
    return address


def update_address(session: Session, user: User, address_id: uuid.UUID, data: dict) -> UserAddress:
    _check_city(session, data)
    user_service.get_or_create_profile(session, user)
    _lock(session, user)
    address = _owned(session, user, address_id)
    make_default = data.pop("make_default", False)
    for field, value in data.items():
        setattr(address, field, value)
    if make_default or address.is_default:
        _make_default(session, user, address)
    session.commit()
    return address


def set_default(session: Session, user: User, address_id: uuid.UUID) -> None:
    user_service.get_or_create_profile(session, user)
    _lock(session, user)
    _make_default(session, user, _owned(session, user, address_id))
    session.commit()


def delete_address(session: Session, user: User, address_id: uuid.UUID) -> None:
    user_service.get_or_create_profile(session, user)
    _lock(session, user)
    address = _owned(session, user, address_id)
    was_default = address.is_default
    session.delete(address)
    session.flush()
    if was_default:
        remaining = list_addresses(session, user)
        if remaining:
            _make_default(session, user, remaining[0])
        else:
            _sync_profile(session, user, None)
    session.commit()
