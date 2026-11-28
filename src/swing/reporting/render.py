"""Deterministic JSON and HTML renderings of a `Report`.

The JSON form is the `report-v2` document, for a run recorded as `canonical-output-v2` the
`report-v5` one (whose gate funnel the HTML page leaves out) and for one recorded as
`canonical-output-v3` the `report-v6` one, in the canonical JSON (sorted keys, no whitespace,
ASCII escapes): computed values are decimal-v1 text and a missing value is null beside its names.
The HTML page is built by one escaping element builder: every text that enters it passes
`html.escape` with quotes, tag names and class names are constants of this module, the style is
inline, and the page carries no script, link, image, source or hyperlink, so nothing it shows can
run or fetch anything. The same report renders to the same bytes.
"""

import html
from collections.abc import Iterable
from typing import Final, NewType

from swing.calculation.contracts import CanonicalValue, canonical_json_bytes
from swing.calculation.timebase import canonical_instant_text
from swing.calculation.types import GateFunnel
from swing.reporting.model import (
    REPORT_V5_VERSION,
    REPORT_V6_VERSION,
    BeyondLimitRow,
    BreakoutRow,
    CandidateRow,
    ClaimSection,
    ComputedBy,
    ContextBlock,
    EventCell,
    GainRankWindow,
    InstrumentRow,
    LevelsCell,
    MarketLeg,
    MarketSection,
    RawInput,
    ReclaimRow,
    ReclaimSection,
    ReplaySection,
    Report,
    ReportKind,
    RowProvenance,
    RunSection,
    SectorRow,
    SourceNoteSection,
    StageCell,
    ValueCell,
)

Markup = NewType("Markup", str)
"""HTML that the builder produced; plain text becomes markup only through `_text`."""

_STYLE: Final = (
    "body{font-family:system-ui,sans-serif;margin:1.5rem;line-height:1.4;color:#111}"
    "table{border-collapse:collapse;margin:.5rem 0}th,td{border:1px solid #bbb;padding:.2rem .4rem;"
    "text-align:left;vertical-align:top}th{background:#f2f2f2}.banner{background:#fff4d6;"
    "padding:.4rem .6rem;border-left:4px solid #d19a00}.withheld{color:#8a1c1c}"
    "pre{white-space:pre-wrap;background:#f7f7f7;padding:.5rem;border:1px solid #ddd}"
    "code{font-size:.9em}article{border-top:1px solid #ccc;margin-top:1rem}"
)


# --- JSON ----------------------------------------------------------------------------------


def report_document(report: Report) -> dict[str, CanonicalValue]:
    """The `report-v2` document; for a run recorded as `canonical-output-v2` the `report-v5` one,
    the same document plus report-v3's keys, `funnel` and each market leg's `status`; for one
    recorded as `canonical-output-v3` the `report-v6` one, report-v2's document with `funnel` and
    `gain_ranks` and its candidates' ranking return in place of the setup's levels. The renderer
    adds no value the report does not hold."""
    document: dict[str, CanonicalValue] = {
        "report_version": report.version,
        "kind": report.kind.value,
        "banner": list(report.banner),
        "run": _run_document(report.run),
        "replay": None if report.replay is None else _replay_document(report.replay),
        "outcome": {
            "kind": report.outcome.kind.value,
            "headline": report.outcome.headline,
            "notices": list(report.outcome.notices),
        },
        "stage_counts": {
            count.stage: {
                "pass": count.passed,
                "fail": count.failed,
                "unknown": count.unknown,
                **_optional_key("context", count.context),
            }
            for count in report.stage_counts
        },
        "candidates": [_candidate_document(row) for row in report.candidates],
        "beyond_limit": [
            {
                "instrument_id": row.instrument_id,
                "reason_code": row.reason_code,
                "reason_text": row.reason_text,
            }
            for row in report.beyond_limit
        ],
        "instruments": [_instrument_document(row) for row in report.instruments],
        "sectors": [_sector_document(row) for row in report.sectors],
        "stage_6": None if report.stage_6 is None else _reclaim_document(report.stage_6),
        "source_note": _note_document(report.source_note),
    }
    # a report-v2 writes none of these keys, so its bytes stay
    if report.version == REPORT_V5_VERSION:
        document["market"] = None if report.market is None else _market_document(report.market)
    if report.version in (REPORT_V5_VERSION, REPORT_V6_VERSION):
        document["funnel"] = None if report.funnel is None else _funnel_document(report.funnel)
    if report.version == REPORT_V6_VERSION:
        document["gain_ranks"] = (
            None
            if report.gain_ranks is None
            else [_gain_rank_document(window) for window in report.gain_ranks]
        )
    return document


def _gain_rank_document(window: GainRankWindow) -> dict[str, CanonicalValue]:
    return {
        "window": window.window,
        "ranked": window.ranked,
        "unknown": window.unknown,
        "ranks": [
            {"instrument_id": cell.instrument_id, "value": cell.value, "rank": cell.rank}
            for cell in window.ranks
        ],
    }


