"""Sign up, log in (cookie session or bearer token), password reset and profile."""

from __future__ import annotations

from datetime import datetime, timezone

import jwt
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

import audit
from database import get_db
from models import User
from notifications import notify_user, schedule
from ratelimit import limit_by_ip, limiter, too_many
from schemas import (
    CsrfOut,
    CurrentSessionOut,
    ForgotPasswordIn,
    LoginIn,
    MessageOut,
    ProfileUpdate,
    ResetPasswordIn,
    SessionOut,
    SignupIn,
    TokenOut,
    UserOut,
)
from security import (
    burn_password_check,
    create_access_token,
    create_reset_token,
    decode_token,
    end_session,
    get_current_user,
    get_optional_user,
    hash_password,
    issue_csrf_cookie,
    password_fingerprint,
    start_session,
    verify_password,
)
from serializers import user_out
from settings import settings

router = APIRouter(prefix="/api/auth", tags=["auth"])

CONTRACTOR_ONLY_FIELDS = {"specialties", "service_area", "years_in_business", "reply_time"}
FAILED_LOGIN_LIMIT = 10
FAILED_LOGIN_WINDOW = 15 * 60
INVALID_RESET = "This reset link is invalid or has expired. Ask for a new one."


def _session(response: Response, user: User) -> dict:
    return {"user": user_out(user), "csrf_token": start_session(response, user)}


def _authenticate(db: Session, email: str, password: str) -> User:
    email = email.lower()
    if settings.rate_limits_enabled and limiter.count("login-fail", email, FAILED_LOGIN_WINDOW) >= FAILED_LOGIN_LIMIT:
        raise too_many(
            limiter.retry_after("login-fail", email, FAILED_LOGIN_WINDOW),
            "Too many failed attempts for this account. Wait a few minutes, or reset your password.",
        )

    def failed() -> HTTPException:
        if settings.rate_limits_enabled:
            limiter.hit("login-fail", email, 10**6, FAILED_LOGIN_WINDOW)
        return HTTPException(status.HTTP_401_UNAUTHORIZED, "Email or password is incorrect.")

    user = db.scalar(select(User).where(User.email == email))
    if user is None:
        burn_password_check(password)
        raise failed()
    if not verify_password(password, user.password_hash):
        raise failed()
    if not user.is_active:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This account is turned off. Contact HomeLynk if that's a mistake.")
    limiter.clear("login-fail", email)
    user.last_login_at = datetime.now(timezone.utc)
    return user


@router.get("/csrf", response_model=CsrfOut)
def csrf(request: Request, response: Response) -> dict:
    """Return the CSRF token to echo in X-CSRF-Token, issuing the cookie if needed."""
    existing = request.cookies.get(settings.csrf_cookie)
    return {"csrf_token": existing or issue_csrf_cookie(response)}


@router.get("/marketing")
def marketing_info() -> dict[str, str | None]:
    return {"mailing_address": settings.mailing_address.strip() or None}


@router.post(
    "/signup",
    response_model=SessionOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[limit_by_ip("signup", 10, 3600)],
)
def signup(body: SignupIn, response: Response, background: BackgroundTasks, db: Session = Depends(get_db)) -> dict:
    if body.marketing_opt_in and not settings.mailing_address.strip():
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Email updates aren't available yet.")
    email = body.email.lower()
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with that email already exists. Try logging in.")

    trade = (body.trade or "general") if body.role == "contractor" else None
    user = User(
        email=email,
        password_hash=hash_password(body.password),
        name=body.name,
        role=body.role,
        company=body.company or None,
        phone=body.phone or None,
        town=body.town or None,
        trade=trade,
        specialties=[],
        service_area=[body.town] if body.town and body.role == "contractor" else [],
        badges=[],
        plan="pay_per_bid",
        credit_balance=0,
        marketing_opt_in=body.marketing_opt_in,
        marketing_consent_at=datetime.now(timezone.utc) if body.marketing_opt_in else None,
        marketing_consent_version="signup-2026-12" if body.marketing_opt_in else None,
        last_login_at=datetime.now(timezone.utc),
    )
    db.add(user)
    try:
        db.flush()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with that email already exists. Try logging in.") from None

    next_step = {
        "homeowner": "Post your project and we'll match you with up to three verified contractors.",
        "contractor": "Finish your profile and send us your insurance and WSIB documents so we can verify you.",
        "supplier": "Add your products in Showcase so homeowners see them while they set their budget.",
    }[user.role]
    queued = notify_user(
        db,
        user,
        event="account.welcome",
        subject="Welcome to HomeLynk",
        body=f"Your HomeLynk account is ready. {next_step}",
        path="/app",
    )
    audit.record(db, user, "account.created", "user", user.id, role=user.role)
    if body.marketing_opt_in:
        audit.record(db, user, "marketing.consent", "user", user.id, opted_in=True, version="signup-2026-12")
    db.commit()
    db.refresh(user)
    schedule(background, queued)
    return _session(response, user)


