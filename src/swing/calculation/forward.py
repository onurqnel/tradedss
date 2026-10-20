"""Fixed-horizon forward returns of an evening watchlist: a measurement, never a simulated trade.

For a watchlist row of a run with session `d` and a horizon `h`, the entry is the open of the
first session after `d` and the exit the close of the `h`-th session after `d`, both on the
total-return basis (design 02: relative returns use total-return series), so a dividend inside
the window is carried and `r = exit / entry - 1`. Sessions come from the calendar: a holiday is
not one, an early close is. A horizon whose exit session lies after the later dataset's last
final session is pending; otherwise a missing entry or exit bar makes it unknown; both are
counted, never filled. Each value is quantized once under decimal-v1 and the series read the
quantized row values. No clock, file or network.
"""

import bisect
from collections.abc import Iterator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import dataclass, replace
from datetime import date, datetime
from decimal import Decimal, DecimalException
from enum import StrEnum
from typing import Final, final

from swing.calculation.contracts import CanonicalValue, ContractError
from swing.calculation.features import n_session_return
from swing.calculation.numeric import (
    NumericPolicyError,
    canonical_numeric_text,
    numeric_localcontext,
    quantize_contract_value,
)
from swing.calculation.reasons import Stage, StageStatus
from swing.calculation.series import SelectedBars, validate_sessions
from swing.calculation.timebase import canonical_instant_text
from swing.calculation.types import PriceBasis, SessionWindow

HORIZONS: Final = (5, 10, 20)
# the verdict rule of the contract: a change is a new contract version
MEASURE_CONTRACT: Final = "forward-measure-v1"
PRIMARY_HORIZON: Final = 10
MIN_SESSIONS: Final = 60
Z_ONE_SIDED_95: Final = Decimal("1.645")
MAX_UNKNOWN_SHARE: Final = Decimal("0.10")


class HorizonStatus(StrEnum):
    KNOWN = "known"
    PENDING = "pending"
    UNKNOWN = "unknown"


@final
@dataclass(frozen=True, slots=True)
class WatchlistRun:
    """One original run as the measurement reads it: the result it hashes to, its `d`, its
    benchmark, its watchlist in rank order and its universe (the members the universe passed)."""

    result_hash: str
    session_date: date
    benchmark_instrument_id: str
    watchlist: tuple[str, ...]
    universe: tuple[str, ...]


@final
@dataclass(frozen=True, slots=True)
class RowHorizon:
    """One watchlist row at one horizon; a value or count is None unless it was measured."""

    result_hash: str
    session_date: date
    rank: int
    instrument_id: str
    horizon: int
    status: HorizonStatus
    entry_session: date
    exit_session: date
    stock_return: Decimal | None
    benchmark_return: Decimal | None
    benchmark_excess: Decimal | None
    universe_mean: Decimal | None
    universe_members: int | None
    universe_missing: int | None
    universe_excess: Decimal | None


def row_horizons(
    runs: Sequence[WatchlistRun],
    *,
    sessions: Sequence[SessionWindow],
    bars: SelectedBars,
    last_session: date,
) -> tuple[RowHorizon, ...]:
    """Every watchlist row of every run at each horizon, in run order, then rank, then horizon."""
    ordered = validate_sessions(sessions)
    dates = [session.session_date for session in ordered]
    rows: list[RowHorizon] = []
    for run in runs:
        if not dates or dates[0] > run.session_date:
            raise ContractError(f"the sessions must start by the run's session {run.session_date}")
        first = bisect.bisect_right(dates, run.session_date)
        for rank, instrument_id in enumerate(run.watchlist, start=1):
            for horizon in HORIZONS:
                if first + horizon > len(ordered):
                    raise ContractError(
                        f"the sessions end before the {horizon}th session after "
                        f"{run.session_date}; the calendar's coverage must reach it"
                    )
                entry, exit_ = ordered[first], ordered[first + horizon - 1]
                row = RowHorizon(
                    result_hash=run.result_hash,
                    session_date=run.session_date,
                    rank=rank,
                    instrument_id=instrument_id,
                    horizon=horizon,
                    status=HorizonStatus.PENDING,
                    entry_session=entry.session_date,
                    exit_session=exit_.session_date,
                    stock_return=None,
                    benchmark_return=None,
                    benchmark_excess=None,
                    universe_mean=None,
                    universe_members=None,
                    universe_missing=None,
                    universe_excess=None,
                )
                if exit_.session_date > last_session:
                    rows.append(row)
                    continue
                stock = _return(bars, instrument_id, entry, exit_)
                if stock is None:
                    rows.append(replace(row, status=HorizonStatus.UNKNOWN))
                    continue
                benchmark = _return(bars, run.benchmark_instrument_id, entry, exit_)
                members = [_return(bars, member, entry, exit_) for member in run.universe]
                known = [value for value in members if value is not None]
                mean = _average(known) if known else None
                rows.append(
                    replace(
                        row,
                        status=HorizonStatus.KNOWN,
                        stock_return=_quantized(stock),
                        benchmark_return=_quantized(benchmark),
                        benchmark_excess=_excess(stock, benchmark),
                        universe_mean=_quantized(mean),
                        universe_members=len(known),
                        universe_missing=len(members) - len(known),
                        universe_excess=_excess(stock, mean),
                    )
                )
    return tuple(rows)


