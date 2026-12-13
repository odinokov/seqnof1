"""Sequential monitoring of one chronological stream of paired differences."""

from __future__ import annotations

import hashlib
import math
import struct
from dataclasses import asdict, dataclass

import numpy as np
import scipy
from numpy.typing import ArrayLike

from ._numerics import Vector, integer
from .design import OUTCOMES, Decision, TrialDesign, classify


def randomize_cycles(n: int, *, seed: int) -> tuple[str, ...]:
    """Draw AB/BA independently with probability 1/2, using a local PCG64 generator."""
    rng = np.random.Generator(np.random.PCG64(integer(seed, "seed", 0)))
    return tuple(("AB", "BA")[i] for i in rng.integers(2, size=integer(n, "n")))


def _reject_masked(value: ArrayLike) -> None:
    if isinstance(value, np.ma.MaskedArray) and np.any(value.mask):
        raise ValueError("masked observations are not supported")


def paired_differences(outcomes: ArrayLike, order: ArrayLike) -> Vector:
    """Return the B-minus-A vector, one entry per cycle, from two chronological occasions per row.

    order contains exactly one 'AB' or 'BA' per row. Missing or incomplete
    pairs are errors. For endpoints where lower is better negate the result.
    """
    _reject_masked(outcomes)
    _reject_masked(order)
    raw = np.asarray(outcomes)
    if raw.ndim != 2 or raw.shape[1] != 2 or len(raw) == 0 or raw.dtype.kind not in "iuf":
        raise ValueError("outcomes must contain two real numeric occasions per cycle")
    labels = np.asarray(order)
    if labels.shape != (len(raw),) or not np.isin(labels, ["AB", "BA"]).all():
        raise ValueError("order must have one AB or BA label per cycle")
    rows = raw.astype(np.float64)
    if not np.isfinite(rows).all() or np.max(np.abs(rows)) > 1e140:
        raise ValueError("outcomes must be finite and suitably scaled")
    diff = (rows[:, 1] - rows[:, 0]) * np.where(labels == "AB", 1.0, -1.0)
    return np.asarray(diff + 0.0, dtype=np.float64)  # + 0.0 turns -0.0 into 0.0


@dataclass(frozen=True, slots=True)
class Look:
    """One scheduled analysis. Conditional probabilities are in A, equivalence, B order."""

    cycle: int
    estimate: float
    standard_error: float
    critical_value: float
    lower: float
    upper: float
    decision: Decision
    conditional_probabilities: tuple[float, float, float] | None


@dataclass(frozen=True, slots=True)
class TrialResult:
    """State of one ordered trial. estimate uses only observations through stopping."""

    cycles: int
    estimate: float
    decision: Decision
    history: tuple[Look, ...]
    ignored: int
    next_look: int | None
    digest: str


@dataclass(frozen=True, slots=True)
class _Accumulator:
    total: float = 0.0
    correction: float = 0.0
    cycles: int = 0
    history: tuple[Look, ...] = ()
    digest: bytes = bytes(32)


def _advance(
    design: TrialDesign, state: _Accumulator, values: Vector, seen: int
) -> tuple[_Accumulator, TrialResult]:
    # Neumaier accumulation is performed in cycle order even in batch mode.
    total, correction, k = state.total, state.correction, state.cycles
    history, digest = list(state.history), state.digest
    decision = history[-1].decision if history else Decision.CONTINUE
    schedule = design.schedule
    for x in values:
        if decision != Decision.CONTINUE:
            break
        value = float(x)
        s = total + value
        correction += (total - s) + value if abs(total) >= abs(value) else (value - s) + total
        total = s
        k += 1
        digest = hashlib.sha256(digest + struct.pack(">d", value)).digest()
        if k != schedule[len(history)]:
            continue
        estimate = (total + correction) / k
        codes, probs = classify(design, k, np.array([estimate]))
        decision = OUTCOMES[codes[0]] if codes[0] >= 0 else Decision.CONTINUE
        half = design.half_width(k)
        history.append(
            Look(
                k,
                estimate,
                design.paired_sd / math.sqrt(k),
                design.critical_values[len(history)],
                estimate - half,
                estimate + half,
                decision,
                None
                if probs is None
                else (float(probs[0][0]), float(probs[1][0]), float(probs[2][0])),
            )
        )
    result = TrialResult(
        k,
        (total + correction) / k if k else 0.0,
        decision,
        tuple(history),
        seen - k,
        schedule[len(history)] if decision == Decision.CONTINUE else None,
        digest.hex(),
    )
    return _Accumulator(total, correction, k, result.history, digest), result


def _stream(values: ArrayLike) -> Vector:
    """Validate a scalar or 1-D chunk of paired differences and return it as float64."""
    _reject_masked(values)
    try:
        raw = np.asarray(values)
        # Only an object ndarray or object Series is converted. Lists of Decimal,
        # Fraction or huge ints and pandas string dtypes stay rejected.
        own = getattr(values, "dtype", None)
        if raw.dtype.kind == "O" and isinstance(own, np.dtype) and own.kind == "O":
            raw = raw.astype(np.float64)
    except (TypeError, ValueError, OverflowError) as exc:
        raise ValueError("paired differences must be real numeric observations") from exc
    if raw.dtype.kind not in "iuf":
        raise ValueError("paired differences must be real numeric observations")
    if raw.ndim == 0:
        raw = raw.reshape(1)
    if raw.ndim != 1 or len(raw) == 0:
        raise ValueError("expected a non-empty 1-D sequence of paired differences")
    x = raw.astype(np.float64)
    if not np.isfinite(x).all():
        raise ValueError("paired differences must be finite")
    if np.max(np.abs(x)) > 1e140:
        raise ValueError("rescale extreme paired differences")
    return x


def _require_design(design: TrialDesign) -> None:
    if not isinstance(design, TrialDesign):
        raise TypeError("design must be a TrialDesign")


def monitor(design: TrialDesign, differences: ArrayLike) -> TrialResult:
    """Replay one chronological stream of paired differences under a fixed design."""
    m = Monitor(design)
    m.add(differences)
    return m.result


class Monitor:
    """Append-only monitor of one trial. Provide the design before seeing outcomes.

    ``add`` takes the next differences in order and never re-reads a prefix. A stop is
    absorbing: later values are counted in ``seen`` but not used. One writer per monitor.
    """

    def __init__(self, design: TrialDesign) -> None:
        _require_design(design)
        self._design = design
        self._state, self._result = _advance(design, _Accumulator(), np.empty(0), 0)
        self._seen = 0

    @property
    def design(self) -> TrialDesign:
        return self._design

    @property
    def result(self) -> TrialResult:
        """Current state. Before any data: zero cycles, estimate 0.0, decision continue."""
        return self._result

    @property
    def seen(self) -> int:
        """Values received, including those ignored after a stop."""
        return self._seen

    def add(self, values: ArrayLike) -> None:
        """Append a scalar or 1-D chunk. A failed call leaves the monitor unchanged."""
        x = _stream(values)
        seen = self._seen + len(x)
        self._state, self._result = _advance(self._design, self._state, x, seen)
        self._seen = seen

    def record(self) -> dict[str, object]:
        """Return a JSON-ready analysis snapshot. Treat it as sensitive trial data."""
        from . import __version__

        return {
            "schema": "seqnof1/1",
            "versions": {
                "seqnof1": __version__,
                "numpy": np.__version__,
                "scipy": scipy.__version__,
            },
            "design": asdict(self._design),
            "schedule": self._design.schedule,
            "critical_values": self._design.critical_values,
            "seen": self._seen,
            "result": asdict(self._result),
        }
