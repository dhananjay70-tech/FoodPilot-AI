import ipaddress
import logging
import os
from functools import lru_cache

import jwt
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core import database
from app.core.config import settings
from app.core.database import get_db
from app.core.rate_limit import limiter
from app.core.security import (
    create_access_token,
    create_ticket,
    decode_ticket,
    hash_password,
    verify_password,
)
from app.models.user import User
from app.schemas.auth import (
    ForgotPasswordRequest,
    LoginRequest,
    Message,
    OtpSent,
    OtpVerified,
    RegisterRequest,
    ResetPasswordRequest,
    ResetTicket,
    SendOtpRequest,
    TokenResponse,
    UserResponse,
    VerifyOtpRequest,
    VerifyResetOtpRequest,
)
from app.services import email_service, otp_service, user_service
from app.services.otp_service import OtpError
from app.services.user_service import DuplicateEmailError

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
logger = logging.getLogger(__name__)

WINDOW = 15 * 60
# requests per network address in a window
SENDS_PER_IP = 20
CHECKS_PER_IP = 40
FAILED_LOGINS_PER_ACCOUNT = 10


def _refuse(status_code: int, message: str, code: str, retry_after: int | None = None) -> HTTPException:
    detail = {"message": message, "code": code}
    headers = None
    if retry_after:
        detail["retry_after"] = retry_after
        headers = {"Retry-After": str(retry_after)}
    return HTTPException(status_code=status_code, detail=detail, headers=headers)


def _client(request: Request) -> str:
    """The network address the per-address limits count against.

    On Render, public requests pass through Cloudflare, which sets
    CF-Connecting-IP itself and refuses requests that bring their own. Render
    also starts uvicorn with FORWARDED_ALLOW_IPS=*, so request.client there is
    whatever X-Forwarded-For claims whenever that header is present.

    Elsewhere no forwarding header is trusted here: request.client is the
    connecting address, or what uvicorn's trusted-proxy setting made of it.
    """
    peer = request.client.host if request.client else "unknown"
    if os.environ.get("RENDER") != "true":  # set by Render itself
        return peer
    try:
        return str(ipaddress.ip_address(request.headers.get("cf-connecting-ip", "").strip()))
    except ValueError:
        pass
    # not the public route: a claimed address must not buy a fresh allowance
    if "x-forwarded-for" in request.headers:
        logger.warning("Forwarded request without CF-Connecting-IP; using the shared rate limit")
        return "unverified"
    return peer


def _limit(key: str, limit: int) -> None:
    wait = limiter.retry_after(key, limit, WINDOW)
    if wait:
        raise _refuse(429, "Too many requests. Please wait and try again.", "rate_limited", wait)


def _count(request: Request, kind: str, limit: int) -> None:
    key = f"{kind}:{_client(request)}"
    _limit(key, limit)
    limiter.hit(key)


def _login_key(request: Request, email: str) -> str:
    # per account and network address: a stranger's guesses cannot lock the owner out
    return f"login:{email.lower()}:{_client(request)}"


def _issue(db: Session, email: str, purpose: str) -> str:
    try:
        return otp_service.issue(db, email, purpose)
    except OtpError as e:
        raise _refuse(e.status, e.message, e.code, e.retry_after) from None


def _verify(db: Session, email: str, purpose: str, code: str):
    try:
        return otp_service.verify(db, email, purpose, code)
    except OtpError as e:
        raise _refuse(e.status, e.message, e.code, e.retry_after) from None


def _require_email() -> None:
    if not email_service.is_configured():
        raise _refuse(503, "Email codes are not set up on this server yet.", "email_unavailable")


def _active_user(db: Session, email: str) -> User | None:
    user = user_service.get_user_by_email(db, email)
    return user if user is not None and user.is_active else None


def _deliver(email: str, code: str, purpose: str) -> None:
    """Send after responding, so timing does not show which addresses exist."""
    try:
        email_service.send_otp(email, code, purpose)
    except email_service.EmailError:
        with database.SessionLocal() as db:
            otp_service.discard(db, email, purpose)


def _sent() -> OtpSent:
    return OtpSent(
        message="If that address can receive a code, one is on its way.",
        expires_in=settings.otp_expiry_seconds,
        resend_after=settings.otp_resend_cooldown_seconds,
    )


def _send_to_account(db: Session, background: BackgroundTasks, email: str, purpose: str) -> OtpSent:
    """Sign-in and reset codes: the same answer whether or not there is an account."""
    user = _active_user(db, email)
    code = _issue(db, email, purpose)
    if user is not None:
        background.add_task(_deliver, email, code, purpose)
    return _sent()


@lru_cache(maxsize=1)
def _no_such_hash() -> str:
    # compared against for unknown emails, so they take as long as known ones
    return hash_password("no account has this password")


