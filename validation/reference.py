"""Independent simulation of both occasions. Run from the source tree.

With no arguments print a machine-readable comparison. Input boundary values
come from the package. All remaining decisions here use separate arithmetic.
No clinical data are read or written.
"""

from __future__ import annotations

import json
import math
import platform
from dataclasses import asdict, replace
from importlib.metadata import version

import numpy as np
from scipy.special import ndtr

from seqnof1 import PopulationDesign, TrialDesign, operating_characteristics

REPS = 250_000
SEED = 713176
KEYS = ("a", "equivalent", "b", "futility", "inconclusive")


def compare(d: TrialDesign, tau: float, seed: int) -> dict[str, object]:
    """Independent occasion-level oracle. Uses the actual printed decision inequalities."""
    rng = np.random.default_rng(seed)
    n = d.max_cycles
    count = np.zeros(5, dtype=np.int64)
    total_cycles = 0
    plug_in_b = 0
    for start in range(0, REPS, 5000):
        size = min(5000, REPS - start)
        # The common baseline and cycle effects cancel algebraically.
        sign = rng.choice([-1.0, 1.0], size=(size, n))
        first = -sign * (tau / 2) + rng.normal(0, d.sigma, (size, n))
        second = sign * (tau / 2) + rng.normal(0, d.sigma, (size, n))
        pairs = sign * (second - first)
        status = np.full(size, -1)
        plugin = np.full(size, -1)
        for k, z in zip(d.schedule, d.critical_values, strict=True):
            x = pairs[:, :k]
            estimate = x.mean(axis=1)
            width = z * math.sqrt(2 * d.sigma**2 / k)
            low, high = estimate - width, estimate + width
            result = np.select(
                [
                    high <= -d.superiority,
                    (low > -d.margin) & (high < d.margin),
                    low >= d.superiority,
                ],
                [0, 1, 2],
                default=-1,
            )
            if k == n:
                result[result < 0] = 4
            elif d.gamma:
                # Work with the sum of the unobserved differences.
                mean = d.future_effect * (n - k)
                sd = d.sigma * math.sqrt(2 * (n - k))
                observed = x.sum(axis=1)
                final = d.critical_values[-1] * math.sqrt(2 * n * d.sigma**2)
                a = ndtr((-n * d.superiority - final - observed - mean) / sd)
                b = ndtr((-n * d.superiority - final + observed + mean) / sd)
                e = np.maximum(
                    0.0,
                    ndtr((n * d.margin - final - observed - mean) / sd)
                    - ndtr((-n * d.margin + final - observed - mean) / sd),
                )
                result[(result < 0) & (a < d.gamma) & (e < d.gamma) & (b < d.gamma)] = 3
            new = (status < 0) & (result >= 0)
            status[new] = result[new]
            total_cycles += k * int(new.sum())
            if not d.gamma:
                # Deliberately uncalibrated sensitivity analysis, changing only SD.
                margin = z * x.std(axis=1, ddof=1) / math.sqrt(k)
                low, high = estimate - margin, estimate + margin
                plugin[(plugin < 0) & (low >= d.superiority)] = 2
                plugin[
                    (plugin < 0)
                    & ((high <= -d.superiority) | ((low > -d.margin) & (high < d.margin)))
                ] = 0
        count += np.bincount(status, minlength=5)
        plug_in_b += int((plugin == 2).sum())
    integrated = operating_characteristics(d, tau=tau)
    checks = {}
    for i, key in enumerate(KEYS):
        p = getattr(integrated, key)
        se = math.sqrt(p * (1 - p) / REPS)
        estimate = float(count[i] / REPS)
        if abs(p - estimate) > 6 * se + 6 / REPS:
            raise ArithmeticError(f"Monte Carlo discrepancy for {key}, tau={tau}")
        checks[key] = {"integrated": p, "simulated": estimate, "mcse_under_model": se}
    if abs(total_cycles / REPS - integrated.expected_cycles) > 3 * n / math.sqrt(REPS):
        raise ArithmeticError("mean duration mismatch")
    return {
        "design": asdict(d),
        "tau": tau,
        "seed": seed,
        "critical_values": d.critical_values,
        "probabilities": checks,
        "simulated_cycles": total_cycles / REPS,
        "integrated_cycles": integrated.expected_cycles,
        "uncalibrated_sample_sd_b": None if d.gamma else plug_in_b / REPS,
    }


def main() -> None:
    first = TrialDesign(max_cycles=7, sigma=3.54, superiority=2.1)
    second = TrialDesign(max_cycles=10, sigma=4.2, superiority=11.1)
    cases = [
        (first, 0.0),
        (first, 2.1),
        (first, 6.9),
        (replace(first, max_cycles=52), 0.0),
        (second, 0.0),
        (second, 11.1),
        (second, 15.89),
        (replace(first, gamma=0.2), 6.9),
        (replace(second, gamma=0.2), 15.89),
        (
            replace(second, gamma=0.1, future_effect=-2.0, equivalence=6.0, looks=(2, 4, 7, 10)),
            -10.0,
        ),
    ]
    plan = PopulationDesign(null=0.46, alternative=0.93, conclusive_rate=0.6)
    payload = {
        "python": platform.python_version(),
        "packages": {k: version(k) for k in ("numpy", "scipy")},
        "replicates_per_case": REPS,
        "checks": [compare(d, tau, SEED + i) for i, (d, tau) in enumerate(cases)],
        "population": {
            "protocol": asdict(plan),
            "size": plan.size,
            "power": plan.achieved_power,
            "mean_accrual_ceiling": plan.mean_accrual_ceiling,
            "enrollment_for_95_percent": plan.enrollment_for(0.95),
            "power_at_ceiling": plan.power_at_cap(plan.mean_accrual_ceiling),
        },
    }
    print(json.dumps(payload, allow_nan=False, indent=2))


if __name__ == "__main__":
    main()
