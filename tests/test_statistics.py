"""Independent closed-form and quadrature oracles, plus Monte Carlo checks."""

import math
from dataclasses import replace

import numpy as np
import pytest
from scipy.integrate import quad
from scipy.stats import norm

from seqnof1 import (
    Decision,
    TrialDesign,
    monitor,
    operating_characteristics,
    paper_cycles,
    plan_cycles,
    simulate,
)
from seqnof1._numerics import boundaries
from seqnof1.performance import _integrate

D = TrialDesign(sigma=3.54, superiority=2.1, max_cycles=7)
MPH = TrialDesign(sigma=4.2, superiority=11.1, max_cycles=10)
TERMINAL = tuple(v for v in Decision if v != Decision.CONTINUE)


@pytest.mark.parametrize("two_sided", [True, False])
@pytest.mark.parametrize("tau", [-6.2, 0.0, 3.1, 5.7])
def test_single_look_normal_oracle(tau, two_sided):
    d = TrialDesign(
        sigma=2.7, superiority=4.2, equivalence=3.5, max_cycles=12, looks=(12,), two_sided=two_sided
    )
    a = operating_characteristics(d, tau=tau)
    sd = math.sqrt(2 * d.sigma**2 / 12)
    w = norm.isf(0.025 if two_sided else 0.05) * sd
    expected = norm(loc=tau, scale=sd)
    assert a.a == pytest.approx(expected.cdf(-4.2 - w), abs=2e-14)
    assert a.b == pytest.approx(expected.sf(4.2 + w), abs=2e-14)
    assert a.equivalent == pytest.approx(expected.cdf(3.5 - w) - expected.cdf(-3.5 + w), abs=2e-14)
    assert a.expected_cycles == 12
    assert a.stop_probabilities == (1.0,)
    with pytest.raises(ValueError):
        a.mcse(Decision.A)


def test_two_look_spending_against_adaptive_quadrature():
    d = replace(D, looks=(2, 7))
    z1, z2 = d.critical_values
    rho = math.sqrt(2 / 7)
    expected_first = 2 * norm.sf(norm.isf(0.025) / rho)
    assert norm.sf(z1) == pytest.approx(expected_first, abs=1e-14)
    second, error = quad(
        lambda z: norm.pdf(z) * norm.sf((z2 - rho * z) / math.sqrt(1 - rho * rho)),
        -np.inf,
        z1,
        epsabs=1e-13,
        epsrel=1e-13,
    )
    assert error < 1e-12
    assert expected_first + second == pytest.approx(0.05, abs=3e-13)


@pytest.mark.parametrize("n,alpha", [(7, 0.05), (52, 0.05), (84, 0.001), (110, 1e-8)])
def test_quadrature_refinement(n, alpha):
    d = replace(D, max_cycles=n, alpha=alpha)
    refined = boundaries(d.schedule, d.alpha, order=26)
    np.testing.assert_allclose(d.critical_values, refined, rtol=0, atol=5e-10)
    a = operating_characteristics(d, tau=2.1)
    b = _integrate(d, 2.1, order=26)
    np.testing.assert_allclose(a.stop_probabilities, b.stop_probabilities, rtol=0, atol=3e-11)


@pytest.mark.parametrize("two_sided", [False, True])
def test_one_directional_budget_at_boundary(two_sided):
    # Opposite decisions are numerically negligible when the margins are far apart.
    d = TrialDesign(
        sigma=1,
        superiority=20,
        equivalence=0.1,
        max_cycles=25,
        two_sided=two_sided,
        looks=(1, 3, 5, 7, 15, 24, 25),
    )
    p = operating_characteristics(d, tau=20)
    assert p.b == pytest.approx(0.025 if two_sided else 0.05, abs=1e-12)
    assert p.a == p.equivalent == 0


def test_directional_alpha_is_not_a_familywise_guarantee():
    d = TrialDesign(sigma=1, superiority=1e-6, max_cycles=10)
    first = operating_characteristics(d, tau=0)
    both = operating_characteristics(replace(d, two_sided=True), tau=0)
    assert 0.099 < first.a + first.b <= 0.1
    assert 0.049 < both.a + both.b <= 0.05


def test_conditional_power_oracle():
    d = TrialDesign(
        sigma=2,
        superiority=3,
        equivalence=2,
        max_cycles=12,
        looks=(4, 12),
        gamma=0.05,
        future_effect=0.7,
    )
    result = monitor(d, [1, 1, 3, 3])
    actual = result.history[0].conditional_probabilities
    # Direct distribution of the sum of the remaining eight differences.
    future_sum = norm(loc=8 * 0.7, scale=math.sqrt(8 * 2 * 2**2))
    w = d.half_width(12)
    expected = (
        future_sum.cdf(12 * (-3 - w) - 8),
        future_sum.cdf(12 * (2 - w) - 8) - future_sum.cdf(12 * (-2 + w) - 8),
        future_sum.sf(12 * (3 + w) - 8),
    )
    np.testing.assert_allclose(actual, expected, atol=1e-14)
    assert all(0 <= v <= 1 for v in actual) and sum(actual) <= 1