def _user_response(user: User) -> UserResponse:
    profile = user.profile
    return UserResponse(
        id=user.id,
        email=user.email,
        is_active=user.is_active,
        created_at=user.created_at,
        profile=(
            {
                "full_name": profile.full_name,
                "phone": profile.phone,
                "address": profile.address,
                "city": profile.city,
                "locality": profile.locality,
                "latitude": profile.latitude,
                "longitude": profile.longitude,
                "diet": profile.diet,
                "allergens": profile.allergens,
                "budget": profile.budget,
                "dietary_preferences": profile.dietary_preferences,
            }
            if profile
            else None
        ),
    )


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)) -> UserResponse:
    unverified = _refuse(403, "Verify your email with a code before creating the account.", "not_verified")
    try:
        email, otp_id = decode_ticket(payload.verification_token or "", "register")
    except jwt.PyJWTError:
        raise unverified from None
    if email != payload.email or not otp_service.redeem(db, email, "register", otp_id):
        raise unverified
    try:
        user = user_service.register_user(db, payload.name, payload.email, payload.password)
    except DuplicateEmailError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT, detail="Email already registered"
        ) from None
    return _user_response(user)


@router.post("/send-otp", response_model=OtpSent)
def send_otp(payload: SendOtpRequest, request: Request, background: BackgroundTasks,
             db: Session = Depends(get_db)) -> OtpSent:
    _count(request, "send", SENDS_PER_IP)
    _require_email()
    if payload.purpose == "login":
        return _send_to_account(db, background, payload.email, "login")

    allowed = [d.strip().lower() for d in settings.auth_allowed_email_domains.split(",") if d.strip()]
    if allowed and payload.email.rsplit("@", 1)[1] not in allowed:
        raise _refuse(400, f"Please use a Gmail address (name@{allowed[0]}).", "domain_not_allowed")
    exists = user_service.get_user_by_email(db, payload.email) is not None
    code = _issue(db, payload.email, "register")
    # both cases send one email before answering, so they look the same from outside
    try:
        if exists:
            email_service.send_account_exists(payload.email)
        else:
            email_service.send_otp(payload.email, code, "register")
    except email_service.EmailError:
        otp_service.discard(db, payload.email, "register")
        raise _refuse(502, "We couldn’t send the email. Please try again.", "email_failed") from None
    return _sent()


@router.post("/verify-otp", response_model=OtpVerified)
def verify_otp(payload: VerifyOtpRequest, request: Request, db: Session = Depends(get_db)) -> OtpVerified:
    _count(request, "check", CHECKS_PER_IP)
    otp_id = _verify(db, payload.email, payload.purpose, payload.otp)
    if payload.purpose == "register":
        ticket, expires_in = create_ticket("register", payload.email, otp_id)
        return OtpVerified(verification_token=ticket, expires_in=expires_in)
    user = _active_user(db, payload.email)
    if user is None:
        raise _refuse(400, "That code is invalid or has expired. Request a new one.", "expired")
    token, expires_in = create_access_token(user.id)
    return OtpVerified(access_token=token, expires_in=expires_in)


@router.post("/forgot-password", response_model=OtpSent)
def forgot_password(payload: ForgotPasswordRequest, request: Request, background: BackgroundTasks,
                    db: Session = Depends(get_db)) -> OtpSent:
    _count(request, "send", SENDS_PER_IP)
    _require_email()
    return _send_to_account(db, background, payload.email, "reset")


@router.post("/verify-reset-otp", response_model=ResetTicket)
def verify_reset_otp(payload: VerifyResetOtpRequest, request: Request,
                     db: Session = Depends(get_db)) -> ResetTicket:
    _count(request, "check", CHECKS_PER_IP)
    otp_id = _verify(db, payload.email, "reset", payload.otp)
    ticket, expires_in = create_ticket("reset", payload.email, otp_id)
    return ResetTicket(reset_token=ticket, expires_in=expires_in)


@router.post("/reset-password", response_model=Message)
def reset_password(payload: ResetPasswordRequest, request: Request, db: Session = Depends(get_db)) -> Message:
    expired = _refuse(400, "This reset has expired. Start again from “Forgot password?”.", "expired")
    try:
        email, otp_id = decode_ticket(payload.reset_token, "reset")
    except jwt.PyJWTError:
        raise expired from None
    user = _active_user(db, email)
    if user is None or not otp_service.redeem(db, email, "reset", otp_id):
        raise expired
    user_service.set_password(db, user, payload.password)
    limiter.clear(_login_key(request, email))
    return Message(message="Password updated. Sign in with your new password.")


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    key = _login_key(request, payload.email)
    _limit(key, FAILED_LOGINS_PER_ACCOUNT)
    user = user_service.get_user_by_email(db, payload.email)
    matches = verify_password(payload.password, user.password_hash if user else _no_such_hash())
    if user is None or not user.is_active or not matches:
        limiter.hit(key)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    limiter.clear(key)
    token, expires_in = create_access_token(user.id)
    return TokenResponse(access_token=token, expires_in=expires_in)


@router.get("/me", response_model=UserResponse)
def me(current_user: User = Depends(get_current_user)) -> UserResponse:
    return _user_response(current_user)
