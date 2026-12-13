"""Exact enumeration and sensitivity to participant selection."""

import itertools
import math
from dataclasses import replace

import numpy as np
import pytest
from scipy.stats import binom

from seqnof1 import (
    Decision,
    Performance,
    PopulationDecision,
    PopulationDesign,
    Target,
    TrialDesign,
    conditional_proportions,
    operating_characteristics,
    population_rates,
)

P = PopulationDesign(null=0.46, alternative=0.93, conclusive_rate=0.6)


def test_equation_9_not_the_prose():
    assert (P.m_star, P.w, P.critical_successes) == (7, 5, 6)
    assert P.size == pytest.approx(0.04017101883904)
    assert P.achieved_power == pytest.approx(0.91872606049758)
    assert binom.sf(P.w - 1, 7, 0.46) > 0.16
    assert (
        P.monitor([(str(i), Decision.B) for i in range(P.w)]).decision
        == PopulationDecision.CONTINUE
    )
    p = PopulationDesign(null=0.31, alternative=1)
    assert (p.m_star, p.w, p.critical_successes) == (3, 2, 3)


@pytest.mark.parametrize(
    "p,q", [(0, 1), (0.05, 0.95), (0.19, 0.76), (0.25, 0.55), (0.46, 0.93), (0.31, 1)]
)
def test_minimality_by_exhaustive_search(p, q):
    plan = PopulationDesign(null=p, alternative=q)
    for m in range(1, plan.m_star + 1):
        for w in range(m):
            if binom.sf(w, m, p) <= 0.05 and binom.sf(w, m, q) >= 0.8:
                assert (m, w) == (plan.m_star, plan.w)
                return
    pytest.fail("no design found")


def test_curtailed_rule_equals_fixed_rule_on_every_path():
    for outcomes in itertools.product(("A", "B"), repeat=7):
        r = P.monitor((str(i), x) for i, x in enumerate(outcomes))
        assert r.conclusive <= 7
        assert r.decision != PopulationDecision.CONTINUE
        assert (r.decision == PopulationDecision.REJECT) == (outcomes.count("B") > P.w)
        assert r.participants == r.conclusive
        assert r.successes == outcomes[: r.participants].count("B")


def test_stops_reading_at_threshold():
    def events():
        yield "p1", "futility"
        yield "p2", "inconclusive"
        for j in range(6):
            yield str(j), "B"
        raise AssertionError("look-ahead")

    r = P.monitor(events())
    assert r.decision == PopulationDecision.REJECT
    assert (r.excluded, r.conclusive, r.successes) == (2, 6, 6)
    assert P.monitor([]).decision == PopulationDecision.CONTINUE
    assert P.monitor([("1", "A"), ("2", "equivalent")]).decision == PopulationDecision.NO_REJECTION


def test_target_and_id_handling():
    plan = replace(P, target="different")
    r = plan.monitor([(str(i), x) for i, x in enumerate(["A", "B"] * 3)])
    assert r.decision == PopulationDecision.REJECT
    for events in ([("a", "B"), ("a", "B")], [("", "A")], [("a", "continue")], [("a", "unknown")]):
        with pytest.raises(ValueError):
            P.monitor(events)


def test_enrollment_is_not_assurance():
    assert P.mean_accrual_ceiling == 12
    assert P.enrollment_for(0.95) == 17
    assert binom.sf(6, 16, 0.6) < 0.95 <= binom.sf(6, 17, 0.6)
    assert P.power_at_cap(12) == pytest.approx(0.725389414, abs=1e-8)
    assert P.power_at_cap(4) == 0
    full = replace(P, conclusive_rate=1)
    assert full.enrollment_for(0.99) == P.m_star
    assert full.power_at_cap(7) == pytest.approx(P.achieved_power)
    with pytest.raises(ValueError):
        replace(P, conclusive_rate=None).enrollment_for(0.9)


def test_cap_power_against_ternary_enumeration():
    design = PopulationDesign(null=0.31, alternative=0.95, conclusive_rate=0.68)
    probs = {"B": 0.68 * 0.95, "A": 0.68 * 0.05, "inconclusive": 0.32}
    power = 0.0
    for path in itertools.product(probs, repeat=6):
        res = design.monitor((str(i), x) for i, x in enumerate(path))
        if res.decision == PopulationDecision.REJECT:
            power += math.prod(probs[y] for y in path)
    assert power == pytest.approx(design.power_at_cap(6), abs=1e-14)


