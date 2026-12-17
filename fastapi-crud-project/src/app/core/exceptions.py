class ResourceNotFoundError(Exception):
    """Raised when a requested resource does not exist."""


class ResourceConflictError(Exception):
    """Raised when a resource conflicts with an existing record."""