class Control(StrEnum):
    BENCHMARK = "benchmark"
    UNIVERSE = "universe"


class Verdict(StrEnum):
    EDGE = "evidence_of_edge"
    NO_EVIDENCE = "no_evidence"
    INSUFFICIENT = "insufficient"


@final
@dataclass(frozen=True, slots=True)
class SeriesStatistics:
    """One horizon against one control: the rows by status, the session series (each entry
    session's mean excess, in session order), its mean and its Newey-West standard error."""

    horizon: int
    control: Control
    rows: int
    known: int
    pending: int
    unknown: int
    sessions: int
    series: tuple[tuple[date, Decimal], ...]
    mean: Decimal | None
    standard_error: Decimal | None


@final
@dataclass(frozen=True, slots=True)
class Measurement:
    rows: tuple[RowHorizon, ...]
    statistics: tuple[SeriesStatistics, ...]
    verdict: Verdict
    bound: Decimal | None


def watchlist_run_from_document(
    document: Mapping[str, CanonicalValue], *, result_hash: str, benchmark_instrument_id: str
) -> tuple[WatchlistRun, str]:
    """The run a canonical result document records (`d`, the watchlist in rank order, the
    members the universe passed) and its setup's definition hash; another shape is refused."""
    snapshot = document.get("snapshot")
    if not isinstance(snapshot, dict):
        raise ContractError("the result holds no snapshot object")
    session_date, setup_hash = snapshot.get("session_date"), snapshot.get("setup_definition_hash")
    watchlist, evaluations = snapshot.get("watchlist"), snapshot.get("evaluations")
    if not (
        isinstance(session_date, str)
        and isinstance(setup_hash, str)
        and isinstance(watchlist, list)
        and isinstance(evaluations, list)
    ):
        raise ContractError("the snapshot lacks its session date, setup hash, watchlist or stages")
    ranked: list[str] = []
    for rank, row in enumerate(watchlist, start=1):
        if not isinstance(row, dict) or row.get("rank") != rank:
            raise ContractError(f"the watchlist's row {rank} is not ranked {rank}")
        ranked.append(_text(row.get("instrument_id")))
    universe = tuple(
        _text(item.get("instrument_id"))
        for item in evaluations
        if isinstance(item, dict)
        and item.get("stage") == Stage.UNIVERSE.value
        and item.get("status") == StageStatus.PASS.value
    )
    try:
        day = date.fromisoformat(session_date)
    except ValueError:
        raise ContractError(f"the snapshot's session date {session_date!r} is no date") from None
    run = WatchlistRun(
        result_hash=result_hash,
        session_date=day,
        benchmark_instrument_id=benchmark_instrument_id,
        watchlist=tuple(ranked),
        universe=universe,
    )
    return run, setup_hash


def measure(
    runs: Sequence[WatchlistRun],
    *,
    sessions: Sequence[SessionWindow],
    bars: SelectedBars,
    last_session: date,
) -> Measurement:
    """Every row at every horizon, each horizon against each control, and the verdict of the
    primary series: `PRIMARY_HORIZON` against the universe mean."""
    rows = row_horizons(runs, sessions=sessions, bars=bars, last_session=last_session)
    statistics = tuple(
        series_statistics(rows, horizon=horizon, control=control)
        for horizon in HORIZONS
        for control in Control
    )
    primary = next(
        s for s in statistics if s.horizon == PRIMARY_HORIZON and s.control is Control.UNIVERSE
    )
    return Measurement(rows, statistics, verdict(primary), one_sided_bound(primary))


