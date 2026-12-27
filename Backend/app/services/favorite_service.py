"""A user's saved restaurants and dishes."""

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session, selectinload

from app.models.account import Favorite
from app.models.restaurant import Dish
from app.models.user import User
from app.services.dish_service import resolve_dish
from app.services.restaurant_service import resolve_restaurant

_KINDS = {"restaurants": (resolve_restaurant, "restaurant_id"),
          "dishes": (resolve_dish, "dish_id")}


def list_favorites(session: Session, user: User) -> tuple[list, list]:
    """(restaurants, dishes), newest first."""
    rows = session.scalars(
        select(Favorite)
        .where(Favorite.user_id == user.id)
        .options(selectinload(Favorite.restaurant),
                 selectinload(Favorite.dish).selectinload(Dish.restaurant))
        .order_by(Favorite.created_at.desc())
    ).all()
    return ([f.restaurant for f in rows if f.restaurant],
            [f.dish for f in rows if f.dish])


def set_favorite(session: Session, user: User, kind: str, ref: str, saved: bool) -> bool:
    """Save or remove one favorite; repeating either is harmless.

    False when the restaurant or dish does not exist.
    """
    resolve, column = _KINDS[kind]
    target = resolve(session, ref)
    if target is None:
        return False
    if saved:
        session.execute(
            insert(Favorite)
            .values(user_id=user.id, **{column: target.id})
            .on_conflict_do_nothing()
        )
    else:
        session.execute(delete(Favorite).where(
            Favorite.user_id == user.id, getattr(Favorite, column) == target.id))
    session.commit()
    return True
