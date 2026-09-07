"""Only service liveness is exposed until stored calculation results exist."""

from fastapi import APIRouter, Response

from swing.api.schemas import HealthResponse

router = APIRouter()


@router.get("/health", tags=["system"], response_model=HealthResponse)
async def health(response: Response) -> HealthResponse:
    """Confirm the HTTP service is alive without touching external systems."""
    response.headers["Cache-Control"] = "no-store"
    return HealthResponse(status="ok", scope="api", mode="scaffold")
