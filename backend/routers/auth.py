"""Sign up, log in and profile endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from database import get_db
from models import User
from schemas import LoginIn, ProfileUpdate, SignupIn, TokenOut, UserOut
from security import burn_password_check, create_access_token, get_current_user, hash_password, verify_password

router = APIRouter(prefix="/api/auth", tags=["auth"])

CONTRACTOR_ONLY_FIELDS = {"plan", "specialties", "service_area", "years_in_business", "reply_time"}


def _token_response(user: User) -> TokenOut:
    return TokenOut(access_token=create_access_token(user), user=UserOut.model_validate(user))


@router.post("/signup", response_model=TokenOut, status_code=status.HTTP_201_CREATED)
def signup(body: SignupIn, db: Session = Depends(get_db)) -> TokenOut:
    email = body.email.lower()
    if db.scalar(select(User.id).where(User.email == email)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with that email already exists. Try logging in.")

    trade = None
    if body.role == "contractor":
        trade = body.trade or "general"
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
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "An account with that email already exists. Try logging in.") from None
    db.refresh(user)
    return _token_response(user)


@router.post("/login", response_model=TokenOut)
def login(body: LoginIn, db: Session = Depends(get_db)) -> TokenOut:
    user = db.scalar(select(User).where(User.email == body.email.lower()))
    if user is None:
        burn_password_check(body.password)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email or password is incorrect.")
    if not verify_password(body.password, user.password_hash):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Email or password is incorrect.")
    return _token_response(user)


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> User:
    return user


@router.patch("/me", response_model=UserOut)
def update_me(body: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> User:
    data = body.model_dump(exclude_unset=True)
    if user.role != "contractor" and CONTRACTOR_ONLY_FIELDS & data.keys():
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Only contractor accounts have a plan and service profile.")
    for field, value in data.items():
        if field in ("name", "plan") and value is None:
            continue
        if isinstance(value, str) and field != "name":
            value = value or None  # an empty string clears an optional field
        if isinstance(value, list):
            value = list(dict.fromkeys(v for v in value if v))
        setattr(user, field, value)
    db.commit()
    db.refresh(user)
    return user