def _funnel_document(funnel: GateFunnel) -> dict[str, CanonicalValue]:
    return {
        "steps": [
            {
                "step": step.step.value,
                "reached": step.reached,
                "passed": step.passed,
                "failed": step.failed,
                "unknown": step.unknown,
            }
            for step in funnel.steps
        ],
        "context": [stage.value for stage in funnel.context],
    }


def report_json_bytes(report: Report) -> bytes:
    return canonical_json_bytes(report_document(report))


def _raw_inputs(inputs: Iterable[RawInput]) -> list[CanonicalValue]:
    return [
        {
            "input_kind": item.input_kind,
            "input_ref": item.input_ref,
            "content_hash": item.content_hash,
        }
        for item in inputs
    ]


def _optional_key(key: str, value: CanonicalValue) -> dict[str, CanonicalValue]:
    """A report-v3 key, written only when it holds a value, so a report-v2 keeps its bytes."""
    return {} if value is None else {key: value}


def _cell(cell: ValueCell) -> dict[str, CanonicalValue]:
    return {
        "name": cell.name,
        "value": cell.value,
        "unit": cell.unit,
        **_optional_key("label", cell.label),
    }


def _cells(cells: Iterable[ValueCell]) -> list[CanonicalValue]:
    return [_cell(cell) for cell in cells]


def _leg_document(leg: MarketLeg | None) -> CanonicalValue:
    if leg is None:
        return None
    return {
        "value": None if leg.value is None else _cell(leg.value),
        "edge": leg.edge,
        "reference": None if leg.reference is None else _cell(leg.reference),
        "missing": list(leg.missing),
        "status": leg.status,
    }


def _market_document(market: MarketSection) -> dict[str, CanonicalValue]:
    return {
        "statement": market.statement,
        "index": _leg_document(market.index),
        "volatility": _leg_document(market.volatility),
        "reason_code": market.reason_code,
        "reason_text": market.reason_text,
    }


def _stage_document(cell: StageCell) -> dict[str, CanonicalValue]:
    return {
        "stage": cell.stage,
        "status": cell.status,
        "reason_code": cell.reason_code,
        "reason_text": cell.reason_text,
        "values": _cells(cell.values),
        "thresholds": _cells(cell.thresholds),
        "missing": list(cell.missing),
        **_optional_key("context", cell.context),
    }


def _provenance_document(provenance: RowProvenance) -> dict[str, CanonicalValue]:
    return {
        "calculation_run_id": provenance.calculation_run_id,
        "run_manifest_hash": provenance.run_manifest_hash,
        "setup_id": provenance.setup_id,
        "setup_version": provenance.setup_version,
        "setup_definition_hash": provenance.setup_definition_hash,
        "dataset_id": provenance.dataset_id,
        "dataset_version": provenance.dataset_version,
        "dataset_manifest_hash": provenance.dataset_manifest_hash,
        "code_revision": provenance.code_revision,
        "code_revision_dirty": provenance.code_revision_dirty,
        "dependency_lock_hash": provenance.dependency_lock_hash,
        "configuration_hash": provenance.configuration_hash,
        "snapshot_as_of": provenance.snapshot_as_of,
        "as_of": provenance.as_of,
        "raw_inputs": _raw_inputs(provenance.raw_inputs),
        "computed_by": _computed_by_document(provenance.computed_by),
    }


def _computed_by_document(computed_by: ComputedBy | None) -> CanonicalValue:
    if computed_by is None:
        return None
    return {
        "calculation_run_id": computed_by.calculation_run_id,
        "code_revision": computed_by.code_revision,
        "code_revision_dirty": computed_by.code_revision_dirty,
        "dependency_lock_hash": computed_by.dependency_lock_hash,
    }


def _context_block_document(block: ContextBlock) -> dict[str, CanonicalValue]:
    values: list[CanonicalValue] = [
        {
            "name": cell.name,
            "value": cell.value,
            "unit": cell.unit,
            "missing": list(cell.missing),
            **_optional_key("label", cell.label),
        }
        for cell in block.values
    ]
    return {"label": block.label, "values": values}


def _candidate_document(row: CandidateRow | BreakoutRow) -> dict[str, CanonicalValue]:
    if isinstance(row, BreakoutRow):
        return {
            "rank": row.rank,
            "instrument_id": row.instrument_id,
            "ranking": {"ranking_return": row.ranking_return},
            "setup": {
                "setup_instance_id": row.setup_instance_id,
                "as_of": row.setup_as_of,
                "expires_at": row.expires_at,
            },
            "stages": [_stage_document(cell) for cell in row.stages],
            "provenance": _provenance_document(row.provenance),
        }
    ranking: dict[str, CanonicalValue] = {
        "sector_relative_strength": row.sector_relative_strength,
        "relative_return": row.relative_return,
        "base_width": row.base_width,
        "median_dollar_volume": row.median_dollar_volume,
    }
    if row.ranking_missing is not None:  # report-v3
        ranking["missing"] = list(row.ranking_missing)
    block = None if row.context is None else _context_block_document(row.context)
    return {
        "rank": row.rank,
        "instrument_id": row.instrument_id,
        "sector": row.sector,
        "ranking": ranking,
        "setup": {
            "setup_instance_id": row.setup_instance_id,
            "pivot": row.pivot,
            "invalidation_boundary": row.invalidation_boundary,
            "epsilon": row.epsilon,
            "as_of": row.setup_as_of,
            "expires_at": row.expires_at,
        },
        "stages": [_stage_document(cell) for cell in row.stages],
        "provenance": _provenance_document(row.provenance),
        **_optional_key("context", block),
    }


