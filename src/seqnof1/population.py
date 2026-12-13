"""Selection, declaration error and exact curtailed binomial monitoring."""

from __future__ import annotations

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from enum import StrEnum

import numpy as np
from scipy.stats import binom

from ._numerics import integer, probability
from .design import OUTCOMES, Decision
from .performance import Performance

Triple = tuple[float, float, float]


class Target(StrEnum):
    """One prespecified population event, conditional on a definitive declaration."""

    A = "A"
    EQUIVALENT = "equivalent"
    B = "B"
    DIFFERENT = "different"


def _event(rates: Triple, target: Target | str) -> float:
    t = Target(target)
    if t == Target.DIFFERENT:
        return rates[0] + rates[2]
    return rates[(Target.A, Target.EQUIVALENT, Target.B).index(t)]


def _prevalence(p: Sequence[float]) -> Triple:
    if len(p) != 3:
        raise ValueError("supply three class probabilities in A, equivalent, B order")
    a, e, b = (probability(x, "prevalence", closed=True) for x in p)
    if abs(math.fsum((a, e, b)) - 1) > 1e-12:
        raise ValueError("class probabilities must sum to one")
    return a, e, b


def _normalize(p: Triple) -> Triple:
    total = math.fsum(p)
    if total <= 0:
        raise ValueError("mixture has zero probability of a conclusive finding")
    return p[0] / total, p[1] / total, p[2] / total


def conditional_proportions(
    prevalence: Sequence[float], conclusive_by_class: Sequence[float]
) -> Triple:
    """Apply equations 6-8 to latent classes. Order is A, equivalence, B.

    These are proportions of *true* classes after selection. Use population_rates
    to account for wrong declarations in a test on observed decisions.
    """
    p = _prevalence(prevalence)
    if len(conclusive_by_class) != 3:
        raise ValueError("supply three conclusive probabilities")
    a, e, b = (probability(c, "conclusive rate", closed=True) for c in conclusive_by_class)
    return _normalize((a * p[0], e * p[1], b * p[2]))


@dataclass(frozen=True, slots=True)
class PopulationRates:
    """Class probabilities among conclusive participants and overall selection rate."""

    conclusive: float
    latent: Triple
    declared: Triple

    def rate(self, target: Target | str) -> float:
        """Conditional probability of the recorded event, including misclassification."""
        return min(1.0, _event(self.declared, target))


def population_rates(
    prevalence: Sequence[float], by_class: Sequence[Performance]
) -> PopulationRates:
    """Map a latent mixture to declarations using an entire confusion matrix.

    Pass conditional operating characteristics for true classes A, equivalence,
    B in that order. These can come from integration or separate simulations.
    """
    p = _prevalence(prevalence)
    if len(by_class) != 3:
        raise ValueError("supply performance for A, equivalence and B")
    rows = []
    for perf in by_class:
        row = tuple(
            probability(perf.probability(key), "decision rate", closed=True) for key in OUTCOMES
        )
        if abs(math.fsum(row) - 1) > 1e-10:
            raise ValueError("each conditional decision law must sum to one")
        rows.append(row[:3])
    c = [min(1.0, math.fsum(row)) for row in rows]
    raw = np.asarray(p) @ np.asarray(rows)
    declared = _normalize((float(raw[0]), float(raw[1]), float(raw[2])))
    return PopulationRates(min(1.0, math.fsum(raw)), conditional_proportions(p, c), declared)


@dataclass(frozen=True, slots=True)
class NullBound:
    """Largest conditional declaration probability and one attaining mixture."""

    rate: float
    prevalence: Triple
    conclusive: float


