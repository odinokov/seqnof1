"""Operating characteristics by Gaussian integration, simulation and cycle planning."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from scipy.optimize import brentq
from scipy.special import ndtr, ndtri

from ._numerics import (
    RADIUS,
    Vector,
    grid,
    integer,
    interval_mass,
    origin,
    probability,
    propagate,
    real,
)
from .design import OUTCOMES, Decision, TrialDesign, classify


@dataclass(frozen=True, slots=True)
class Performance:
    """Probabilities are unconditional, including trials with no definitive finding."""

    a: float
    equivalent: float
    b: float
    futility: float
    inconclusive: float
    expected_cycles: float
    stop_probabilities: tuple[float, ...]
    repetitions: int | None = None

    @property
    def conclusive(self) -> float:
        """Chance of any definitive conclusion."""
        return math.fsum((self.a, self.equivalent, self.b))

    def probability(self, decision: Decision) -> float:
        """Probability of a specified terminal decision."""
        if decision not in OUTCOMES:
            raise ValueError("decision must be a terminal outcome, not CONTINUE")
        return (self.a, self.equivalent, self.b, self.futility, self.inconclusive)[
            OUTCOMES.index(decision)
        ]

    def mcse(self, decision: Decision) -> float:
        """Plug-in Monte Carlo standard error for a single decision probability."""
        if self.repetitions is None:
            raise ValueError("MCSE is only defined for simulation results")
        p = self.probability(decision)
        return math.sqrt(p * (1 - p) / self.repetitions)


def _cuts(design: TrialDesign, k: int, tau: float) -> list[float]:
    """Partition the centered random walk where a decision can change."""
    sd = design.paired_sd
    width = design.half_width(k)
    h, e = design.superiority + width, max(0.0, design.margin - width)
    points = [(x - tau) * k / sd for x in (-h, h)]
    if e > 0:
        points.extend((x - tau) * k / sd for x in (-e, e))
    n = design.max_cycles
    if k < n and design.gamma > 0:
        # In units of the SD of the future sum, the equivalence probability
        # is symmetric about zero and decreasing for a positive center.
        remaining = n - k
        scale = math.sqrt(remaining)
        offset = (k * tau + remaining * design.future_effect) / sd
        final_width = design.half_width(n)
        edge = n * (design.superiority + final_width) / sd + scale * ndtri(design.gamma)
        points.extend([-edge - offset, edge - offset])
        r = n * (design.margin - final_width) / (sd * scale)

        def difference(x: float) -> float:
            return float(ndtr(r - x) - ndtr(-r - x) - design.gamma)

        if r > 0 and difference(0.0) > 0:
            extent = scale * brentq(difference, 0.0, r + 40.0)
            points.extend([-extent - offset, extent - offset])
    radius = RADIUS * math.sqrt(k)
    return [-radius, *sorted({p for p in points if -radius < p < radius}), radius]


def _performance(
    mass: Vector, stops: Vector, design: TrialDesign, repetitions: int | None = None
) -> Performance:
    if not np.isfinite(mass).all() or abs(float(mass.sum()) - 1) > 1e-8:
        raise ArithmeticError("probability mass was lost in integration. Check outcome scale")
    # Normalize only roundoff and the truncated Gaussian tails.
    mass = mass / mass.sum()
    stops = stops / stops.sum()
    return Performance(
        float(mass[0]),
        float(mass[1]),
        float(mass[2]),
        float(mass[3]),
        float(mass[4]),
        float(np.dot(design.schedule, stops)),
        tuple(map(float, stops)),
        repetitions,
    )


def operating_characteristics(design: TrialDesign, *, tau: float) -> Performance:
    """Integrate first-stopping probabilities for a fixed true B-minus-A mean.

    Uses independent Gaussian differences and the protocol's known variance.
    All scheduled interim decisions, including futility, are binding.
    """
    return _integrate(design, real(tau, "tau"), order=16)


def _integrate(design: TrialDesign, tau: float, order: int) -> Performance:
    if abs(tau) > 1e140:
        raise ValueError("rescale extreme tau")
    surviving = origin()
    last = 0
    mass = np.zeros(len(OUTCOMES))
    stops = np.zeros(len(design.schedule))
    for i, k in enumerate(design.schedule):
        nodes, weights = surviving
        cuts = _cuts(design, k, tau)
        midpoints = (np.array(cuts[1:]) + np.array(cuts[:-1])) * 0.5
        codes, _ = classify(design, k, tau + midpoints * (design.paired_sd / k))
        keep = []
        for lo, hi, code in zip(cuts[:-1], cuts[1:], codes, strict=True):
            if code < 0:
                keep.append(grid(lo, hi, order))
            else:
                scale = math.sqrt(k - last)
                increment = np.dot(
                    weights, interval_mass((lo - nodes) / scale, (hi - nodes) / scale)
                )
                mass[code] += increment
                stops[i] += increment
        if not keep:
            break
        next_nodes = np.concatenate([x for x, _ in keep])
        next_weights = np.concatenate([w for _, w in keep])
        surviving = propagate(surviving, k - last, next_nodes, next_weights)
        last = k
    return _performance(mass, stops, design)


def simulate(
    design: TrialDesign,
    *,
    tau: float,
    repetitions: int,
    seed: int,
    psi: float = 0.0,
    true_sigma: float | None = None,
) -> Performance:
    """Simulate independent trials using a local PCG64 random stream.

    One person-specific effect is drawn from N(tau, psi**2) per replicate.
    true_sigma can differ from design.sigma in variance sensitivity analyses.
    Repeated analyses use the same design regardless of the generating model.
    """
    mu, spread = real(tau, "tau"), real(psi, "psi")
    sigma = design.sigma if true_sigma is None else real(true_sigma, "true_sigma")
    if spread < 0 or sigma <= 0 or max(abs(mu), spread, sigma) > 1e140:
        raise ValueError("require psi >= 0, true_sigma > 0 and suitably scaled effects")
    reps = integer(repetitions, "repetitions")
    rng = np.random.Generator(np.random.PCG64(integer(seed, "seed", 0)))
    schedule = design.schedule
    totals = np.zeros(len(OUTCOMES))
    stops = np.zeros(len(schedule))
    gaps = np.diff((0, *schedule))
    batch = min(32768, 1_000_000 // (len(schedule) + 1))
    for start in range(0, reps, batch):
        size = min(batch, reps - start)
        draws = rng.standard_normal((size, len(schedule) + 1))
        effects = mu + spread * draws[:, 0]
        noise = draws[:, 1:] * (sigma * np.sqrt(2 * gaps))
        np.cumsum(noise, axis=1, out=noise)
        active = np.arange(size)
        for j, k in enumerate(schedule):
            codes, _ = classify(design, k, effects[active] + noise[active, j] / k)
            done = codes >= 0
            totals += np.bincount(codes[done], minlength=len(OUTCOMES))
            stops[j] += done.sum()
            active = active[~done]
            if not active.size:
                break
    return _performance(totals / reps, stops / reps, design, reps)


@dataclass(frozen=True, slots=True)
class CycleCounts:
    """Approximate separate sample sizes from the authors' R sizing algorithm."""

    superiority: int
    equivalence: int

    @property
    def joint(self) -> int:
        """Larger of the two approximate sample sizes."""
        return max(self.superiority, self.equivalence)