def test_selection_is_not_classification():
    p = (0.2, 0.5, 0.3)
    rows = [
        Performance(a, e, b, 0, 1 - a - b - e, 1, (1,))
        for a, e, b in ((0.6, 0.1, 0.1), (0.1, 0.3, 0.1), (0.05, 0.05, 0.8))
    ]
    r = population_rates(p, rows)
    assert r.conclusive == pytest.approx(0.68)
    assert r.latent == pytest.approx(conditional_proportions(p, (0.8, 0.5, 0.9)))
    assert r.rate(Target.B) == pytest.approx((0.02 + 0.05 + 0.24) / 0.68)
    assert r.rate("different") == pytest.approx(1 - r.rate("equivalent"))
    assert r.rate("B") != pytest.approx(r.latent[2])
    assert r.rate(Target.A) == pytest.approx(0.185 / 0.68)


def test_population_pipeline():
    d = TrialDesign(sigma=4.2, superiority=11.1, max_cycles=10)
    outcomes = [operating_characteristics(d, tau=t) for t in (-15.89, 0, 15.89)]
    h0 = population_rates([1 / 3] * 3, outcomes)
    ha = population_rates([0, 0.3, 0.7], outcomes)
    plan = PopulationDesign(
        null=h0.rate("B"), alternative=ha.rate("B"), conclusive_rate=ha.conclusive
    )
    assert h0.rate("A") == pytest.approx(h0.rate("B"))
    assert np.isclose(sum(ha.declared), 1)
    assert plan.size <= 0.05 and plan.achieved_power >= 0.8


@pytest.mark.parametrize(
    "kw",
    [
        {"null": 1},
        {"alternative": -1},
        {"alpha": 0},
        {"power": 1},
        {"null": 0.94},
        {"power": 0.01},
        {"limit": 1},
        {"limit": 10_000_001},
        {"target": "any"},
        {"conclusive_rate": 0},
        {"conclusive_rate": 1.5},
    ],
)
def test_design_rejects_bad_inputs(kw):
    with pytest.raises(ValueError):
        replace(P, **kw)


@pytest.mark.parametrize(
    "p,c",
    [
        ((0.5, 0.5), (0.2, 0.8, 0.3)),
        ((0, 0, 1), (0.1, 0.3)),
        ((0.1, 0.2, 0.3), (1, 1, 1)),
        ((0.1, 0.2, 0.7), (0, 0, 0)),
        ((0, 0, 1), (-0.1, 0, 1)),
    ],
)
def test_mixture_validation(p, c):
    with pytest.raises(ValueError):
        conditional_proportions(p, c)


def test_performance_validation():
    with pytest.raises(ValueError):
        population_rates((0, 0, 1), [])
    with pytest.raises(ValueError):
        population_rates((0, 0, 1), [Performance(1, 0.5, 0.5, 0, 0, 1, (1,))] * 3)


@pytest.mark.parametrize("target", list(Target))
def test_composite_null_bound(target):
    from seqnof1 import worst_case_null

    d = TrialDesign(sigma=3.54, superiority=2.1, max_cycles=7)
    laws = [operating_characteristics(d, tau=t) for t in (-6.9, 0, 6.9)]
    cap = 1 / 3
    bound = worst_case_null(cap, laws, target=target)
    for a in range(16):
        for b in range(16 - a):
            p = (a / 15, (15 - a - b) / 15, b / 15)
            prevalence = {"A": p[0], "equivalent": p[1], "B": p[2], "different": p[0] + p[2]}[
                target
            ]
            if prevalence <= cap:
                assert population_rates(p, laws).rate(target) <= bound.rate + 1e-14
    if target == Target.B:
        assert bound.rate == pytest.approx(0.991614183, abs=1e-8)
        assert bound.prevalence == pytest.approx((0, 2 / 3, 1 / 3))
        assert population_rates((1 / 3,) * 3, laws).rate(target) == pytest.approx(0.5)


def test_zero_conclusive_composite_null():
    from seqnof1 import worst_case_null

    empty = Performance(0, 0, 0, 0, 1, 1, (1,))
    with pytest.raises(ValueError):
        worst_case_null(0.5, [])
    with pytest.raises(ValueError):
        worst_case_null(0.5, [empty] * 3)
    with pytest.raises(ArithmeticError):
        replace(P, conclusive_rate=1e-18).enrollment_for(0.95)