def worst_case_null(
    max_prevalence: float, by_class: Sequence[Performance], *, target: Target | str = Target.B
) -> NullBound:
    """Bound a composite latent null for a fixed three-class decision law.

    Maximize P(target declared | conclusive) over all mixtures where the
    corresponding true class or class union has mass at most max_prevalence.
    This does not cover uncertainty in the supplied class-conditional laws.
    """
    cap = probability(max_prevalence, "max_prevalence", closed=True)
    event = Target(target)
    basis: tuple[Triple, ...] = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    inside = [v for v in basis if _event(v, event)]
    outside = [v for v in basis if not _event(v, event)]
    # A ratio of two linear forms at any interior point is a weighted mean
    # of the vertex ratios, with weights proportional to their denominators.
    vertices = list(outside)
    for left in outside:
        for right in inside:
            a, e, b = ((1 - cap) * x + cap * y for x, y in zip(left, right, strict=True))
            vertices.append((a, e, b))
    if len(by_class) != 3:
        raise ValueError("supply performance for A, equivalence and B")
    candidates = []
    for p in vertices:
        if any(x > 0 and law.conclusive > 0 for x, law in zip(p, by_class, strict=True)):
            rates = population_rates(p, by_class)
            candidates.append(NullBound(rates.rate(event), p, rates.conclusive))
    if not candidates:
        raise ValueError("no admissible null mixture has conclusive findings")
    return max(candidates, key=lambda candidate: candidate.rate)


def _size(
    null: float, alternative: float, alpha: float, power: float, limit: int
) -> tuple[int, int]:
    # Binomial power is not monotone in the number of trials. Search every m.
    # Find W by integer bisection on SF, avoiding cancellation from 1-CDF.
    start, chunk = 1, 64
    while start <= limit:
        m = np.arange(start, min(limit + 1, start + chunk), dtype=np.int64)
        lo, hi = np.full_like(m, -1), m.copy()
        while (hi - lo > 1).any():
            mid = (lo + hi) // 2
            ok = binom.sf(mid, m, null) <= alpha
            lo, hi = np.where(ok, lo, mid), np.where(ok, mid, hi)
        candidates = np.flatnonzero(binom.sf(hi, m, alternative) >= power)
        if candidates.size:
            i = candidates[0]
            return int(m[i]), int(hi[i])
        start += chunk
        chunk = min(chunk * 2, 8192)
    raise ValueError(f"population power unattained through {limit} conclusive participants")


class PopulationDecision(StrEnum):
    CONTINUE = "continue"
    REJECT = "reject"
    NO_REJECTION = "no_rejection"


@dataclass(frozen=True, slots=True)
class PopulationResult:
    """Status at the last consumed participant, including excluded trials."""

    decision: PopulationDecision
    participants: int
    conclusive: int
    successes: int

    @property
    def excluded(self) -> int:
        return self.participants - self.conclusive


