from typing import Literal

from pydantic import BaseModel, Field, field_validator

Diet = Literal["veg", "jain", "eggetarian", "nonveg"]


class EvalTokenRequest(BaseModel):
    """Request body for POST /api/eval/token (Twiggy Genie assessment contract)."""

    diet: Diet
    allergens: list[str] = Field(default_factory=list)
    city: str = Field(min_length=1, max_length=100)
    budget: float | None = Field(default=None, gt=0)

    @field_validator("city")
    @classmethod
    def city_not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("city must not be blank")
        return v

    @field_validator("allergens")
    @classmethod
    def allergens_must_be_strings(cls, v: list[str]) -> list[str]:
        if any(not isinstance(a, str) or not a.strip() for a in v):
            raise ValueError("allergens must be non-empty strings")
        return [a.strip() for a in v]


class EvalTokenResponse(BaseModel):
    token: str
