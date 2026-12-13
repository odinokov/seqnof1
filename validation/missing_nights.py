"""Check the error rates of the sleep example when scored nights are missing.

Run from the source tree: python validation/missing_nights.py [--paths N]

Simulates night-level data (week effect plus night noise) for the demo plan and a
set of missing-night patterns. Look k is decided exactly as seqnof1.diary
does: classify() on the plan's design with the SD scaled by widening() of the
weeks so far, stopping at the first look that is not "continue". A pattern passes
when no error rate exceeds the no-missing baseline by more than 2 Monte Carlo SE.
Deterministic seed. The default size runs in well under a minute. Use --paths 500000
for the full check. Not a proof: it covers only the listed patterns.
"""

from __future__ import annotations

import argparse
import math
from dataclasses import replace

import numpy as np

from seqnof1 import Decision, diary
from seqnof1.design import OUTCOMES, classify

SEED = 20270615
PAIRS = 6


def pattern(*counts):
    """Recorded nights per week for the six pairs, given as (first pair, ..., last pair)."""
    return [m for m in counts for _ in range(2)]


PATTERNS = {
    "none": pattern(5, 5, 5, 5, 5, 5),
    "demo (4 of 5 everywhere)": pattern(4, 4, 4, 4, 4, 4),
    "heavy (3 of 5 everywhere)": pattern(3, 3, 3, 3, 3, 3),
    "late, last pair 4 of 5": pattern(5, 5, 5, 5, 5, 4),
    "late, last 2 pairs 4 of 5": pattern(5, 5, 5, 5, 4, 4),
    "late, last 2 pairs 3 of 5": pattern(5, 5, 5, 5, 3, 3),
    "early, first 2 pairs 4 of 5": pattern(4, 4, 5, 5, 5, 5),
    "early, first 2 pairs 3 of 5": pattern(3, 3, 5, 5, 5, 5),
    "one heavy pair in the middle": pattern(5, 5, 3, 5, 5, 5),
    "alternating 3 and 5": pattern(3, 5, 3, 5, 3, 5),
}


def weeks_for(plan, counts):
    """Weeks with the given recorded counts, for the code under test."""
    order = "".join(plan["order"])
    return [
        diary.Week(i + 1, c, 5, [0.0] * m)
        for i, (c, m) in enumerate(zip(order, counts, strict=True))
    ]


def decisions(plan, counts, diffs, with_stop=False):
    """Decision per path, using classify() with the widened design at every look."""
    d = diary.design_for(plan)
    weeks = weeks_for(plan, counts)
    running = np.cumsum(diffs, axis=1) / np.arange(1, diffs.shape[1] + 1)
    out = np.full(len(diffs), -1)
    stop = np.full(len(diffs), diffs.shape[1])
    for k in (k for k in d.schedule if k <= diffs.shape[1]):
        scaled = replace(d, sigma=d.sigma * diary.widening(weeks[: 2 * k]))
        codes = classify(scaled, k, running[:, k - 1])[0]
        new = (out == -1) & (codes >= 0)
        stop = np.where(new, k, stop)
        out = np.where(new, codes, out)
    return (out, stop) if with_stop else out


def simulate(plan, counts, tau, share, paths, rng):
    """Paired B - A differences per cycle, from week effects and night noise."""
    d = diary.design_for(plan)
    week_var = d.sigma**2  # variance of a full five-night week mean
    sw = math.sqrt(share * week_var)
    sn = math.sqrt((1 - share) * week_var * 5)
    m = np.array(counts)
    means = tau * np.array([c == "B" for c in "".join(plan["order"])])
    means = means + sw * rng.standard_normal((paths, 2 * PAIRS))
    means = means + sn / np.sqrt(m) * rng.standard_normal((paths, 2 * PAIRS))
    first, second = means[:, ::2], means[:, 1::2]
    sign = np.array([1 if o == "BA" else -1 for o in plan["order"]])
    return sign * (first - second)


def rate(codes, outcome):
    p = float(np.mean(codes == OUTCOMES.index(outcome)))
    return p, math.sqrt(p * (1 - p) / len(codes))


def check_against_decide(plan, counts, paths=60):
    """The vectorized path must agree with diary.decide() on decision and stopping look.
    Returns (paths checked, paths that stopped early)."""
    rng = np.random.default_rng(SEED)
    sign = [1 if o == "BA" else -1 for o in plan["order"]]
    early = 0
    for tau in (10, 20, -20):
        diffs = simulate(plan, counts, tau, 0.5, paths, rng)
        codes, stops = decisions(plan, counts, diffs, with_stop=True)
        for path in range(paths):
            weeks = weeks_for(plan, counts)
            for i, w in enumerate(weeks):  # first week of each cycle carries the whole difference
                value = float(sign[i // 2] * diffs[path, i // 2]) if i % 2 == 0 else 0.0
                w.values[:] = [value] * len(w.values)
            result = diary.decide(plan, weeks)[2]
            expected = (
                -1 if result.decision == Decision.CONTINUE else OUTCOMES.index(result.decision)
            )
            assert (codes[path], stops[path]) == (expected, result.cycles), (counts, tau, path)
            early += result.cycles < PAIRS
    return 3 * paths, early


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("--paths", type=int, default=40_000)
    args = parser.parse_args()
    plan, _ = diary.load_study(diary.DEMO)
    checked = early = 0
    for counts in PATTERNS.values():
        n, e = check_against_decide(plan, counts)
        checked, early = checked + n, early + e
    print(
        f"Cross-check with diary.decide(): {checked} paths agree on decision and stopping look, {early} stopped early."
    )
    print(f"{args.paths} paths per cell, seed {SEED}. Rates in %, with Monte Carlo SE.")
    print("false B and false equiv: true effect +10 (the margin). false A: -10.")
    print("power: B at +20. equiv at 0: equivalence declared at zero effect.\n")
    head = f"{'pattern':30s} {'share':>5s} {'false B':>12s} {'false equiv':>12s} {'false A':>12s} {'power':>7s} {'equiv@0':>8s}"
    print(head)
    failed = []
    for share in (0.0, 0.5):
        base = None
        for name, counts in PATTERNS.items():
            cells = {}
            for tau in (10, -10, 20, 0):
                codes = decisions(
                    plan,
                    counts,
                    simulate(
                        plan, counts, tau, share, args.paths, np.random.default_rng(SEED + tau)
                    ),
                )
                cells[tau] = codes
            fb, eb = rate(cells[10], Decision.B)
            fe, ee = rate(cells[10], Decision.EQUIVALENT)
            fa, ea = rate(cells[-10], Decision.A)
            pw, _ = rate(cells[20], Decision.B)
            eq0, _ = rate(cells[0], Decision.EQUIVALENT)
            row = (fb, fe, fa)
            ses = (eb, ee, ea)
            if base is None:
                base = row
            bad = any(r > b + 2 * se for r, b, se in zip(row, base, ses, strict=True))
            if bad:
                failed.append((name, share))
            print(
                f"{name:30s} {share:5.1f} {100 * fb:6.2f}±{100 * eb:4.2f} {100 * fe:6.2f}±{100 * ee:4.2f} "
                f"{100 * fa:6.2f}±{100 * ea:4.2f} {100 * pw:7.1f} {100 * eq0:8.1f}"
                + ("  ABOVE BASELINE" if bad else "")
            )
    print(
        "\nAll patterns at or below the no-missing baseline + 2 SE."
        if not failed
        else f"\nABOVE BASELINE: {failed}"
    )
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
