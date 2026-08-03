import uuid

from pydantic import EmailStr, Field

from app.schemas.common import ApiModel


class UserRegister(ApiModel):
    email: EmailStr
    password: str = Field(min_length=10, max_length=128)
    full_name: str = Field(min_length=1, max_length=255)
    organization_name: str = Field(min_length=1, max_length=255)


class UserRead(ApiModel):
    id: uuid.UUID
    email: EmailStr
    full_name: str
    organization_id: uuid.UUID
    role_name: str
    is_active: bool


class LoginRequest(ApiModel):
    email: EmailStr
    password: str


class TokenPair(ApiModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"


class RefreshRequest(ApiModel):
    refresh_token: str