def measurement_document(
    measurement: Measurement,
    *,
    runs: Sequence[WatchlistRun],
    dataset_manifest_hash: str,
    dataset_as_of: datetime,
    cutoff_session: date,
    calendar_hash: str,
) -> dict[str, CanonicalValue]:
    """The `forward-measure-v1` document: the inputs' hashes, the cutoff the bars were selected at
    and the dataset's last final session (neither is in the manifest hash), the rule, each row at
    each horizon, each series and the verdict; no clock, so the same inputs give the same bytes."""
    return {
        "measure_contract": MEASURE_CONTRACT,
        "dataset_manifest_hash": dataset_manifest_hash,
        "dataset_as_of": canonical_instant_text(dataset_as_of),
        "cutoff_session": cutoff_session.isoformat(),
        "calendar_hash": calendar_hash,
        "rule": {
            "horizons": list(HORIZONS),
            "primary_horizon": PRIMARY_HORIZON,
            "primary_control": Control.UNIVERSE.value,
            "min_sessions": MIN_SESSIONS,
            "z_one_sided_95": canonical_numeric_text(Z_ONE_SIDED_95),
            "max_unknown_share": canonical_numeric_text(MAX_UNKNOWN_SHARE),
        },
        "runs": [
            {"result_hash": run.result_hash, "session_date": run.session_date.isoformat()}
            for run in runs
        ],
        "rows": [_row_document(row) for row in measurement.rows],
        "statistics": [_statistics_document(s) for s in measurement.statistics],
        "verdict": measurement.verdict.value,
        "bound": _optional_text(measurement.bound),
    }


def series_statistics(
    rows: Sequence[RowHorizon], *, horizon: int, control: Control
) -> SeriesStatistics:
    """The rows at `horizon` by status, a known row whose control is unknown counted unknown; the
    known excesses of one session are averaged first, and the session means, in session order,
    give the mean and, from two sessions on, the Newey-West standard error at lag
    `horizon - 1` (the windows overlap)."""
    at_horizon = [row for row in rows if row.horizon == horizon]
    by_session: dict[date, list[Decimal]] = {}
    for row in at_horizon:
        excess = row.universe_excess if control is Control.UNIVERSE else row.benchmark_excess
        if row.status is HorizonStatus.KNOWN and excess is not None:
            by_session.setdefault(row.session_date, []).append(excess)
    series = tuple((day, _mean(by_session[day])) for day in sorted(by_session))
    means = [mean for _, mean in series]
    known = sum(len(values) for values in by_session.values())
    pending = sum(1 for row in at_horizon if row.status is HorizonStatus.PENDING)
    return SeriesStatistics(
        horizon=horizon,
        control=control,
        rows=len(at_horizon),
        known=known,
        pending=pending,
        unknown=len(at_horizon) - known - pending,
        sessions=len(series),
        series=series,
        mean=_mean(means) if means else None,
        standard_error=(
            newey_west_standard_error(means, lag=horizon - 1) if len(means) >= 2 else None
        ),
    )


def newey_west_standard_error(series: Sequence[Decimal], *, lag: int) -> Decimal:
    """`sqrt(S / n)` with `S = g(0) + 2 * sum over k = 1..lag of (1 - k / (lag + 1)) * g(k)` and
    `g(k)` the sum of `(x[t] - mean) * (x[t - k] - mean)` over t >= k divided by n: Newey and
    West's Bartlett weights over the series positions; a lag past the series adds nothing. One
    value has no spread to estimate, so a series needs two."""
    count = len(series)
    if count < 2 or lag < 0:
        raise ContractError("a standard error needs two values or more and a lag of 0 or more")
    mean = _average(series)
    with _policy():
        deviations = [value - mean for value in series]

        def autocovariance(k: int) -> Decimal:
            products = (deviations[t] * deviations[t - k] for t in range(k, count))
            return sum(products, Decimal(0)) / count

        long_run_variance = autocovariance(0) + 2 * sum(
            (
                (1 - Decimal(k) / (lag + 1)) * autocovariance(k)
                for k in range(1, min(lag, count - 1) + 1)
            ),
            Decimal(0),
        )
        error = (long_run_variance / count).sqrt()
    return quantize_contract_value(error)


