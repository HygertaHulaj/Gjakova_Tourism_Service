from math import ceil
from typing import Any

from pydantic import BaseModel, Field


class Page[T](BaseModel):
    """A page of results. `page` is 1-based."""

    items: list[T]
    total: int = Field(ge=0)
    page: int = Field(ge=1)
    size: int = Field(ge=1)
    pages: int = Field(ge=0)

    @classmethod
    def build(cls, items: list[T], total: int, page: int, size: int) -> "Page[T]":
        return cls(items=items, total=total, page=page, size=size, pages=ceil(total / size) if total else 0)


class ErrorDetail(BaseModel):
    code: str = Field(examples=["not_found"])
    message: str = Field(examples=["Place not found."])
    details: Any | None = None
    request_id: str | None = Field(default=None, examples=["3f2b8c0e9a1d4e6f8b7c5a4d3e2f1a0b"])


class ErrorResponse(BaseModel):
    """Shape of every error response (documented in OpenAPI)."""

    error: ErrorDetail


ERROR_RESPONSES: dict[int | str, dict[str, Any]] = {
    422: {"model": ErrorResponse, "description": "Validation error"},
    500: {"model": ErrorResponse, "description": "Unexpected error"},
}
NOT_FOUND_RESPONSE: dict[int | str, dict[str, Any]] = {404: {"model": ErrorResponse, "description": "Not found"}}
