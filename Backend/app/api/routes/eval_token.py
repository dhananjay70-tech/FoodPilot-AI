from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.security import create_access_token
from app.schemas.eval_token import EvalTokenRequest, EvalTokenResponse
from app.services import user_service

router = APIRouter(prefix="/api/eval", tags=["eval"])


@router.post("/token", response_model=EvalTokenResponse, status_code=status.HTTP_201_CREATED)
def create_eval_token(
    payload: EvalTokenRequest, db: Session = Depends(get_db)
) -> EvalTokenResponse:
    """Provision a fresh evaluation user and return a signed JWT.

    Contract (Twiggy Genie assessment): each call creates an isolated user
    with the supplied diet/allergen/city/budget profile and returns
    {"token": "<JWT>"} for use as a Bearer token.
    """
    user = user_service.create_eval_user(
        db,
        diet=payload.diet,
        allergens=payload.allergens,
        city=payload.city,
        budget=payload.budget,
    )
    token, _ = create_access_token(
        user.id,
        extra_claims={
            "diet": payload.diet,
            "city": payload.city,
            "budget": payload.budget,
            "allergens": payload.allergens,
        },
    )
    return EvalTokenResponse(token=token)
