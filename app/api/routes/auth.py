from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from app.db.session import get_db
from app.models.user import User
from app.schemas.auth import Token, UserLogin, UserOut, UserRegister
from app.services.rate_limit import enforce_auth_rate_limit

router = APIRouter(prefix="/auth", tags=["auth"])


def authenticate_user(db: Session, email: str, password: str) -> User:
    user = db.query(User).filter(User.email == email.lower()).first()
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")

    now = datetime.now(timezone.utc)
    if user.locked_until:
        lock_until = user.locked_until
        if lock_until.tzinfo is None:
            lock_until = lock_until.replace(tzinfo=timezone.utc)
        else:
            lock_until = lock_until.astimezone(timezone.utc)
        if lock_until > now:
            raise HTTPException(status_code=423, detail="Account temporarily locked. Try again later.")
    if user.is_blocked:
        raise HTTPException(status_code=403, detail="User account is blocked")

    if not verify_password(password, user.hashed_password):
        user.failed_login_attempts += 1
        if user.failed_login_attempts >= settings.MAX_LOGIN_ATTEMPTS:
            user.failed_login_attempts = 0
            user.locked_until = now + timedelta(minutes=settings.LOGIN_LOCK_MINUTES)
            db.commit()
            raise HTTPException(status_code=423, detail="Account temporarily locked. Try again later.")
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid credentials")

    if user.failed_login_attempts > 0 or user.locked_until is not None:
        user.failed_login_attempts = 0
        user.locked_until = None
        db.commit()

    return user


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegister, db: Session = Depends(get_db)):
    if "lagos" not in payload.location.lower():
        raise HTTPException(status_code=400, detail="Location must be in Lagos")

    email = payload.email.lower()
    existing = db.query(User).filter(User.email == email).first()
    if existing:
        raise HTTPException(status_code=400, detail="Email already registered")

    user = User(
        email=email,
        full_name=payload.full_name,
        hashed_password=hash_password(payload.password),
        role=payload.role,
        location=payload.location,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


@router.post("/login", response_model=Token)
def login(payload: UserLogin, request: Request, db: Session = Depends(get_db)):
    enforce_auth_rate_limit(
        forwarded_for=request.headers.get("X-Forwarded-For"),
        fallback_ip=request.client.host if request.client else None,
        bucket="auth_login",
    )
    user = authenticate_user(db, payload.email, payload.password)
    token = create_access_token(subject=str(user.id))
    return Token(access_token=token)


@router.post("/token", response_model=Token)
def login_for_docs(
    request: Request,
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: Session = Depends(get_db),
):
    enforce_auth_rate_limit(
        forwarded_for=request.headers.get("X-Forwarded-For"),
        fallback_ip=request.client.host if request.client else None,
        bucket="auth_token",
    )
    user = authenticate_user(db, form_data.username, form_data.password)
    token = create_access_token(subject=str(user.id))
    return Token(access_token=token)


@router.get("/me", response_model=UserOut)
def me(current_user: User = Depends(get_current_user)):
    return current_user
