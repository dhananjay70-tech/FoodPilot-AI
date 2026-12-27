from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.account import UserAddress
from app.models.user import User, UserProfile
from app.schemas.auth import ProfileResponse, ProfileUpdate
from app.services import location_service, user_service

router = APIRouter(prefix="/api/v1/profile", tags=["profile"])


def _profile_response(profile: UserProfile) -> ProfileResponse:
    return ProfileResponse(
        user_id=profile.user_id,
        full_name=profile.full_name,
        phone=profile.phone,
        address=profile.address,
        city=profile.city,
        locality=profile.locality,
        latitude=profile.latitude,
        longitude=profile.longitude,
        diet=profile.diet,
        allergens=profile.allergens,
        budget=profile.budget,
        dietary_preferences=profile.dietary_preferences,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


def _apply_city(db: Session, profile: UserProfile, updates: dict[str, Any]) -> None:
    """Accept only a city with restaurants, and drop what belonged to the old one."""
    if updates["city"] and updates["city"].strip():
        city = location_service.canonical_city(db, updates["city"])
        if city is None:
            raise HTTPException(status_code=422, detail="We have no restaurants in that city.")
        updates["city"] = city
    else:
        updates["city"] = None
    if updates["city"] == profile.city:
        return
    sent = set(updates)
    for field in ("locality", "latitude", "longitude"):
        updates.setdefault(field, None)
    if "address" in updates:
        return
    # A copy of a saved address in another city must not follow to this one.
    # Text that is not saved anywhere else is kept: clearing it would lose it.
    saved = db.scalars(select(UserAddress).where(UserAddress.user_id == profile.user_id)).all()
    if not profile.address or any(a.address_line == profile.address for a in saved):
        here = sorted((a for a in saved if a.city == updates["city"]),
                      key=lambda a: not a.is_default)
        updates["address"] = here[0].address_line if here else None
        if "locality" not in sent:
            updates["locality"] = here[0].locality if here else None


@router.get("", response_model=ProfileResponse)
def get_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    profile = user_service.get_or_create_profile(db, current_user)
    return _profile_response(profile)


@router.put("", response_model=ProfileResponse)
def update_profile(
    payload: ProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> ProfileResponse:
    profile = user_service.get_or_create_profile(db, current_user)
    updates: dict[str, Any] = payload.model_dump(exclude_unset=True)
    if "city" in updates:
        _apply_city(db, profile, updates)
    for field, value in updates.items():
        setattr(profile, field, value)
    db.commit()
    db.refresh(profile)
    return _profile_response(profile)
