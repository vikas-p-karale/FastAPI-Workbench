
from typing import Any


def success_response(
    message: str = "Success",
    data: Any = None,
) -> dict[str, Any]:
    """Return a standardized success response."""
    return {
        "success": True,
        "message": message,
        "data": data,
    }


def error_response(
    message: str = "Something went wrong",
    errors: Any = None,
) -> dict[str, Any]:
    """Return a standardized error response."""
    return {
        "success": False,
        "message": message,
        "errors": errors,
    }