def _targets(
    tau: float, superiority: float, power: float, equivalence_power: float | None
) -> tuple[float, float, float | None]:
    effect = abs(real(tau, "tau"))
    if not superiority < effect <= 1e140:
        raise ValueError("require superiority < abs(tau) <= 1e140")
    p = probability(power, "power")
    q = None if equivalence_power is None else probability(equivalence_power, "equivalence_power")
    if p < 0.5 or (q is not None and q < 0.5):
        raise ValueError("each requested power must be at least 0.5")
    return effect, p, q


def paper_cycles(
    *,
    sigma: float,
    superiority: float,
    tau: float,
    equivalence: float | None = None,
    alpha: float = 0.05,
    power: float = 0.8,
    equivalence_power: float = 0.8,
) -> CycleCounts:
    """Reproduce the paper's approximate sizing. Does not guarantee achieved power.

    Uses the floor and square-root inflation in jj113/nof1, est_fun.R,
    with one-sided Lan-DeMets bounds and distinct margins if requested.
    For a pilot size below two cycles return two, the first scheduled look.
    """
    d = TrialDesign(
        sigma=sigma, superiority=superiority, equivalence=equivalence, alpha=alpha, max_cycles=2
    )
    effect, p, q = _targets(tau, d.superiority, power, equivalence_power)
    if q is None:
        raise ValueError("provide equivalence_power for paper_cycles")
    z = float(-ndtri(d.alpha))
    too_many = "approximation requires more than 512 cycles to calibrate"

    def count(gap: float, miss: float) -> int:
        root = d.paired_sd * (z - float(ndtri(miss))) / gap
        if root >= math.sqrt(512):
            raise ValueError(too_many)
        base = math.floor(root * root)
        if base < 2:
            return 2
        pilot = TrialDesign(
            sigma=d.sigma, superiority=d.superiority, max_cycles=base + 1, alpha=d.alpha
        )
        result = math.ceil(base * math.sqrt(pilot.critical_values[-1] / z))
        if result > 512:
            raise ValueError(too_many)
        return result

    return CycleCounts(count(effect - d.superiority, 1 - p), count(d.margin, (1 - q) / 2))


@dataclass(frozen=True, slots=True)
class CyclePlan:
    """First joint design meeting requested power under the assumed model."""

    design: TrialDesign
    superiority_power: float
    equivalence_power: float


def plan_cycles(
    *,
    sigma: float,
    superiority: float,
    tau: float,
    equivalence: float | None = None,
    alpha: float = 0.05,
    power: float = 0.8,
    equivalence_power: float | None = 0.8,
    two_sided: bool = False,
    gamma: float = 0.0,
    future_effect: float = 0.0,
    limit: int = 100,
) -> CyclePlan:
    """Search n=2..limit with looks 2..n, checking the full first-stopping law.

    Superiority is evaluated in the direction of tau. Equivalence is evaluated
    at zero. Set equivalence_power=None to constrain only superiority.
    """
    cap = integer(limit, "limit", 2)
    if cap > 512:
        raise ValueError("limit must be <= 512")
    _, p, q = _targets(tau, real(superiority, "superiority"), power, equivalence_power)
    for n in range(2, cap + 1):
        design = TrialDesign(
            sigma=sigma,
            superiority=superiority,
            equivalence=equivalence,
            max_cycles=n,
            alpha=alpha,
            two_sided=two_sided,
            gamma=gamma,
            future_effect=future_effect,
        )
        if q is not None and design.half_width(n) >= design.margin:
            continue
        alt = operating_characteristics(design, tau=tau)
        achieved = alt.b if tau > 0 else alt.a
        if achieved >= p:
            eq = operating_characteristics(design, tau=0).equivalent
            if q is None or eq >= q:
                return CyclePlan(design, achieved, eq)
    raise ValueError(f"power targets unattained at any design through {cap} cycles")