def _instrument_document(row: InstrumentRow) -> dict[str, CanonicalValue]:
    return {
        "instrument_id": row.instrument_id,
        "stages": [_stage_document(cell) for cell in row.stages],
        "provenance": _provenance_document(row.provenance),
    }


def _sector_document(row: SectorRow) -> dict[str, CanonicalValue]:
    return {
        "sector": row.sector,
        "proxy_instrument_id": row.proxy_instrument_id,
        "status": row.status,
        "reason_code": row.reason_code,
        "reason_text": row.reason_text,
        "selected": row.selected,
        "selection_rank": row.selection_rank,
        "relative_strength": row.relative_strength,
        "breadth": row.breadth,
        "member_count": row.member_count,
        "above_count": row.above_count,
        "thresholds": _cells(row.thresholds),
        "provenance": _provenance_document(row.provenance),
        **_optional_key("context", row.context),
    }


def _levels_document(levels: LevelsCell) -> dict[str, CanonicalValue]:
    return {
        "session_low_to_signal": levels.session_low_to_signal,
        "previous_session_low": levels.previous_session_low,
        "session_vwap_to_signal": levels.session_vwap_to_signal,
        "missing": list(levels.missing),
        "label": levels.label,
        "vwap_label": levels.vwap_label,
    }


def _event_document(event: EventCell) -> dict[str, CanonicalValue]:
    levels = event.reference_levels
    stored: CanonicalValue = None
    if event.stored is not None:
        stored = {
            "signal_event_id": event.stored.signal_event_id,
            "recorded_by_run": event.stored.recorded_by_run,
            "recorded_here": event.stored.recorded_here,
            "triggering_bar_revision_id": event.stored.triggering_bar_revision_id,
            "observed_bar_revision_id": event.stored.observed_bar_revision_id,
            "event_time": event.stored.event_time,
            "trigger_moved": event.stored.trigger_moved,
        }
    return {
        "event_kind": event.event_kind,
        "label": event.label,
        "instrument_id": event.instrument_id,
        "event_time": event.event_time,
        "interval_start": event.interval_start,
        "interval_end": event.interval_end,
        "close": event.close,
        "ready_at": event.ready_at,
        "idempotency_key": event.idempotency_key,
        "bar_source_hash": event.bar_source_hash,
        "closing_revision": {
            "key": event.closing_revision_key,
            "content_hash": event.closing_revision_hash,
        },
        "stored": stored,
        **_optional_key("reference_levels", None if levels is None else _levels_document(levels)),
    }


def _reclaim_row_document(row: ReclaimRow) -> dict[str, CanonicalValue]:
    return {
        "rank": row.rank,
        "instrument_id": row.instrument_id,
        "setup_instance_id": row.setup_instance_id,
        "state": row.state,
        "status": row.status,
        "reason_code": row.reason_code,
        "reason_text": row.reason_text,
        "missing": list(row.missing),
        "intervals": {"expected": row.intervals_expected, "available": row.intervals_available},
        "final": row.final,
        "finality": row.finality,
        "bars": [
            {
                "interval_start": bar.interval_start,
                "interval_end": bar.interval_end,
                "close": bar.close,
                "state": bar.state,
            }
            for bar in row.bars
        ],
        "events": [_event_document(event) for event in row.events],
        "provenance": _provenance_document(row.provenance),
    }


def _reclaim_document(section: ReclaimSection) -> dict[str, CanonicalValue]:
    return {
        "as_of": section.as_of,
        "session_date": section.session_date,
        "feed": section.feed,
        "price_basis": section.price_basis,
        "timeframe": section.timeframe,
        "rows": [_reclaim_row_document(row) for row in section.rows],
    }


def _claim_document(claim: ClaimSection) -> dict[str, CanonicalValue]:
    return {
        "shown": claim.shown,
        "statement": claim.statement,
        "raw_value_text": claim.raw_value_text,
        "evidence_start": claim.evidence_start,
        "evidence_end": claim.evidence_end,
        "evidence_text": claim.evidence_text,
        "extraction_run_id": claim.extraction_run_id,
        "extractor_type": claim.extractor_type,
    }


