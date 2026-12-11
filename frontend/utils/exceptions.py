"""Frontend exception types."""


class APIClientError(RuntimeError):
    def __init__(self, message: str, status_code: int | None = None, payload=None):
        super().__init__(message)
        self.status_code = status_code
        self.payload = payload
        self.request_id = (payload or {}).get("request_id") if isinstance(payload, dict) else None


class UnauthorizedError(APIClientError):
    """Raised when the bearer token is missing or expired (HTTP 401)."""


class ForbiddenError(APIClientError):
    """Raised when the user lacks RBAC permissions (HTTP 403)."""


class DataConsistencyError(ValueError):
    """Raised when backend metrics fail consistency validation."""
