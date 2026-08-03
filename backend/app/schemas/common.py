from pydantic import BaseModel, ConfigDict


class ApiModel(BaseModel):
    """Base for all request/response schemas: rejects unexpected fields so a
    typo or an injected extra field fails validation instead of being
    silently ignored, and reads directly from ORM instances."""

    model_config = ConfigDict(extra="forbid", from_attributes=True)


class ErrorDetail(ApiModel):
    code: str
    message: str
    field: str | None = None


class ErrorResponse(ApiModel):
    detail: list[ErrorDetail] | str
