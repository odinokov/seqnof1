"""Numerical primitives for a Gaussian random walk in units of the paired SD."""

from __future__ import annotations

import math
from functools import lru_cache
from numbers import Integral, Real

import numpy as np
from numpy.typing import NDArray
from scipy.optimize import brentq
from scipy.special import log_ndtr, ndtr, ndtri, ndtri_exp, roots_legendre

Vector = NDArray[np.float64]
Grid = tuple[Vector, Vector]
RADIUS = 11.0
_LOG_TINY = math.log(1e-20)


def real(value: object, name: str) -> float:
    if isinstance(value, bool) or not isinstance(value, Real) or not math.isfinite(value):
        raise ValueError(f"{name} must be a finite real number")
    return float(value)


def integer(value: object, name: str, minimum: int = 1) -> int:
    if isinstance(value, bool) or not isinstance(value, Integral) or value < minimum:
        raise ValueError(f"{name} must be an integer >= {minimum}")
    return int(value)


def probability(value: object, name: str, *, closed: bool = False) -> float:
    x = real(value, name)
    if 0 < x < 1 or (closed and x in (0, 1)):
        return x
    raise ValueError(f"{name} must be in " + ("[0, 1]" if closed else "(0, 1)"))


@lru_cache(maxsize=8)
def _rule(order: int) -> Grid:
    nodes, weights = roots_legendre(order)
    return nodes, weights


def grid(lo: float, hi: float, order: int = 16) -> Grid:
    """Composite Gauss-Legendre rule. Each panel spans at most five innovation SDs."""
    nodes, weights = _rule(order)
    panels = max(1, math.ceil((hi - lo) / 5))
    half = (hi - lo) / (2 * panels)
    centers = lo + (np.arange(panels) * 2 + 1) * half
    return (centers[:, None] + half * nodes).ravel(), np.tile(half * weights, panels)


def propagate(previous: Grid, gap: int, nodes: Vector, weights: Vector) -> Grid:
    """Convolve the surviving subprobability measure with N(0, gap)."""
    locations, mass = previous
    kernel = nodes[:, None] - locations
    np.square(kernel, out=kernel)
    kernel *= -0.5 / gap
    np.exp(kernel, out=kernel)
    density = np.einsum("ij,j->i", kernel, mass) / math.sqrt(2 * math.pi * gap)
    return nodes, weights * density


def origin() -> Grid:
    return np.zeros(1), np.ones(1)


def interval_mass(lower: Vector, upper: Vector) -> Vector:
    """Normal CDF difference, avoiding cancellation in the positive tail."""
    return np.asarray(
        np.where(lower > 0, ndtr(-lower) - ndtr(-upper), ndtr(upper) - ndtr(lower)),
        dtype=np.float64,
    )


@lru_cache(maxsize=256)
def boundaries(looks: tuple[int, ...], tail: float, order: int = 16) -> tuple[float, ...]:
    """Calibrate each *first* upper crossing to its Lan-DeMets alpha increment."""
    z = -ndtri(tail / 2)
    n = looks[-1]
    last = 0
    log_previous = -math.inf
    values: list[float] = []
    surviving = origin()
    for k in looks:
        log_spend = float(math.log(2) + log_ndtr(-z * math.sqrt(n / k)))
        if log_spend < _LOG_TINY:
            # Skip integration in the far tail. Bound the cumulative excess by
            # the sum of these marginal probabilities (< 1e-20 per skipped look).
            values.append(float(-ndtri_exp(log_spend)))
            continue
        if last == 0:
            bound = float(-ndtri_exp(log_spend))
        else:
            diff = math.exp(log_spend) * -math.expm1(log_previous - log_spend)
            bound = _quantile(surviving, k, last, diff)
        values.append(bound)
        if k < n:
            nodes, weights = grid(-RADIUS * math.sqrt(k), bound * math.sqrt(k), order)
            surviving = propagate(surviving, k - last, nodes, weights)
        log_previous, last = log_spend, k
    return tuple(values)


def _quantile(surviving: Grid, k: int, last: int, target: float) -> float:
    nodes, masses = surviving
    scale = math.sqrt(k - last)

    def residual(z: float) -> float:
        return float(np.dot(masses, ndtr((nodes - z * math.sqrt(k)) / scale))) - target

    return float(brentq(residual, -RADIUS, RADIUS, xtol=1e-13))
