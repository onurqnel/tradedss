"""Service liveness and the evening artifact sets, read only (#52), through the evening-set store
(#59). Nothing is computed here but the number of a report's candidate rows, which the listing
repeats beside the report's head; the listing keeps each set's entry while the set's token holds
(#56: the local store's token is the set's lstat signature)."""

import functools
from collections.abc import Hashable
from typing import Final

from fastapi import APIRouter, HTTPException, Response
from pydantic import ValidationError

from swing.api.schemas import (
    AcceptedEntry,
    EveningsResponse,
    HealthResponse,
    RefusedEntry,
    ReportHead,
)
from swing.infrastructure.evenings import (
    Evening,
    EveningStore,
    RefusedEvening,
    evening_store,
    read_evening,
    read_set,
)

NOT_A_REPORT: Final = (
    "report.json is not a report document: its run, outcome, stage_6 or candidates is missing "
    "or malformed"
)

router = APIRouter()


@router.get("/health", tags=["system"], response_model=HealthResponse)
async def health(response: Response) -> HealthResponse:
    """Confirm the HTTP service is alive without touching external systems."""
    response.headers["Cache-Control"] = "no-store"
    return HealthResponse(status="ok", scope="api", mode="scaffold")


@router.get("/evenings", tags=["evenings"], response_model=EveningsResponse)
def evenings(response: Response) -> EveningsResponse:
    """The evening artifact sets, newest first, a refused one with its reason."""
    response.headers["Cache-Control"] = "no-store"
    store = evening_store()
    return EveningsResponse(
        evenings=[_listed(store, name, token) for name, token in store.listing()]
    )


@router.get(
    "/evenings/{evening_id}",
    tags=["evenings"],
    response_class=Response,
    responses={
        200: {"content": {"application/json": {}}, "description": "The set's report.json"},
        404: {"description": "No evening of that name"},
        409: {"description": "The set is not served; the detail says why"},
    },
)
def evening(evening_id: str) -> Response:
    """The evening's report.json bytes as its set holds them."""
    found = read_evening(evening_store(), evening_id)
    if found is None:
        raise HTTPException(status_code=404, detail="no evening of that name")
    if isinstance(found, RefusedEvening):
        raise HTTPException(status_code=409, detail=found.reason)
    if _head(found.report) is None:
        raise HTTPException(status_code=409, detail=NOT_A_REPORT)
    return Response(
        found.report, media_type="application/json", headers={"Cache-Control": "no-store"}
    )


def _listed(store: EveningStore, name: str, token: Hashable | None) -> AcceptedEntry | RefusedEntry:
    """The set's entry, kept while its token holds; a set without one is read every time."""
    return _entry(read_set(store, name)) if token is None else _cached_entry(store, name, token)


# ponytail: the first listing after an API start reads every set (39 ms a real one), so past ~250
# sets it outlasts the client's 10 s once and the retry is fast; a replaced set's entry (3 KiB)
# stays until a restart; an in-place, same-size edit within one timestamp tick can go unseen, since
# sets are only ever swapped whole. Upgrade path: paging, or heads written at demo time.
@functools.cache
def _cached_entry(store: EveningStore, name: str, _token: Hashable) -> AcceptedEntry | RefusedEntry:
    return _entry(read_set(store, name))


def _entry(evening: Evening) -> AcceptedEntry | RefusedEntry:
    if isinstance(evening, RefusedEvening):
        return RefusedEntry(id=evening.evening_id, reason=evening.reason)
    head = _head(evening.report)
    if head is None:
        return RefusedEntry(id=evening.evening_id, reason=NOT_A_REPORT)
    return AcceptedEntry(
        id=evening.evening_id,
        run=head.run,
        outcome=head.outcome,
        stage_6=head.stage_6,
        candidate_count=len(head.candidates),
    )


def _head(report: bytes) -> ReportHead | None:
    """`read_side` checks the record and the result, never report.json: a report without the
    head the listing repeats is refused on its own, so one hand-edited file cannot fail the
    whole listing."""
    try:
        return ReportHead.model_validate_json(report)
    except ValidationError:
        return None