@dataclass(frozen=True, slots=True, kw_only=True)
class PopulationDesign:
    """Size a one-sided binomial test for one recorded event among conclusive trials.

    null and alternative are probabilities of the declared event conditional
    on conclusiveness. Set conclusive_rate to the overall alternative selection
    probability to plan total enrollment. m_star and w implement equation 9.

    Construction searches synchronously, in chunks, through every conclusive count up
    to limit. An unattainable power examines all of them before raising ValueError:
    on a developer machine that took about a second at limit 100_000 and roughly ten
    seconds at 1_000_000 (machine-dependent). Keep limit near the plausible size.
    """

    null: float
    alternative: float
    target: Target | str = Target.B
    alpha: float = 0.05
    power: float = 0.8
    conclusive_rate: float | None = None
    limit: int = 100_000
    m_star: int = field(init=False)
    w: int = field(init=False)

    def __post_init__(self) -> None:
        for key in ("null", "alternative", "alpha", "power"):
            value = probability(getattr(self, key), key, closed=key in ("null", "alternative"))
            object.__setattr__(self, key, value)
        if self.null >= self.alternative or self.power <= self.alpha:
            raise ValueError("require null < alternative and alpha < power")
        object.__setattr__(self, "target", Target(self.target))
        limit = integer(self.limit, "limit")
        if limit > 10_000_000:
            raise ValueError("limit exceeds the supported range")
        object.__setattr__(self, "limit", limit)
        if self.conclusive_rate is not None:
            c = probability(self.conclusive_rate, "conclusive_rate", closed=True)
            if c == 0:
                raise ValueError("conclusive_rate must be positive")
            object.__setattr__(self, "conclusive_rate", c)
        m, w = _size(self.null, self.alternative, self.alpha, self.power, limit)
        object.__setattr__(self, "m_star", m)
        object.__setattr__(self, "w", w)

    @property
    def critical_successes(self) -> int:
        """Smallest rejecting count. W itself does not reject."""
        return self.w + 1

    @property
    def size(self) -> float:
        """Actual null rejection probability under the assumed binomial law."""
        return float(binom.sf(self.w, self.m_star, self.null))

    @property
    def achieved_power(self) -> float:
        """Power if accrual can continue to the planned conclusive count."""
        return float(binom.sf(self.w, self.m_star, self.alternative))

    def _selection(self) -> float:
        if self.conclusive_rate is None:
            raise ValueError("provide conclusive_rate to plan enrollment")
        return self.conclusive_rate

    @property
    def mean_accrual_ceiling(self) -> int:
        """Ceiling of M*/P(conclusive) before curtailment. No assurance guarantee."""
        return math.ceil(self.m_star / self._selection())

    def enrollment_for(self, assurance: float) -> int:
        """Minimum total budget giving the requested chance of at least M* conclusive trials."""
        a = probability(assurance, "assurance")
        c = self._selection()
        if c == 1:
            return self.m_star
        # Safeguarded integer inversion avoids nontermination of some
        # negative-binomial quantile implementations for very small c.
        lo, hi = self.m_star - 1, self.m_star
        while binom.sf(self.m_star - 1, hi, c) < a:
            if hi >= 2**52:
                raise ArithmeticError("enrollment quantile is outside numerical range")
            lo, hi = hi, min(hi * 2, 2**52)
        while hi - lo > 1:
            mid = (hi + lo) // 2
            if binom.sf(self.m_star - 1, mid, c) >= a:
                hi = mid
            else:
                lo = mid
        return hi

    def power_at_cap(self, participants: int) -> float:
        """Unconditional alternative rejection probability at a hard enrollment cap.

        Rejection is possible on an early success even with fewer than M*
        conclusive participants. All other incomplete paths count as non-rejections.
        """
        cap = integer(participants, "participants")
        c = self._selection()
        k = np.arange(self.critical_successes, min(cap + 1, self.m_star))
        early = np.dot(binom.pmf(k, cap, c), binom.sf(self.w, k, self.alternative))
        return float(early + binom.sf(self.m_star - 1, cap, c) * self.achieved_power)

    def monitor(self, records: Iterable[tuple[str, Decision | str]]) -> PopulationResult:
        """Replay terminal trials in prespecified order, consuming only through first stop.

        Supply unique participant IDs and terminal decisions. Returns no_rejection
        as soon as success is mathematically impossible. Pending trials must
        never be skipped in favor of faster, informative completions.
        """
        seen: set[str] = set()
        conclusive = successes = 0
        status = PopulationDecision.CONTINUE
        for participant, value in records:
            if not isinstance(participant, str) or not participant.strip() or participant in seen:
                raise ValueError("each participant must have a unique nonempty string ID")
            seen.add(participant)
            decision = Decision(value)
            if decision == Decision.CONTINUE:
                raise ValueError("a pending trial is not a terminal result")
            if decision in (Decision.INCONCLUSIVE, Decision.FUTILITY):
                continue
            conclusive += 1
            hit = (
                decision in (Decision.A, Decision.B)
                if self.target == Target.DIFFERENT
                else decision.value == self.target
            )
            successes += int(hit)
            if successes > self.w:
                status = PopulationDecision.REJECT
                break
            if successes + self.m_star - conclusive <= self.w:
                status = PopulationDecision.NO_REJECTION
                break
        return PopulationResult(status, len(seen), conclusive, successes)