def _note_document(note: SourceNoteSection) -> dict[str, CanonicalValue]:
    return {
        "shown": note.shown,
        "statement": note.statement,
        "source_id": note.source_id,
        "display_name": note.display_name,
        "content_revision_id": note.content_revision_id,
        "published_at": note.published_at,
        "ready_at": note.ready_at,
        "text": note.text,
        "claim": None if note.claim is None else _claim_document(note.claim),
    }


def _run_document(run: RunSection) -> dict[str, CanonicalValue]:
    return {
        "calculation_run_id": run.calculation_run_id,
        "run_mode": run.run_mode,
        "run_manifest_hash": run.run_manifest_hash,
        "snapshot_as_of": run.snapshot_as_of,
        "as_of": run.as_of,
        "started_at": run.started_at,
        "finished_at": run.finished_at,
        "dataset": {
            "dataset_id": run.dataset_id,
            "dataset_version": run.dataset_version,
            "manifest_hash": run.dataset_manifest_hash,
            "feed": run.feed,
            "inputs": _raw_inputs(run.dataset_inputs),
        },
        "setup": {
            "setup_id": run.setup_id,
            "setup_version": run.setup_version,
            "definition_hash": run.setup_definition_hash,
            "matches_record": run.setup_matches_record,
            "title": run.setup_title,
            "status": run.setup_status,
            "approved_by": run.setup_approved_by,
            "approved_at": run.setup_approved_at,
        },
        "code_revision": run.code_revision,
        "code_revision_dirty": run.code_revision_dirty,
        "dependency_lock_hash": run.dependency_lock_hash,
        "configuration_hash": run.configuration_hash,
        "numeric_policy_version": run.numeric_policy_version,
        "time_policy_version": run.time_policy_version,
        "calendar_version": run.calendar_version,
        "tzdata_version": run.tzdata_version,
        "canonical_output_contract_version": run.canonical_output_contract_version,
        "result_hash": run.result_hash,
        "calendar_hash": run.calendar_hash,
        "corporate_actions_hash": run.corporate_actions_hash,
        "benchmark_instrument_id": run.benchmark_instrument_id,
        "sector_proxies": {sector: proxy for sector, proxy in run.sector_proxies},
    }


def _replay_document(replay: ReplaySection) -> dict[str, CanonicalValue]:
    execution = replay.execution
    return {
        "status": replay.status,
        "problems": list(replay.problems),
        "recorded_result_hash": replay.recorded_result_hash,
        "replayed_result_hash": replay.replayed_result_hash,
        "resolved_inputs": replay.resolved_inputs,
        "code_revision_matches": replay.code_revision_matches,
        "dependency_lock_matches": replay.dependency_lock_matches,
        "execution": {
            "calculation_run_id": execution.calculation_run_id,
            "started_at": canonical_instant_text(execution.started_at),
            "finished_at": canonical_instant_text(execution.finished_at),
            "code_revision": execution.code_revision,
            "code_revision_dirty": execution.code_revision_dirty,
            "dependency_lock_hash": execution.dependency_lock_hash,
        },
    }


# --- HTML ----------------------------------------------------------------------------------


def report_html_bytes(report: Report) -> bytes:
    return _page(report).encode("utf-8")


def _text(value: str) -> Markup:
    """The one door for text into the page: escaped, quotes included."""
    return Markup(html.escape(value, quote=True))


def _optional(value: str | int | bool | None) -> Markup:
    if value is None:
        return _text("null")
    if isinstance(value, bool):
        return _text("true" if value else "false")
    return _text(str(value))


def _el(tag: str, *children: Markup, css: str | None = None) -> Markup:
    """An element with a constant tag and an optional constant class; children are markup."""
    attribute = "" if css is None else f' class="{css}"'
    return Markup(f"<{tag}{attribute}>{''.join(children)}</{tag}>")


def _join(parts: Iterable[Markup]) -> Markup:
    return Markup("".join(parts))


def _table(header: Iterable[str], rows: Iterable[Iterable[Markup]]) -> Markup:
    head = _el("tr", *(_el("th", _text(name)) for name in header))
    body = _join(_el("tr", *(_el("td", cell) for cell in row)) for row in rows)
    return _el("table", _el("thead", head), _el("tbody", body))


def _pairs(pairs: Iterable[tuple[str, Markup]]) -> Markup:
    return _el(
        "table", _el("tbody", _join(_el("tr", _el("th", _text(k)), _el("td", v)) for k, v in pairs))
    )


def _code(value: str | None) -> Markup:
    return _el("code", _optional(value))


def _cells_markup(cells: Iterable[ValueCell]) -> Markup:
    """One line per cell; a label every cell carries heads the column, any other label follows
    its cell on the same line."""
    listed = tuple(cells)
    labels = {cell.label for cell in listed}
    heading = labels.pop() if len(labels) == 1 else None
    lines = (
        _el(
            "div",
            _text(
                f"{cell.name} = {cell.value} {cell.unit}"
                + ("" if heading is not None or cell.label is None else f" — {cell.label}")
            ),
        )
        for cell in listed
    )
    return _join((*(() if heading is None else (_el("div", _text(heading)),)), *lines))


