"""Shared authenticated FastAPI HTTP client."""
import frontend.api as legacy_api
from frontend.config.settings import get_api_base_url
from frontend.utils.exceptions import APIClientError, ForbiddenError, UnauthorizedError


class APIClient:
    def __init__(self, token: str | None = None, base_url: str | None = None):
        self.base_url = (base_url or get_api_base_url()).rstrip("/")
        self.token = token

    def request(
        self,
        method: str,
        path: str,
        *,
        params: dict | None = None,
        json: dict | None = None,
        files=None,
        timeout: int = 12,
        raw: bool = False,
    ):
        headers = {"Authorization": f"Bearer {self.token}"} if self.token else {}
        try:
            response = legacy_api.requests.request(
                method,
                f"{self.base_url}{path}",
                params=params,
                json=json,
                files=files,
                headers=headers,
                timeout=timeout,
            )
        except legacy_api.requests.RequestException as exc:
            raise APIClientError(f"AURA API is unavailable: {exc}") from exc

        if not response.ok:
            error_payload = None
            try:
                error_payload = response.json()
                detail = error_payload.get("detail", "Request failed")
                if isinstance(detail, dict):
                    detail = detail.get("message", "Request validation failed")
                if not isinstance(detail, str):
                    detail = "Request validation failed"
            except (ValueError, AttributeError):
                detail = "Request failed"

            request_id = response.headers.get("X-Request-ID")
            if not request_id and isinstance(error_payload, dict):
                request_id = error_payload.get("request_id")
            if request_id:
                detail = f"{detail} (request ID: {request_id})"

            if response.status_code == 401:
                raise UnauthorizedError(detail, response.status_code, error_payload)
            if response.status_code == 403:
                raise ForbiddenError(detail, response.status_code, error_payload)
            raise APIClientError(detail, response.status_code, error_payload)

        if raw:
            return response.content
        if response.content:
            try:
                return response.json()
            except ValueError:
                return response.text
        return None

    def get(self, path: str, **kwargs):
        return self.request("GET", path, **kwargs)

    def post(self, path: str, **kwargs):
        return self.request("POST", path, **kwargs)

    def put(self, path: str, **kwargs):
        return self.request("PUT", path, **kwargs)
