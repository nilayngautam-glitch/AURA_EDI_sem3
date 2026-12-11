"""Authentication service communicating strictly with FastAPI auth endpoints."""
from frontend.models.auth_models import AuthSessionResponse
from frontend.services.api_client import APIClient


class AuthService:
    def __init__(self, client: APIClient):
        self.client = client

    def get_health(self) -> dict:
        return self.client.get("/api/health", timeout=1.2) or {}

    def login(self, *, email: str, password: str, tenant_id: str | None = None) -> AuthSessionResponse:
        payload: dict = {"email": email.strip(), "password": password}
        if tenant_id:
            payload["tenant_id"] = tenant_id
        data = self.client.post("/api/auth/login", json=payload, timeout=12)
        return AuthSessionResponse.model_validate(data)

    def signup(
        self,
        *,
        full_name: str,
        email: str,
        password: str,
        organization_name: str,
        industry: str | None = None,
    ) -> AuthSessionResponse:
        payload: dict = {
            "full_name": full_name.strip(),
            "email": email.strip(),
            "password": password,
            "organization_name": organization_name.strip(),
            "industry": industry.strip() if industry else None,
        }
        data = self.client.post("/api/auth/signup", json=payload, timeout=15)
        return AuthSessionResponse.model_validate(data)
