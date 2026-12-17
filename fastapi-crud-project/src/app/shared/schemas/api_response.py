
from typing import Any

from pydantic import BaseModel, Field


class APIResponse(BaseModel):
    success: bool = True
    message: str = "Request successful"
    data: Any | None = None
    errors: Any | None = None


class PaginatedResponse(BaseModel):
    success: bool = True
    message: str = "Data retrieved successfully"
    data: list[Any] = Field(default_factory=list)
    total: int = 0
    page: int = 1
    size: int = 10
    pages: int = 0
