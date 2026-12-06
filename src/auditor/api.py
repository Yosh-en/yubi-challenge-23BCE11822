"""HTTP API. Authenticated, size limited and stateless, so it can be replicated."""
import hmac
from typing import Any

from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field

from .config import Settings
from .engine import Auditor
from .models import AuditResult

MIN_KEY_LENGTH = 32


class BodyLimit:
    """Rejects large bodies while they arrive, even without a Content-Length header."""

    def __init__(self, app: Any, limit: int):
        self.app, self.limit = app, limit

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        body, more = b"", True
        while more:
            message = await receive()
            if message["type"] == "http.disconnect":
                return None
            body += message.get("body", b"")
            more = message.get("more_body", False)
            if len(body) > self.limit:
                return await JSONResponse({"detail": "request body too large"}, 413)(scope, receive, send)
        replayed = False

        async def replay():
            nonlocal replayed
            if replayed:
                return await receive()
            replayed = True
            return {"type": "http.request", "body": body, "more_body": False}

        return await self.app(scope, replay, send)


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the API. Refuses to start without a strong key, so it cannot run open."""
    settings = settings or Settings.from_env()
    if len(settings.api_key) < MIN_KEY_LENGTH:
        raise RuntimeError(f"AUDIT_API_KEY must be set and at least {MIN_KEY_LENGTH} characters")
    auditor = Auditor(settings)

    class Batch(BaseModel):
        model_config = ConfigDict(extra="forbid")
        # Each call is validated by the auditor, so one bad call does not reject the batch.
        calls: list[dict[str, Any]] = Field(min_length=1, max_length=settings.max_batch)

    def require_key(x_api_key: str = Header(default="")) -> None:
        """Compare the key in constant time, so a wrong key reveals nothing."""
        if not hmac.compare_digest(x_api_key.encode(), settings.api_key.encode()):
            raise HTTPException(401, "invalid or missing API key")

    app = FastAPI(title="Voice Agent Auditor", docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(BodyLimit, limit=settings.max_body_bytes)

    @app.exception_handler(Exception)
    async def hide_internals(request: Request, exc: Exception) -> JSONResponse:
        return JSONResponse({"detail": "internal error"}, 500)

    @app.get("/health")
    def health() -> dict:
        """Liveness probe. Unauthenticated on purpose, and says nothing else."""
        return {"status": "ok"}

    @app.post("/v1/audit", dependencies=[Depends(require_key)])
    def audit(batch: Batch) -> list[AuditResult]:
        """Audit a batch. One bad call is reported, never fatal to the others."""
        return [auditor.audit(call) for call in batch.calls]

    return app