def _labelled(name: str, label: str | None) -> Markup:
    """A name with its report-v3 label on the line below, or the name alone."""
    return _join((_text(name), *(() if label is None else (_el("div", _text(label)),))))


def _cell_markup(cell: ValueCell | None) -> Markup:
    """One cell's line, or nothing for a value stage 5 named missing instead."""
    return _cells_markup(() if cell is None else (cell,))


def _missing_markup(missing: Iterable[str]) -> Markup:
    names = list(missing)
    if not names:
        return _text("")
    return _el("div", _text("missing: " + ", ".join(names)), css="withheld")


def _stages_table(stages: Iterable[StageCell]) -> Markup:
    return _table(
        ("stage", "status", "reason", "values", "thresholds", "missing"),
        (
            (
                _labelled(cell.stage, cell.context),
                _text(cell.status),
                _join(
                    (
                        _code(cell.reason_code),
                        _el("div", _optional(cell.reason_text)) if cell.reason_text else _text(""),
                    )
                ),
                _cells_markup(cell.values),
                _cells_markup(cell.thresholds),
                _missing_markup(cell.missing),
            )
            for cell in stages
        ),
    )


def _provenance_markup(provenance: RowProvenance) -> Markup:
    pairs: list[tuple[str, Markup]] = [
        ("calculation run", _code(provenance.calculation_run_id)),
        ("run manifest hash", _code(provenance.run_manifest_hash)),
        (
            "setup",
            _code(
                f"{provenance.setup_id} {provenance.setup_version} "
                f"{provenance.setup_definition_hash}"
            ),
        ),
        (
            "dataset",
            _code(
                f"{provenance.dataset_id} {provenance.dataset_version} "
                f"{provenance.dataset_manifest_hash}"
            ),
        ),
        ("code revision", _code(provenance.code_revision)),
        ("working tree dirty", _optional(provenance.code_revision_dirty)),
        ("dependency lock", _code(provenance.dependency_lock_hash)),
        ("configuration", _code(provenance.configuration_hash)),
        ("daily cutoff", _code(provenance.snapshot_as_of)),
        ("information cutoff", _code(provenance.as_of)),
    ]
    computed_by = provenance.computed_by
    if computed_by is None:
        pairs.append(("computed by", _text("the recorded run")))
    else:
        pairs.extend(
            (
                (
                    "computed by",
                    _code(f"{computed_by.calculation_run_id} {computed_by.code_revision}"),
                ),
                ("computing working tree dirty", _optional(computed_by.code_revision_dirty)),
                ("computing dependency lock", _code(computed_by.dependency_lock_hash)),
            )
        )
    raw = _join(
        _el("div", _code(f"{item.input_kind} {item.input_ref} {item.content_hash}"))
        for item in provenance.raw_inputs
    )
    pairs.append(("raw inputs", raw if provenance.raw_inputs else _text("none listed")))
    return _el("details", _el("summary", _text("provenance")), _pairs(pairs))


def _value_or_missing(value: str | None, name: str) -> Markup:
    """A row value, or in a report-v3 the missing name of a null one, never 0."""
    return _missing_markup((name,)) if value is None else _text(value)


def _context_block_markup(block: ContextBlock | None) -> Markup:
    if block is None:
        return _text("")
    rows = (
        (
            _labelled(cell.name, cell.label),
            _text(cell.value or ""),
            _text(cell.unit),
            _missing_markup(cell.missing),
        )
        for cell in block.values
    )
    return _join(
        (_el("p", _text(block.label)), _table(("context value", "value", "unit", "missing"), rows))
    )


def _candidate_markup(row: CandidateRow | BreakoutRow) -> Markup:
    if isinstance(row, BreakoutRow):
        return _el(
            "article",
            _el("h3", _text(f"#{row.rank} {row.instrument_id}")),
            _pairs(
                (
                    ("ranking return", _text(row.ranking_return)),
                    ("setup instance", _code(row.setup_instance_id)),
                    ("frozen at", _code(row.setup_as_of)),
                    ("expires at", _code(row.expires_at)),
                )
            ),
            _stages_table(row.stages),
            _provenance_markup(row.provenance),
        )
    return _el(
        "article",
        _el("h3", _text(f"#{row.rank} {row.instrument_id} ({row.sector})")),
        _pairs(
            (
                (
                    "sector relative strength",
                    _value_or_missing(row.sector_relative_strength, "sector_relative_strength"),
                ),
                ("relative return", _text(row.relative_return)),
                ("base width", _value_or_missing(row.base_width, "base_width")),
                ("median dollar volume", _text(row.median_dollar_volume)),
                ("setup instance", _code(row.setup_instance_id)),
                ("pivot", _text(row.pivot)),
                ("invalidation boundary", _text(row.invalidation_boundary)),
                ("epsilon", _text(row.epsilon)),
                ("frozen at", _code(row.setup_as_of)),
                ("expires at", _code(row.expires_at)),
            )
        ),
        _context_block_markup(row.context),
        _stages_table(row.stages),
        _provenance_markup(row.provenance),
    )


