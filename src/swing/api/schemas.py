"""HTTP response contracts, separate from raw claims and computed numeric results."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class HealthResponse(BaseModel):
    """API liveness, not database connectivity or calculation readiness."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    status: Literal["ok"]
    scope: Literal["api"]
    mode: Literal["scaffold"]


# The parts of a set's report.json an evening's listing entry repeats, as the report holds them;
# every other key of the report is ignored here and served whole by the evening route.


class ReportRun(BaseModel):
    model_config = ConfigDict(frozen=True)

    calculation_run_id: str
    snapshot_as_of: str
    as_of: str


class ReportOutcome(BaseModel):
    model_config = ConfigDict(frozen=True)

    kind: str
    headline: str


class ReportStage6(BaseModel):
    model_config = ConfigDict(frozen=True)

    # null when the session after the cutoff is not in the session list
    session_date: str | None


class ReportHead(BaseModel):
    model_config = ConfigDict(frozen=True)

    run: ReportRun
    outcome: ReportOutcome
    stage_6: ReportStage6 | None
    candidates: list[object]


class NewestResponse(BaseModel):
    """The newest evening's name; None before the first."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str | None


class AcceptedEntry(BaseModel):
    """A listed evening whose set is served: its report's head and candidate-row count."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    status: Literal["accepted"] = "accepted"
    run: ReportRun
    outcome: ReportOutcome
    stage_6: ReportStage6 | None
    candidate_count: int


class RefusedEntry(BaseModel):
    """A listed evening whose set is not served, and why."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    status: Literal["refused"] = "refused"
    reason: str


class EveningsResponse(BaseModel):
    """A page of the evenings under the root, newest first, and whether older ones remain."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    evenings: list[Annotated[AcceptedEntry | RefusedEntry, Field(discriminator="status")]]
    more: bool
