from fastapi import FastAPI
from pydantic import BaseModel

from herald.core.config import get_settings


class HealthResponse(BaseModel):
    status: str
    environment: str


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(title="Herald", version="0.1.0")

    # Cloud Run calls this to decide whether the container can take traffic.
    @app.get("/healthz", tags=["ops"])
    def healthz() -> HealthResponse:
        return HealthResponse(status="ok", environment=settings.environment)

    return app


app = create_app()