def verdict(primary: SeriesStatistics) -> Verdict:
    """The pre-registered rule: insufficient below `MIN_SESSIONS` sessions or with more than
    `MAX_UNKNOWN_SHARE` of the evaluated (known or unknown) rows unknown; else evidence of edge
    when `mean - Z_ONE_SIDED_95 * SE` is above 0, no evidence when it is not."""
    bound = one_sided_bound(primary)
    if bound is None or primary.sessions < MIN_SESSIONS:
        return Verdict.INSUFFICIENT
    with _policy():
        if primary.unknown > MAX_UNKNOWN_SHARE * (primary.known + primary.unknown):
            return Verdict.INSUFFICIENT
    return Verdict.EDGE if bound > 0 else Verdict.NO_EVIDENCE


def one_sided_bound(statistics: SeriesStatistics) -> Decimal | None:
    """`mean - Z_ONE_SIDED_95 * SE`, the one-sided 95 % lower bound; None without one."""
    if statistics.mean is None or statistics.standard_error is None:
        return None
    with _policy():
        bound = statistics.mean - Z_ONE_SIDED_95 * statistics.standard_error
    return quantize_contract_value(bound)


@contextmanager
def _policy() -> Iterator[None]:
    """decimal-v1 for one step, a trapped signal raised as `NumericPolicyError`."""
    with numeric_localcontext():
        try:
            yield
        except DecimalException as failure:
            raise NumericPolicyError(f"decimal-v1 rejects a forward step: {failure!r}") from None


def _average(values: Sequence[Decimal]) -> Decimal:
    with _policy():
        return sum(values, Decimal(0)) / len(values)


def _mean(values: Sequence[Decimal]) -> Decimal:
    return quantize_contract_value(_average(values))


def _row_document(row: RowHorizon) -> dict[str, CanonicalValue]:
    return {
        "result_hash": row.result_hash,
        "session_date": row.session_date.isoformat(),
        "rank": row.rank,
        "instrument_id": row.instrument_id,
        "horizon": row.horizon,
        "status": row.status.value,
        "entry_session": row.entry_session.isoformat(),
        "exit_session": row.exit_session.isoformat(),
        "stock_return": _optional_text(row.stock_return),
        "benchmark_return": _optional_text(row.benchmark_return),
        "benchmark_excess": _optional_text(row.benchmark_excess),
        "universe_mean": _optional_text(row.universe_mean),
        "universe_members": row.universe_members,
        "universe_missing": row.universe_missing,
        "universe_excess": _optional_text(row.universe_excess),
    }


def _statistics_document(statistics: SeriesStatistics) -> dict[str, CanonicalValue]:
    return {
        "horizon": statistics.horizon,
        "control": statistics.control.value,
        "rows": statistics.rows,
        "known": statistics.known,
        "pending": statistics.pending,
        "unknown": statistics.unknown,
        "sessions": statistics.sessions,
        "series": [
            {"session_date": day.isoformat(), "mean": canonical_numeric_text(mean)}
            for day, mean in statistics.series
        ],
        "mean": _optional_text(statistics.mean),
        "standard_error": _optional_text(statistics.standard_error),
    }


def _optional_text(value: Decimal | None) -> str | None:
    return None if value is None else canonical_numeric_text(value)


def _text(value: CanonicalValue) -> str:
    if not isinstance(value, str) or not value:
        raise ContractError(f"an instrument id must be non-empty text, not {value!r}")
    return value


def _return(
    bars: SelectedBars, instrument_id: str, entry: SessionWindow, exit_: SessionWindow
) -> Decimal | None:
    """The total-return `r` over the window; None when either bar is missing or the entry is 0."""
    by_start = bars.get((instrument_id, PriceBasis.TOTAL_RETURN), {})
    first, last = by_start.get(entry.open_at), by_start.get(exit_.open_at)
    if first is None or last is None:
        return None
    with _policy():
        return n_session_return(first.open, last.close)


def _excess(stock: Decimal, control: Decimal | None) -> Decimal | None:
    if control is None:
        return None
    with _policy():
        excess = stock - control
    return quantize_contract_value(excess)


def _quantized(value: Decimal | None) -> Decimal | None:
    return None if value is None else quantize_contract_value(value)