def _event_markup(event: EventCell) -> Markup:
    pairs: list[tuple[str, Markup]] = [
        ("observation", _text(event.label)),
        ("event", _text(f"{event.event_kind} at {event.event_time}")),
        ("interval", _code(f"{event.interval_start} to {event.interval_end}")),
        ("close", _text(event.close)),
        ("bar ready at", _code(event.ready_at)),
        ("idempotency key", _code(event.idempotency_key)),
        ("closing revision", _code(f"{event.closing_revision_key} {event.closing_revision_hash}")),
        ("bar lineage", _code(event.bar_source_hash)),
    ]
    if event.stored is not None:
        stored = event.stored
        pairs.extend(
            (
                ("stored event", _code(str(stored.signal_event_id))),
                ("recorded by run", _code(stored.recorded_by_run)),
                ("recorded by this run", _optional(stored.recorded_here)),
                ("triggering bar revision", _code(str(stored.triggering_bar_revision_id))),
                ("this run's closing revision", _code(str(stored.observed_bar_revision_id))),
                ("trigger moved since recorded", _optional(stored.trigger_moved)),
            )
        )
    levels = event.reference_levels
    if levels is not None:
        vwap = levels.session_vwap_to_signal
        pairs.extend(
            (
                (
                    "stop reference levels",
                    _join(
                        (
                            _el(
                                "div",
                                _text(f"session_low_to_signal = {levels.session_low_to_signal}"),
                            ),
                            _el(
                                "div",
                                _text(f"previous_session_low = {levels.previous_session_low}"),
                            ),
                            _el("div", _text(levels.label)),
                        )
                    ),
                ),
                (
                    "session VWAP",
                    _join(
                        (
                            _missing_markup(levels.missing)
                            if vwap is None
                            else _el("div", _text(f"session_vwap_to_signal = {vwap}")),
                            _el("div", _text(levels.vwap_label)),
                        )
                    ),
                ),
            )
        )
    return _pairs(pairs)


def _reclaim_markup(section: ReclaimSection) -> Markup:
    rows = []
    for row in section.rows:
        bars = _table(
            ("interval start", "interval end", "close", "state"),
            (
                (
                    _code(bar.interval_start),
                    _code(bar.interval_end),
                    _text(bar.close),
                    _text(bar.state),
                )
                for bar in row.bars
            ),
        )
        rows.append(
            _el(
                "article",
                _el("h3", _text(f"#{row.rank} {row.instrument_id}: {row.state} ({row.status})")),
                _pairs(
                    (
                        ("setup instance", _code(row.setup_instance_id)),
                        (
                            "reason",
                            _join((_code(row.reason_code), _text(" "), _optional(row.reason_text))),
                        ),
                        ("missing", _missing_markup(row.missing)),
                        (
                            "intervals",
                            _text(
                                f"{row.intervals_available} of {row.intervals_expected} available"
                            ),
                        ),
                        (
                            "final",
                            _text(
                                f"{'final' if row.final else 'open, may still change'} "
                                f"({row.finality})"
                            ),
                        ),
                    )
                ),
                bars,
                _join(_event_markup(event) for event in row.events),
                _provenance_markup(row.provenance),
            )
        )
    return _el(
        "section",
        _el("h2", _text("Stage 6: the 30-minute reclaim")),
        _pairs(
            (
                ("stage-6 cutoff", _code(section.as_of)),
                ("session", _optional(section.session_date)),
                (
                    "feed, basis, timeframe",
                    _text(f"{section.feed}, {section.price_basis}, {section.timeframe}"),
                ),
            )
        ),
        _join(rows),
    )


def _beyond_markup(rows: Iterable[BeyondLimitRow]) -> Markup:
    return _el(
        "section",
        _el("h2", _text("Beyond the row limit")),
        _table(
            ("instrument", "reason"),
            (
                (
                    _text(row.instrument_id),
                    _join((_code(row.reason_code), _text(" "), _text(row.reason_text))),
                )
                for row in rows
            ),
        ),
    )


def _instruments_markup(rows: Iterable[InstrumentRow]) -> Markup:
    return _el(
        "section",
        _el("h2", _text("Every instrument")),
        _join(
            _el(
                "article",
                _el("h3", _text(row.instrument_id)),
                _stages_table(row.stages),
                _provenance_markup(row.provenance),
            )
            for row in rows
        ),
    )


