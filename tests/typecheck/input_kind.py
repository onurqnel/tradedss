"""Static case: a `match` over `InputKind` must handle every kind (issue #14).

A kind added to the enum without a parser in the replay resolver or a loader in the
ingestion dispatch reaches their `assert_never` and fails `make check`. This case keeps that
report honest: it omits one kind under a `type: ignore`, which `warn_unused_ignores` reports
the moment mypy stops reporting the gap.
"""

from typing import TYPE_CHECKING, assert_never

from swing.calculation.types import InputKind

if TYPE_CHECKING:

    def _check_a_missing_kind_is_reported(kind: InputKind) -> str:
        match kind:
            case InputKind.INSTRUMENT_FILE:
                return "instruments"
            case InputKind.SECTOR_MEMBERSHIP_FILE | InputKind.INDEX_MEMBERSHIP_FILE:
                return "memberships"
            case InputKind.BAR_FILE:
                return "bars"
            case InputKind.IDENTIFIER_HISTORY_FILE | InputKind.NOTE:
                return "retained"
            case _:
                # `Literal[InputKind.CLAIM]` is not `Never`: the unhandled kind is the report.
                assert_never(kind)  # type: ignore[arg-type]
