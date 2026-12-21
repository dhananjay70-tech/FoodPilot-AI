from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models.user import User, UserProfile
from app.schemas.auth import ProfileResponse, ProfileUpdate
from app.services import user_service

router = APIRouter(prefix="/api/v1/profile", tags=["profile"])


def _profile_response(profile: UserProfile) -> ProfileResponse:
    return ProfileResponse(
        user_id=profile.user_id,
        full_name=profile.full_name,
        phone=profile.phone,
        address=profile.address,
        city=profile.city,
        diet=profile.diet,
        allergens=profile.allergens,
        budget=profile.budget,
        dietary_preferences=profile.dietary_preferences,
        created_at=profile.created_at,
        updated_at=profile.updated_at,
    )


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
    for field, value in updates.items():
        setattr(profile, field, value)
    db.commit()
    db.refresh(profile)
    return _profile_response(profile)
