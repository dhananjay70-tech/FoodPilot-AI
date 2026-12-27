"""Favorites — the authenticated user's saved restaurants and dishes."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routes.dishes import _dish_out
from app.core.database import get_db
from app.models.user import User
from app.schemas.account import FavoriteDishOut, FavoritesOut
from app.schemas.commerce import RestaurantOut
from app.services import favorite_service

router = APIRouter(prefix="/api/v1/favorites", tags=["favorites"])


@router.get("", response_model=FavoritesOut)
def list_favorites(
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> FavoritesOut:
    restaurants, dishes = favorite_service.list_favorites(db, current_user)
    return FavoritesOut(
        restaurants=[RestaurantOut.model_validate(r) for r in restaurants],
        dishes=[FavoriteDishOut(**_dish_out(d).model_dump())
                for d in dishes],
    )


def _set(db: Session, user: User, kind: str, ref: str, saved: bool) -> Response:
    if not favorite_service.set_favorite(db, user, kind, ref, saved):
        raise HTTPException(status_code=404, detail="Not found")
    return Response(status_code=204)


@router.put("/{kind}/{ref}", status_code=204)
def save_favorite(
    kind: Literal["restaurants", "dishes"], ref: str,
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> Response:
    return _set(db, current_user, kind, ref, True)


@router.delete("/{kind}/{ref}", status_code=204)
def remove_favorite(
    kind: Literal["restaurants", "dishes"], ref: str,
    current_user: User = Depends(get_current_user), db: Session = Depends(get_db),
) -> Response:
    return _set(db, current_user, kind, ref, False)
