
import os

from datetime import datetime, timedelta, timezone
from typing import Annotated

from fastapi import (
    APIRouter,
    Cookie,
    Depends,
    HTTPException,
    Request,
    Response,
    status
)

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session

from app.database import get_db
from app.dependencies import get_current_user
from app.models import User, UserSession
from app.rate_limit import limiter
from app.schemas import UserCreate, UserLogin, UserResponse
from app.security import (
    DUMMY_PASSWORD_HASH,
    SESSION_EXPIRE_HOURS,
    generate_session_token,
    hash_password,
    hash_session_token,
    verify_password
)


COOKIE_SECURE = (
    os.getenv("COOKIE_SECURE", "false").lower() == "true"
)


router = APIRouter(
    prefix="/auth",
    tags=["Authentication"]
)


# AUTHENTICATION ROUTER TEST

@router.get("/test")
def test_auth_router():
    return {
        "message": "Authentication router is working"
    }


# CUSTOMER REGISTRATION

@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED
)
def register_user(
    user_data: UserCreate,
    db: Annotated[Session, Depends(get_db)]
):

    existing_user = db.scalar(
        select(User).where(
            User.username == user_data.username
        )
    )

    if existing_user is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username already exists"
        )

    hashed_password = hash_password(
        user_data.password
    )

    new_user = User(
        username=user_data.username,
        password_hash=hashed_password
    )

    try:
        db.add(new_user)
        db.commit()
        db.refresh(new_user)

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username already exists"
        )

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create account"
        )

    return new_user


# CUSTOMER LOGIN

@router.post("/login")
@limiter.limit("5/minute")
def login_user(
    request: Request,
    user_data: UserLogin,
    response: Response,
    db: Annotated[Session, Depends(get_db)]
):

    user = db.scalar(
        select(User).where(
            User.username == user_data.username
        )
    )

    # Always perform a password verification, even when
    # the supplied username does not exist.
    stored_hash = (
        user.password_hash
        if user is not None
        else DUMMY_PASSWORD_HASH
    )

    password_valid = verify_password(
        user_data.password,
        stored_hash
    )

    if user is None or not password_valid:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password"
        )

    # Generate a cryptographically secure session token.
    token = generate_session_token()
    token_hash = hash_session_token(token)

    expires_at = (
        datetime.now(timezone.utc)
        + timedelta(hours=SESSION_EXPIRE_HOURS)
    )

    new_session = UserSession(
        user_id=user.id,
        token_hash=token_hash,
        expires_at=expires_at
    )

    try:
        db.add(new_session)
        db.commit()

    except SQLAlchemyError:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Unable to create login session"
        )

    # Send token through an HttpOnly browser cookie.
    # Only the token hash is stored in SQLite.
    response.set_cookie(
        key="session_token",
        value=token,
        httponly=True,
        secure=COOKIE_SECURE,
        samesite="lax",
        max_age=SESSION_EXPIRE_HOURS * 3600,
        path="/"
    )

    return {
        "message": "Login successful",
        "session_created": True
    }


# GET CURRENT LOGGED-IN CUSTOMER

@router.get(
    "/me",
    response_model=UserResponse
)
def get_my_account(
    current_user: Annotated[
        User,
        Depends(get_current_user)
    ]
):
    return current_user


# CUSTOMER LOGOUT

@router.post("/logout")
def logout_user(
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[
        User,
        Depends(get_current_user)
    ],
    session_token: Annotated[
        str | None,
        Cookie()
    ] = None
):

    token_hash = hash_session_token(session_token)

    session = db.scalar(
        select(UserSession).where(
            UserSession.token_hash == token_hash,
            UserSession.user_id == current_user.id
        )
    )

    if session is not None:
        try:
            db.delete(session)
            db.commit()

        except SQLAlchemyError:
            db.rollback()
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Unable to log out"
            )

    response.delete_cookie(
        key="session_token",
        path="/",
        samesite="lax",
        secure=COOKIE_SECURE,
        httponly=True
    )

    return {
        "message": "Logged out successfully"
    }