def _sectors_markup(rows: Iterable[SectorRow]) -> Markup:
    return _el(
        "section",
        _el("h2", _text("Sectors")),
        _join(
            _el(
                "article",
                _el("h3", _text(f"{row.sector} (proxy {row.proxy_instrument_id or 'none'})")),
                *(() if row.context is None else (_el("p", _text(row.context)),)),
                _pairs(
                    (
                        ("status", _text(row.status)),
                        (
                            "reason",
                            _join((_code(row.reason_code), _text(" "), _optional(row.reason_text))),
                        ),
                        ("selected", _optional(row.selected)),
                        ("selection rank", _optional(row.selection_rank)),
                        ("relative strength", _optional(row.relative_strength)),
                        ("breadth", _optional(row.breadth)),
                        ("members", _optional(row.member_count)),
                        ("members above", _optional(row.above_count)),
                        ("thresholds", _cells_markup(row.thresholds)),
                    )
                ),
                _provenance_markup(row.provenance),
            )
            for row in rows
        ),
    )


def _note_markup(note: SourceNoteSection) -> Markup:
    parts: list[Markup] = [
        _el("h2", _text("Source notes (untrusted text, zero weight, not a computed result)")),
        _el("p", _text(note.statement), css=None if note.shown else "withheld"),
    ]
    if note.source_id is not None:
        parts.append(
            _pairs(
                (
                    (
                        "source",
                        _text(f"{note.source_id} ({note.display_name or 'no display name'})"),
                    ),
                    ("content revision", _code(note.content_revision_id)),
                    ("published at", _code(note.published_at)),
                    ("ready at", _code(note.ready_at)),
                )
            )
        )
    if note.text is not None:
        parts.append(_el("pre", _text(note.text)))
    if note.claim is not None:
        claim = note.claim
        parts.append(_el("h3", _text("Prepared claim")))
        parts.append(_el("p", _text(claim.statement), css=None if claim.shown else "withheld"))
        if claim.shown:
            parts.append(
                _pairs(
                    (
                        ("raw value text", _text(claim.raw_value_text or "")),
                        ("evidence", _text(f"[{claim.evidence_start}, {claim.evidence_end})")),
                        ("evidence text", _text(claim.evidence_text or "")),
                        ("extraction run", _code(claim.extraction_run_id)),
                    )
                )
            )
    return _el("section", *parts)


def _run_markup(run: RunSection) -> Markup:
    title = "Recorded run" if run.run_mode == 1 else "Run"
    return _el(
        "section",
        _el("h2", _text(title)),
        _pairs(
            (
                ("calculation run", _code(run.calculation_run_id)),
                ("run mode", _optional(run.run_mode)),
                ("run manifest hash", _code(run.run_manifest_hash)),
                ("daily cutoff (data)", _code(run.snapshot_as_of)),
                ("information cutoff (data)", _code(run.as_of)),
                ("started at (execution)", _code(run.started_at)),
                ("finished at (execution)", _code(run.finished_at)),
                (
                    "dataset",
                    _code(f"{run.dataset_id} {run.dataset_version} {run.dataset_manifest_hash}"),
                ),
                ("feed", _text(run.feed)),
                ("setup", _code(f"{run.setup_id} {run.setup_version} {run.setup_definition_hash}")),
                ("setup file is the recorded one", _optional(run.setup_matches_record)),
                (
                    "setup status",
                    _text(f"{run.setup_status}, approved_by {run.setup_approved_by or 'null'}")
                    if run.setup_matches_record
                    else _text("unknown: the setup file given is not the recorded one"),
                ),
                ("code revision", _code(run.code_revision)),
                ("working tree dirty", _optional(run.code_revision_dirty)),
                ("dependency lock", _code(run.dependency_lock_hash)),
                ("configuration", _code(run.configuration_hash)),
                ("policies", _text(f"{run.numeric_policy_version}, {run.time_policy_version}")),
                (
                    "calendar, tzdata",
                    _text(
                        f"{run.calendar_version or 'not recorded'}, "
                        f"{run.tzdata_version or 'not recorded'}"
                    ),
                ),
                ("output contract", _text(run.canonical_output_contract_version)),
                ("result hash", _code(run.result_hash)),
                ("calendar file", _code(run.calendar_hash)),
                ("corporate actions", _code(run.corporate_actions_hash)),
                ("benchmark", _text(run.benchmark_instrument_id)),
                ("sector proxies", _text(", ".join(f"{s}: {p}" for s, p in run.sector_proxies))),
            )
        ),
        _el(
            "details",
            _el("summary", _text(f"{len(run.dataset_inputs)} dataset inputs")),
            _join(
                _el("div", _code(f"{item.input_kind} {item.input_ref} {item.content_hash}"))
                for item in run.dataset_inputs
            ),
        ),
    )


def _market_markup(market: MarketSection) -> Markup:
    parts: list[Markup] = [_el("h2", _text("Market gate (stage 5, once per run)"))]
    if market.statement is not None:
        parts.append(_el("p", _text(market.statement)))
    rows = [
        (
            _text(name),
            _cell_markup(leg.value),
            _text(leg.edge),
            _cell_markup(leg.reference),
            _missing_markup(leg.missing),
            _text(leg.status),
        )
        for name, leg in (("index", market.index), ("volatility", market.volatility))
        if leg is not None
    ]
    if rows:
        parts.append(_table(("leg", "value", "edge", "reference", "missing", "status"), rows))
    if market.reason_code is not None:
        reason = _join((_code(market.reason_code), _text(" "), _optional(market.reason_text)))
        parts.append(_pairs((("reason of the market gate", reason),)))
    return _el("section", *parts)


