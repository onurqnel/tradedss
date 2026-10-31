"""Service liveness and the evening artifact sets, read only, through the evening-set store.
Nothing is computed here but the number of a report's candidate rows; the listing keeps each
local set's entry while the set's token holds, and reads any other store's sets afresh, eight at
a time."""

import functools
from collections.abc import Hashable
from concurrent.futures import ThreadPoolExecutor
from typing import Annotated, Final

from fastapi import APIRouter, Depends, HTTPException, Response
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
    LocalEvenings,
    RefusedEvening,
    evening_store,
    read_evening,
    read_set,
)

NOT_A_REPORT: Final = (
    "report.json is not a report document: its run, outcome, stage_6 or candidates is missing "
    "or malformed"
)
# a Storage set is some seven requests: as many sets at once as the evidence upload sends, so a
# listing stays inside the client's 10 s for longer
READS_IN_FLIGHT: Final = 8

router = APIRouter()
# the evening root the demo writes; the production app serves the signed-in user's Storage instead
Store = Annotated[EveningStore, Depends(evening_store)]


@router.get("/health", tags=["system"], response_model=HealthResponse)
async def health(response: Response) -> HealthResponse:
    """Confirm the HTTP service is alive without touching external systems."""
    response.headers["Cache-Control"] = "no-store"
    return HealthResponse(status="ok", scope="api", mode="scaffold")


@router.get("/evenings", tags=["evenings"], response_model=EveningsResponse)
def evenings(response: Response, store: Store) -> EveningsResponse:
    """The evening artifact sets, newest first, a refused one with its reason."""
    response.headers["Cache-Control"] = "no-store"
    listing = store.listing()
    if isinstance(store, LocalEvenings):
        return EveningsResponse(evenings=[_listed(store, name, token) for name, token in listing])
    # a store made per request around a user's token would never hit the cache, and would grow it
    with ThreadPoolExecutor(max_workers=READS_IN_FLIGHT) as pool:
        return EveningsResponse(
            evenings=list(pool.map(lambda item: _entry(read_set(store, item[0])), listing))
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
def evening(evening_id: str, store: Store) -> Response:
    """The evening's report.json bytes as its set holds them."""
    found = read_evening(store, evening_id)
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
        session_date=evening.session_date,
        run=head.run,
        outcome=head.outcome,
        stage_6=head.stage_6,
        candidate_count=len(head.candidates),
    )


def _head(report: bytes) -> ReportHead | None:
    """None for a report without the head the listing repeats (`read_side` never checks
    report.json), so one hand-edited file cannot fail the whole listing."""
    try:
        return ReportHead.model_validate_json(report)
    except ValidationError:
        return None
