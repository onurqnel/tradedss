"""HTTP response contracts, separate from raw claims and computed numeric results."""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class HealthResponse(BaseModel):
    """API liveness, not database connectivity or calculation readiness."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    status: Literal["ok"]
    scope: Literal["api"]
    mode: Literal["scaffold"]