def _funnel_markup(funnel: GateFunnel) -> Markup:
    parts: list[Markup] = [
        _el("h2", _text("Gate funnel")),
        _table(
            ("step", "reached", "pass", "fail", "unknown"),
            (
                (
                    _text(step.step.value),
                    _optional(step.reached),
                    _optional(step.passed),
                    _optional(step.failed),
                    _optional(step.unknown),
                )
                for step in funnel.steps
            ),
        ),
    ]
    if funnel.context:
        names = ", ".join(stage.value for stage in funnel.context)
        parts.append(_el("p", _text(f"Context stages, read by no step: {names}")))
    return _el("section", *parts)


def _gain_ranks_markup(windows: Iterable[GainRankWindow]) -> Markup:
    return _el(
        "section",
        _el("h2", _text("Gain ranks (recorded; they gate nothing)")),
        _join(
            _join(
                (
                    _el(
                        "p",
                        _text(
                            f"{window.window}-session total return: {window.ranked} ranked, "
                            f"{window.unknown} unknown"
                        ),
                    ),
                    _table(
                        ("instrument", "return", "rank"),
                        (
                            (_text(cell.instrument_id), _optional(cell.value), _optional(cell.rank))
                            for cell in window.ranks
                        ),
                    ),
                )
            )
            for window in windows
        ),
    )


def _replay_markup(replay: ReplaySection) -> Markup:
    execution = replay.execution
    return _el(
        "section",
        _el("h2", _text("Replay")),
        _pairs(
            (
                ("status", _text(replay.status)),
                (
                    "problems",
                    _join(_el("div", _text(p)) for p in replay.problems)
                    if replay.problems
                    else _text("none"),
                ),
                ("recorded result hash", _code(replay.recorded_result_hash)),
                ("replayed result hash", _code(replay.replayed_result_hash)),
                ("resolved inputs", _optional(replay.resolved_inputs)),
                ("code revision matches", _optional(replay.code_revision_matches)),
                ("dependency lock matches", _optional(replay.dependency_lock_matches)),
                ("replay run", _code(execution.calculation_run_id)),
                ("replay started at", _code(canonical_instant_text(execution.started_at))),
                ("replay finished at", _code(canonical_instant_text(execution.finished_at))),
                ("replay code revision", _code(execution.code_revision)),
                ("replay working tree dirty", _optional(execution.code_revision_dirty)),
            )
        ),
    )


def _page(report: Report) -> str:
    replay = report.kind is ReportKind.REPLAY
    title = f"Swing Trade {'replay ' if replay else ''}report — run {report.run.calculation_run_id}"
    counts = _table(
        ("stage", "pass", "fail", "unknown"),
        (
            (
                _labelled(count.stage, count.context),
                _optional(count.passed),
                _optional(count.failed),
                _optional(count.unknown),
            )
            for count in report.stage_counts
        ),
    )
    body: list[Markup] = [
        _el("h1", _text(title)),
        _join(_el("p", _text(line), css="banner") for line in report.banner),
    ]
    if report.market is not None:
        body.append(_market_markup(report.market))
    body.append(
        _el(
            "section",
            _el("h2", _text("Outcome")),
            _el("p", _text(report.outcome.headline)),
            _el("ul", *(_el("li", _text(notice)) for notice in report.outcome.notices)),
        )
    )
    if report.version == REPORT_V6_VERSION and report.funnel is not None:
        body.append(_funnel_markup(report.funnel))
    body.append(_run_markup(report.run))
    if report.replay is not None:
        body.append(_replay_markup(report.replay))
    body.append(
        _el(
            "section",
            _el("h2", _text("Candidates")),
            _join(_candidate_markup(row) for row in report.candidates)
            if report.candidates
            else _el("p", _text("No candidate: see the outcome above.")),
        )
    )
    if report.beyond_limit:
        body.append(_beyond_markup(report.beyond_limit))
    if report.stage_6 is not None:
        body.append(_reclaim_markup(report.stage_6))
    if report.gain_ranks is not None:
        body.append(_gain_ranks_markup(report.gain_ranks))
    body.append(_el("section", _el("h2", _text("Stage counts")), counts))
    body.append(_sectors_markup(report.sectors))
    body.append(_instruments_markup(report.instruments))
    body.append(_note_markup(report.source_note))
    head = (
        '<meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width, initial-scale=1">'
        f"<title>{_text(title)}</title><style>{_STYLE}</style>"
    )
    return (
        f'<!doctype html>\n<html lang="en"><head>{head}</head><body>{"".join(body)}</body></html>\n'
    )
