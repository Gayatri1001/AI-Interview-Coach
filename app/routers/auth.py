
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.auth_dependencies import get_current_user
from app.database.dependencies import get_db
from app.repositories.user_repository import (
    create_user,
    get_user_by_email,
)
from app.schemas.auth import (
    UserRegister,
    UserResponse,
    UserLogin,
    TokenResponse,
)
from app.core.security import (
    hash_password,
    verify_password,
    create_access_token,
)


router = APIRouter(
    prefix="/api/auth",
    tags=["Authentication"],
)


@router.post(
    "/register",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    responses={
        409: {"description": "An account with this email already exists."},
        422: {"description": "Invalid request data."},
    },
)
def register_user(
    request: UserRegister,
    db: Session = Depends(get_db),
):
    email = str(request.email).strip().lower()

    existing_user = get_user_by_email(db, email)

    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    hashed_password = hash_password(request.password)

    # Candidates can access their accounts immediately.
    # Recruiters must be approved before logging in.
    is_active = request.role == "candidate"

    try:
        user = create_user(
            db,
            email,
            hashed_password,
            role=request.role,
            is_active=is_active,
        )
    except IntegrityError as exc:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        ) from exc

    return user


@router.post(
    "/login",
    response_model=TokenResponse,
    responses={
        401: {"description": "Invalid email or password."},
        403: {"description": "The account is inactive."},
        422: {"description": "Invalid request data."},
    },
)
def login_user(
    request: UserLogin,
    db: Session = Depends(get_db),
):
    email = str(request.email).strip().lower()

    user = get_user_by_email(db, email)

    if user is None or not verify_password(
        request.password,
        user.hashed_password,
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    if not user.is_active:
        if user.role == "recruiter":
            detail = "Recruiter account is awaiting approval."
        else:
            detail = "This account is inactive."

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=detail,
        )

    access_token = create_access_token(
        data={
            "sub": str(user.id),
            "role": user.role,
        }
    )

    return TokenResponse(
        access_token=access_token,
        token_type="bearer",
        role=user.role,
    )


@router.get(
    "/me",
    response_model=UserResponse,
    responses={
        401: {"description": "Missing, invalid, or expired authentication token."},
        403: {"description": "The account is inactive."},
    },
)
def get_me(
    current_user=Depends(get_current_user),
):
    return current_user
