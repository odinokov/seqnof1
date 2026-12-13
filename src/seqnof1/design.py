"""Fixed, prespecified monitoring protocols and decision functions."""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import StrEnum
from itertools import pairwise

import numpy as np
from numpy.typing import NDArray
from scipy.special import ndtr

from ._numerics import Vector, boundaries, integer, interval_mass, real


class Decision(StrEnum):
    """Positive differences favor B. The three scientific conclusions are distinct."""

    CONTINUE = "continue"
    A = "A"
    EQUIVALENT = "equivalent"
    B = "B"
    FUTILITY = "futility"
    INCONCLUSIVE = "inconclusive"


OUTCOMES = (Decision.A, Decision.EQUIVALENT, Decision.B, Decision.FUTILITY, Decision.INCONCLUSIVE)


@dataclass(frozen=True, slots=True, kw_only=True)
class TrialDesign:
    """Prespecified Gaussian two-treatment crossover design.

    sigma is the known SD per occasion. The paired SD is sqrt(2) * sigma.
    superiority and equivalence are positive margins in original outcome units.
    None uses equal margins, as in the paper's examples. By default the first
    look is at cycle 2 (cycle 1 for a one-cycle study). An explicit schedule
    must end at max_cycles. alpha is directional unless two_sided=True, which
    divides the budget between the two repeated bounds. gamma=0 disables
    futility. future_effect is the assumed B-A mean in each unobserved cycle
    for the final-look conditional probabilities only.
    """

    sigma: float
    superiority: float
    max_cycles: int
    equivalence: float | None = None
    looks: tuple[int, ...] | None = None
    alpha: float = 0.05
    two_sided: bool = False
    gamma: float = 0.0
    future_effect: float = 0.0

    def __post_init__(self) -> None:
        n = integer(self.max_cycles, "max_cycles")
        if n > 512:
            raise ValueError("max_cycles exceeds the supported range of 1..512")
        object.__setattr__(self, "max_cycles", n)
        for key in ("sigma", "superiority", "alpha", "gamma", "future_effect"):
            object.__setattr__(self, key, real(getattr(self, key), key))
        if self.equivalence is not None:
            object.__setattr__(self, "equivalence", real(self.equivalence, "equivalence"))
        if self.sigma <= 0 or not 0 < self.margin <= self.superiority:
            raise ValueError("require sigma > 0 and 0 < equivalence <= superiority")
        if not (1e-8 <= self.alpha < 0.5 and 0 <= self.gamma < 1):
            raise ValueError("require 1e-8 <= alpha < 0.5 and 0 <= gamma < 1")
        if type(self.two_sided) is not bool:
            raise ValueError("two_sided must be a bool")
        if self.looks is not None:
            try:
                raw_looks = tuple(self.looks)
            except TypeError:
                raise ValueError("looks must be a sequence of cycle counts") from None
            schedule = tuple(integer(k, "look") for k in raw_looks)
            if not schedule or schedule[-1] != n or any(a >= b for a, b in pairwise(schedule)):
                raise ValueError("looks must increase strictly and end at max_cycles")
            object.__setattr__(self, "looks", schedule)
        values = (self.sigma, self.margin, self.superiority, abs(self.future_effect))
        if max(values) > 1e140 or min(values[:3]) < 1e-140:
            raise ValueError("rescale extreme outcome units before analysis")
        if math.ulp(self.superiority) > self.paired_sd / math.sqrt(n) * 1e-7:
            raise ValueError("sigma is too small relative to the margin for stable intervals")

    @property
    def margin(self) -> float:
        """Resolved equivalence margin."""
        return self.superiority if self.equivalence is None else self.equivalence

    @property
    def paired_sd(self) -> float:
        """Known within-person SD of a single paired difference."""
        return math.sqrt(2) * self.sigma

    @property
    def schedule(self) -> tuple[int, ...]:
        """Cycle counts at which decisions are permitted."""
        if self.looks is not None:
            return self.looks
        return tuple(range(min(2, self.max_cycles), self.max_cycles + 1))

    @property
    def critical_values(self) -> tuple[float, ...]:
        """Standard normal critical values, aligned with schedule."""
        return boundaries(self.schedule, self.alpha / (2 if self.two_sided else 1))

    @property
    def equivalence_looks(self) -> tuple[int, ...]:
        """Looks where a zero-centered interval would fit strictly inside the margin."""
        return tuple(k for k in self.schedule if self.half_width(k) < self.margin)

    def half_width(self, k: int) -> float:
        """Repeated interval half-width at a scheduled look."""
        k = integer(k, "k")
        if k not in self.schedule:
            raise ValueError(f"k must be a scheduled look: {self.schedule}")
        i = self.schedule.index(k)
        return self.critical_values[i] * self.paired_sd / math.sqrt(k)


def conditional(design: TrialDesign, k: int, means: Vector) -> tuple[Vector, Vector, Vector]:
    """Final-look probabilities for A, equivalence and B, ignoring later interim stops."""
    n = design.max_cycles
    remaining = n - k
    center = means * (k / n) + design.future_effect * (remaining / n)
    sd = design.paired_sd * math.sqrt(remaining) / n
    width = design.half_width(n)
    h, e = design.superiority + width, design.margin - width
    eq = interval_mass((-e - center) / sd, (e - center) / sd) if e > 0 else np.zeros_like(means)
    return ndtr((-h - center) / sd), eq, ndtr((center - h) / sd)


def classify(
    design: TrialDesign, k: int, means: Vector
) -> tuple[NDArray[np.int8], tuple[Vector, Vector, Vector] | None]:
    """Decision indices into OUTCOMES. -1 indicates continuation."""
    width = design.half_width(k)
    lower, upper = means - width, means + width
    codes = np.full(means.shape, -1, dtype=np.int8)
    codes[(lower > -design.margin) & (upper < design.margin)] = 1
    codes[lower >= design.superiority] = 2
    codes[upper <= -design.superiority] = 0
    probs = None
    if k == design.max_cycles:
        codes[codes == -1] = 4
    elif design.gamma > 0:
        probs = conditional(design, k, means)
        codes[(codes == -1) & (np.maximum.reduce(probs) < design.gamma)] = 3
    return codes, probs
