"""Canonical result comparison for `swing verify` (issue #4): every difference by path.

Two canonical documents are semantically equal exactly when their canonical bytes, and hence
their sha256 hashes, are equal; this module lists where they differ so a mismatch is useful.
A key or index present on one side only is reported against `MISSING`, which is distinct
from a JSON null; a boolean never equals a number.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Final, final

from swing.calculation.contracts import CanonicalValue


@final
class _Missing:
    """Marks a key or index absent on one side."""

    __slots__ = ()

    def __repr__(self) -> str:
        return "MISSING"


MISSING: Final = _Missing()

type ComparedValue = CanonicalValue | _Missing


@final
@dataclass(frozen=True, slots=True)
class Difference:
    """One place where two documents differ; `path` uses dotted keys and `[index]` lists."""

    path: str
    left: ComparedValue
    right: ComparedValue


def compare_documents(
    left: Mapping[str, CanonicalValue], right: Mapping[str, CanonicalValue]
) -> tuple[Difference, ...]:
    """Every difference between two canonical documents, in path order; empty means equal."""
    differences: list[Difference] = []
    _compare(dict(left), dict(right), "", differences)
    return tuple(differences)


def _compare(left: CanonicalValue, right: CanonicalValue, path: str, out: list[Difference]) -> None:
    if isinstance(left, dict) and isinstance(right, dict):
        for key in sorted(set(left) | set(right)):
            child = key if path == "" else f"{path}.{key}"
            if key not in left:
                out.append(Difference(path=child, left=MISSING, right=right[key]))
            elif key not in right:
                out.append(Difference(path=child, left=left[key], right=MISSING))
            else:
                _compare(left[key], right[key], child, out)
        return
    if isinstance(left, list) and isinstance(right, list):
        for index in range(max(len(left), len(right))):
            child = f"{path}[{index}]"
            if index >= len(left):
                out.append(Difference(path=child, left=MISSING, right=right[index]))
            elif index >= len(right):
                out.append(Difference(path=child, left=left[index], right=MISSING))
            else:
                _compare(left[index], right[index], child, out)
        return
    if type(left) is not type(right) or left != right:
        out.append(Difference(path=path, left=left, right=right))
