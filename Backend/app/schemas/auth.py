import uuid
from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, EmailStr, Field, field_validator, model_validator

DIET_VALUES = ("veg", "jain", "eggetarian", "nonveg")
Diet = Literal["veg", "jain", "eggetarian", "nonveg"]

PASSWORD_MIN_LENGTH = 8


# bcrypt reads no further than this, and rejects anything longer
PASSWORD_MAX_BYTES = 72


class _Email(BaseModel):
    email: EmailStr

    @field_validator("email")
    @classmethod
    def normalize_email(cls, v: str) -> str:
        return v.strip().lower()


class _NewPassword(BaseModel):
    password: str = Field(min_length=PASSWORD_MIN_LENGTH, max_length=128)
    confirm_password: str | None = None

    @field_validator("password")
    @classmethod
    def password_fits(cls, v: str) -> str:
        if len(v.encode("utf-8")) > PASSWORD_MAX_BYTES:
            raise ValueError(f"use at most {PASSWORD_MAX_BYTES} characters (fewer with symbols or emoji)")
        return v

    @model_validator(mode="after")
    def passwords_match(self):
        if self.confirm_password is not None and self.confirm_password != self.password:
            raise ValueError("passwords do not match")
        return self


class RegisterRequest(_NewPassword, _Email):
    name: str = Field(min_length=1, max_length=120)
    # proof from /verify-otp; without it the request is refused
    verification_token: str | None = None

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("name must not be blank")
        return v


class SendOtpRequest(_Email):
    purpose: Literal["register", "login"] = "login"


class VerifyOtpRequest(SendOtpRequest):
    otp: str = Field(pattern=r"^[0-9]{6}$")


class ForgotPasswordRequest(_Email):
    pass


class VerifyResetOtpRequest(_Email):
    otp: str = Field(pattern=r"^[0-9]{6}$")


class ResetPasswordRequest(_NewPassword):
    reset_token: str = Field(min_length=1)


class OtpSent(BaseModel):
    message: str
    expires_in: int
    resend_after: int


class OtpVerified(BaseModel):
    """An access token for sign-in, or a ticket to finish registering."""

    access_token: str | None = None
    token_type: str = "bearer"
    verification_token: str | None = None
    expires_in: int


class ResetTicket(BaseModel):
    reset_token: str
    expires_in: int


class Message(BaseModel):
    message: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int


class ProfileInfo(BaseModel):
    full_name: str | None = None
    phone: str | None = None
    address: str | None = None
    city: str | None = None
    locality: str | None = None
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    diet: str | None = None
    allergens: list[str] | None = None
    budget: Decimal | None = None
    dietary_preferences: dict | list | None = None


class UserResponse(BaseModel):
    id: uuid.UUID
    email: str
    is_active: bool
    created_at: datetime
    profile: ProfileInfo | None = None

    model_config = {"from_attributes": True}


class ProfileResponse(BaseModel):
    user_id: uuid.UUID
    full_name: str | None = None
    phone: str | None = None
    address: str | None = None
    city: str | None = None
    locality: str | None = None
    latitude: Decimal | None = None
    longitude: Decimal | None = None
    diet: str | None = None
    allergens: list[str] | None = None
    budget: Decimal | None = None
    dietary_preferences: dict | list | None = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# what people type -> the dataset's allergen tags
_ALLERGEN_ALIASES = {
    "tree_nuts": "tree_nut", "treenut": "tree_nut", "treenuts": "tree_nut",
    "peanuts": "peanut", "eggs": "egg", "soya": "soy",
}


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    phone: str | None = Field(default=None, max_length=20)
    address: str | None = Field(default=None, max_length=500)
    city: str | None = Field(default=None, max_length=100)
    locality: str | None = Field(default=None, max_length=120)
    latitude: Decimal | None = Field(default=None, ge=-90, le=90)
    longitude: Decimal | None = Field(default=None, ge=-180, le=180)
    diet: Diet | None = None
    allergens: list[str] | None = None
    budget: Decimal | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def coords_must_be_pair(self):
        has_lat = self.latitude is not None
        has_lng = self.longitude is not None
        if has_lat != has_lng:
            raise ValueError("latitude and longitude must be provided together")
        return self

    @field_validator("allergens")
    @classmethod
    def allergens_must_be_strings(cls, v: list[str] | None) -> list[str] | None:
        if v is not None and any(not isinstance(a, str) or not a.strip() for a in v):
            raise ValueError("allergens must be non-empty strings")
        if v is None:
            return None
        # store other spellings of a menu tag as the tag, or it blocks nothing
        stored: list[str] = []
        for value in v:
            name = "_".join(value.strip().lower().replace("-", " ").split())
            name = _ALLERGEN_ALIASES.get(name, name)
            if name not in stored:
                stored.append(name)
        return stored
