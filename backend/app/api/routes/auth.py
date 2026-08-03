import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import (
    enforce_auth_rate_limit,
    enforce_refresh_rate_limit,
    get_current_user,
    get_db,
)
from app.core.security import TokenPayloadError, create_token, decode_token
from app.models.user import Role, User
from app.schemas.user import LoginRequest, RefreshRequest, TokenPair, UserRead, UserRegister
from app.services import auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserRead, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegister, db: Session = Depends(get_db)) -> UserRead:
    try:
        user = auth_service.register_user(db, payload)
        db.commit()
    except auth_service.EmailAlreadyRegisteredError as exc:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, str(exc)) from exc
    role = db.query(Role).filter(Role.id == user.role_id).one()
    return UserRead(
        id=user.id,
        email=user.email,
        full_name=user.full_name,
        organization_id=user.organization_id,
        role_name=role.name,
        is_active=user.is_active,
    )


@router.post("/login", response_model=TokenPair, dependencies=[Depends(enforce_auth_rate_limit)])
def login(payload: LoginRequest, db: Session = Depends(get_db)) -> TokenPair:
    try:
        user = auth_service.authenticate(db, payload)
    except auth_service.InvalidCredentialsError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc)) from exc
    return auth_service.issue_token_pair(user)


@router.post(
    "/refresh", response_model=TokenPair, dependencies=[Depends(enforce_refresh_rate_limit)]
)
def refresh(payload: RefreshRequest, db: Session = Depends(get_db)) -> TokenPair:
    try:
        decoded = decode_token(payload.refresh_token, expected_type="refresh")
    except TokenPayloadError as exc:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, str(exc)) from exc

    user = db.query(User).filter(User.id == uuid.UUID(decoded["sub"])).one_or_none()
    if user is None or not user.is_active:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "User not found or inactive")

    access_token = create_token(str(user.id), "access", {"org": str(user.organization_id)})
    new_refresh_token = create_token(str(user.id), "refresh")
    return TokenPair(access_token=access_token, refresh_token=new_refresh_token)


@router.get("/me", response_model=UserRead)
def me(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)) -> UserRead:
    role = db.query(Role).filter(Role.id == current_user.role_id).one()
    return UserRead(
        id=current_user.id,
        email=current_user.email,
        full_name=current_user.full_name,
        organization_id=current_user.organization_id,
        role_name=role.name,
        is_active=current_user.is_active,
    )
