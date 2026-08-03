"""Registration and login. Organisation isolation starts here: every new
registration creates its own Organization, and the registering user becomes
that organisation's administrator.
"""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.rbac import DEFAULT_ROLE_PERMISSIONS
from app.core.security import create_token, hash_password, verify_password
from app.models.enums import RoleName
from app.models.organization import Organization
from app.models.user import Role, User
from app.schemas.user import LoginRequest, TokenPair, UserRegister


class EmailAlreadyRegisteredError(ValueError):
    pass


class InvalidCredentialsError(ValueError):
    pass


def get_or_create_role(db: Session, role_name: RoleName) -> Role:
    role = db.query(Role).filter(Role.name == role_name.value).one_or_none()
    if role is not None:
        return role
    role = Role(name=role_name.value, permissions=DEFAULT_ROLE_PERMISSIONS[role_name])
    db.add(role)
    db.flush()
    return role


def ensure_default_roles(db: Session) -> None:
    for role_name in RoleName:
        get_or_create_role(db, role_name)


def register_user(db: Session, payload: UserRegister) -> User:
    existing = db.query(User).filter(User.email == payload.email).one_or_none()
    if existing is not None:
        raise EmailAlreadyRegisteredError(f"{payload.email} is already registered")

    organization = Organization(name=payload.organization_name)
    db.add(organization)
    db.flush()

    admin_role = get_or_create_role(db, RoleName.ADMINISTRATOR)

    user = User(
        organization_id=organization.id,
        role_id=admin_role.id,
        email=payload.email,
        hashed_password=hash_password(payload.password),
        full_name=payload.full_name,
        is_active=True,
    )
    db.add(user)
    db.flush()
    return user


def authenticate(db: Session, payload: LoginRequest) -> User:
    user = db.query(User).filter(User.email == payload.email).one_or_none()
    if (
        user is None
        or not user.is_active
        or not verify_password(payload.password, user.hashed_password)
    ):
        raise InvalidCredentialsError("Invalid email or password")
    return user


def issue_token_pair(user: User) -> TokenPair:
    access_token = create_token(str(user.id), "access", {"org": str(user.organization_id)})
    refresh_token = create_token(str(user.id), "refresh")
    return TokenPair(access_token=access_token, refresh_token=refresh_token)