@router.post("/login", response_model=SessionOut, dependencies=[limit_by_ip("login", 10, 60)])
def login(body: LoginIn, response: Response, db: Session = Depends(get_db)) -> dict:
    user = _authenticate(db, body.email, body.password)
    db.commit()
    return _session(response, user)


@router.post("/token", response_model=TokenOut, dependencies=[limit_by_ip("login", 10, 60)])
def token(body: LoginIn, db: Session = Depends(get_db)) -> dict:
    """Bearer token for scripts and API clients. Browsers use /login, which sets an httpOnly cookie."""
    user = _authenticate(db, body.email, body.password)
    db.commit()
    return {"access_token": create_access_token(user), "token_type": "bearer", "user": user_out(user)}


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout() -> Response:
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    end_session(response)
    return response


@router.post(
    "/password/forgot",
    response_model=MessageOut,
    status_code=status.HTTP_202_ACCEPTED,
    dependencies=[limit_by_ip("password-forgot", 5, 3600)],
)
def forgot_password(body: ForgotPasswordIn, background: BackgroundTasks, db: Session = Depends(get_db)) -> dict:
    email = body.email.lower()
    user = db.scalar(select(User).where(User.email == email))
    allowed = True
    if settings.rate_limits_enabled:
        allowed, _ = limiter.hit("password-forgot-email", email, 3, 3600)
    if user is not None and user.is_active and allowed:
        queued = notify_user(
            db,
            user,
            event="account.password_reset",
            subject="Reset your HomeLynk password",
            body=(
                "Someone asked to reset the password for this HomeLynk account. If it was you, "
                "use the link below within an hour. If it wasn't, ignore this email and your password stays the same."
            ),
            path=f"/reset-password?token={create_reset_token(user)}",
            required=True,
        )
        db.commit()
        schedule(background, queued)
    # Same answer either way, so this can't be used to find out who has an account.
    return {"message": "If there's an account for that email, we've sent a link to reset the password."}


@router.post("/password/reset", response_model=SessionOut, dependencies=[limit_by_ip("password-reset", 10, 3600)])
def reset_password(body: ResetPasswordIn, response: Response, db: Session = Depends(get_db)) -> dict:
    try:
        payload = decode_token(body.token, "reset")
        user = db.get(User, int(payload["sub"]))
    except (jwt.PyJWTError, KeyError, ValueError, TypeError):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, INVALID_RESET) from None
    if user is None or not user.is_active or payload.get("pwh") != password_fingerprint(user):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, INVALID_RESET)
    user.password_hash = hash_password(body.password)
    user.session_version += 1  # signs out every other session
    user.last_login_at = datetime.now(timezone.utc)
    audit.record(db, user, "account.password_reset", "user", user.id)
    db.commit()
    db.refresh(user)
    limiter.clear("login-fail", user.email)
    return _session(response, user)


@router.get("/session", response_model=CurrentSessionOut)
def current_session(user: User | None = Depends(get_optional_user)) -> dict:
    return {"user": user_out(user) if user else None}


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> dict:
    return user_out(user)


@router.patch("/me", response_model=UserOut)
def update_me(body: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> dict:
    data = body.model_dump(exclude_unset=True)
    if user.role != "contractor" and CONTRACTOR_ONLY_FIELDS & data.keys():
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only contractor accounts have a service profile.")
    phone_after = data["phone"] if "phone" in data else user.phone
    if data.get("notify_sms") and not phone_after:
        raise HTTPException(422, "Add a mobile number to get text messages.")
    marketing = data.get("marketing_opt_in")
    if marketing is not None and marketing != user.marketing_opt_in:
        if marketing and not settings.mailing_address.strip():
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Email updates aren't available yet.")
        if marketing:
            user.marketing_consent_at = datetime.now(timezone.utc)
            user.marketing_consent_version = "account-settings-2026-12"
        audit.record(
            db, user, "marketing.consent", "user", user.id,
            opted_in=marketing, version=user.marketing_consent_version,
        )
    for field, value in data.items():
        if value is None and field in ("name", "notify_email", "notify_sms", "marketing_opt_in"):
            continue
        if isinstance(value, str) and field != "name":
            value = value or None  # an empty string clears an optional field
        if isinstance(value, list):
            value = list(dict.fromkeys(v for v in value if v))
        setattr(user, field, value)
    if not user.phone:
        user.notify_sms = False  # no number, no texts
    db.commit()
    db.refresh(user)
    return user_out(user)