def test_scale_and_sign_invariance_with_futility():
    d = TrialDesign(
        sigma=2,
        superiority=3.5,
        equivalence=2.5,
        max_cycles=18,
        looks=(2, 3, 7, 9, 11, 18),
        gamma=0.1,
        future_effect=0.5,
    )
    a = operating_characteristics(d, tau=2.5)
    b = operating_characteristics(
        replace(d, sigma=20, superiority=35, equivalence=25, future_effect=-5), tau=-25
    )
    np.testing.assert_allclose(
        [a.a, a.equivalent, a.b, a.futility, a.inconclusive],
        [b.b, b.equivalent, b.a, b.futility, b.inconclusive],
        atol=1e-12,
    )
    np.testing.assert_allclose(a.stop_probabilities, b.stop_probabilities, atol=1e-12)


@pytest.mark.parametrize(
    "design,tau",
    [
        (D, 6.9),
        (MPH, 15.89),
        (replace(D, gamma=0.2), 0),
        (replace(MPH, gamma=0.2), 15.89),
        (
            TrialDesign(
                sigma=2.1,
                superiority=3,
                equivalence=2,
                max_cycles=14,
                looks=(1, 4, 5, 11, 14),
                gamma=0.14,
                future_effect=-0.3,
            ),
            1.8,
        ),
    ],
)
def test_mc_vs_integrated(design, tau):
    reps = 65_537
    a = operating_characteristics(design, tau=tau)
    mc = simulate(design, tau=tau, repetitions=reps, seed=744)
    assert abs(mc.expected_cycles - a.expected_cycles) < 6 * design.max_cycles / (
        2 * math.sqrt(reps)
    )
    for key in TERMINAL:
        p = a.probability(key)
        assert abs(p - mc.probability(key)) < 6 * math.sqrt(p * (1 - p) / reps) + 6 / reps
        assert mc.mcse(key) >= 0


def test_person_effect_is_drawn_once():
    d = replace(MPH, looks=(10,))
    a = simulate(d, tau=12, psi=6, true_sigma=5, seed=867, repetitions=100_000)
    assert a.b == pytest.approx(
        norm.sf((11.1 + d.half_width(10) - 12) / math.sqrt(36 + 5)), abs=0.006
    )
    assert a == simulate(d, tau=12, psi=6, true_sigma=5, seed=867, repetitions=100_000)
    assert a.conclusive == pytest.approx(1 - a.inconclusive)


def test_paper_counts_and_power_shortfall():
    inputs = {"sigma": 3.54, "superiority": 2.1, "tau": 6.9}
    counts = paper_cycles(**inputs)
    assert (counts.superiority, counts.equivalence, counts.joint) == (7, 52, 52)
    assert paper_cycles(sigma=0.2, superiority=5, tau=10).joint == 2
    assert D.half_width(7) > D.margin
    a = operating_characteristics(D, tau=6.9)
    assert a.equivalent == 0
    assert 0.799 < a.b < 0.8
    assert plan_cycles(**inputs, equivalence_power=None).design.max_cycles == 8
    both = plan_cycles(**inputs)
    assert both.design.max_cycles == 52
    assert both.superiority_power >= 0.8 and both.equivalence_power >= 0.8
    assert operating_characteristics(replace(D, max_cycles=51), tau=0).equivalent < 0.8


def test_mph_sizing():
    args = {"sigma": 4.2, "superiority": 11.1, "tau": -15.89}
    approx = paper_cycles(**args)
    assert (approx.superiority, approx.equivalence) == (10, 3)
    target = plan_cycles(**args)
    assert target.design == MPH
    assert target.superiority_power == pytest.approx(0.80064, abs=1e-5)


@pytest.mark.parametrize(
    "kw",
    [
        {"limit": 513},
        {"limit": 2},
        {"tau": 2.1},
        {"power": 0.3},
        {"equivalence_power": 1},
        {"tau": 1e145},
    ],
)
def test_failed_plans(kw):
    with pytest.raises(ValueError):
        plan_cycles(**({"sigma": 3.54, "superiority": 2.1, "tau": 6.9} | kw))


def test_failed_approximation_and_simulation():
    with pytest.raises(ValueError, match="512"):
        paper_cycles(sigma=1e3, superiority=1, tau=2)
    with pytest.raises(ValueError):
        paper_cycles(sigma=1, superiority=1, tau=2, equivalence_power=None)
    with pytest.raises(ValueError):
        simulate(D, tau=1, repetitions=3, seed=1, psi=-1)
    with pytest.raises(ValueError):
        simulate(D, tau=1, repetitions=3, seed=1, true_sigma=0)
    with pytest.raises(ValueError):
        operating_characteristics(D, tau=1e145)


def test_paper_cycles_rejects_counts_above_the_design_limit():
    with pytest.raises(ValueError, match="512"):
        paper_cycles(sigma=54, superiority=10, equivalence=10, tau=60)
