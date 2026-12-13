"""Public monitor contracts, decision edges and replay invariants."""

import copy
import hashlib
import json
import pickle
import struct
from dataclasses import FrozenInstanceError, replace
from decimal import Decimal
from fractions import Fraction

import numpy as np
import pandas as pd
import pytest

from seqnof1 import (
    Decision,
    Monitor,
    TrialDesign,
    monitor,
    paired_differences,
    randomize_cycles,
)

ENNIS = TrialDesign(sigma=3.54, superiority=2.1, max_cycles=7)


def test_published_partial_replay():
    # Approximate plotted differences in section 5.1. The printed z values
    # have limited precision. Verify the intervals and both decisions.
    r = monitor(ENNIS, [10, 9.5, 4.5])
    assert (r.cycles, r.estimate, r.next_look) == (3, 8, 4)
    assert [look.decision for look in r.history] == [Decision.CONTINUE] * 2
    assert [look.critical_value for look in r.history] == pytest.approx([3.49, 2.78], abs=0.006)
    assert [look.lower for look in r.history] == pytest.approx([-2.6, -0.035], abs=0.02)
    assert [look.upper for look in r.history] == pytest.approx([22.1, 16.04], abs=0.02)
    assert r.history[0].estimate == 9.75
    assert r.history[0].standard_error == pytest.approx(3.54)


def test_monitor_state_copy_and_pickle():
    live = Monitor(ENNIS)
    empty = live.result
    assert (empty.cycles, empty.decision, empty.history, empty.ignored) == (
        0,
        Decision.CONTINUE,
        (),
        0,
    )
    assert (empty.next_look, live.seen, empty.estimate) == (2, 0, 0.0)
    json.dumps(live.record(), allow_nan=False)
    live.add([5.0, 4.75])
    assert live.result.estimate == 4.875 and live.seen == 2
    before = (live.record(), live.seen)
    for other in (copy.copy(live), copy.deepcopy(live), pickle.loads(pickle.dumps(live))):
        other.add(4.5)
        assert other.result == monitor(ENNIS, [5.0, 4.75, 4.5])
        assert (live.record(), live.seen) == before
    with pytest.raises(FrozenInstanceError):
        live.result.cycles = 999
    with pytest.raises(AttributeError):
        live.result = other.result
    with pytest.raises(TypeError, match="TrialDesign"):
        Monitor(None)
    with pytest.raises(TypeError, match="TrialDesign"):
        monitor(None, [1])
    assert live.design == ENNIS


def test_pair_orientation_unsigned_and_seed():
    x = paired_differences(np.array([[9, 4], [4, 9]], dtype=np.uint8), ["AB", "BA"])
    np.testing.assert_array_equal(x, [-5, -5])
    assert x.shape == (2,)
    expected = randomize_cycles(30, seed=0)
    assert set(expected) == {"AB", "BA"}
    assert expected == randomize_cycles(30, seed=0)
    assert expected != randomize_cycles(30, seed=1)


@pytest.mark.parametrize(
    "outcomes,order",
    [
        ([[1]], ["AB"]),
        ([], []),
        ([[1, 0]], ["AA"]),
        ([[1, 2]], []),
        ([[1, np.nan]], ["BA"]),
        ([[1j, 2]], ["AB"]),
        ([[1, 2]], ["ab"]),
    ],
)
def test_incomplete_pairs_fail(outcomes, order):
    with pytest.raises(ValueError):
        paired_differences(outcomes, order)


def test_stop_ignores_the_tail_and_record_is_json():
    m = Monitor(ENNIS)
    m.add([30, 30])
    m.add(-300)
    m.add(np.array([-300.0, 5.0]))
    a = m.result
    assert (a.decision, a.estimate, a.cycles, a.ignored, a.next_look) == (
        Decision.B,
        30,
        2,
        3,
        None,
    )
    assert m.seen == 5
    digest = bytes(32)
    for value in [30, 30]:
        digest = hashlib.sha256(digest + struct.pack(">d", value)).digest()
    assert a.digest == digest.hex()
    rec = json.loads(json.dumps(m.record(), allow_nan=False))
    assert rec["schema"] == "seqnof1/1" and set(rec["versions"]) == {"seqnof1", "numpy", "scipy"}
    assert rec["result"]["decision"] == "B" and rec["seen"] == 5
    assert rec["design"]["sigma"] == 3.54 and rec["schedule"] == list(ENNIS.schedule)
    assert rec["critical_values"] == list(ENNIS.critical_values)
    assert monitor(ENNIS, [-30, -30, 300]).decision == Decision.A
    flat = monitor(ENNIS, [0, 0, 0, 0])
    assert (flat.decision, flat.cycles, flat.next_look) == (Decision.CONTINUE, 4, 5)


def test_failure_does_not_corrupt_existing_state():
    m = Monitor(ENNIS)
    m.add([1.0, -2.0])
    before = (m.record(), m.seen)
    bad_inputs = (
        [np.inf],
        [np.nan],
        [1e150],
        [],
        [[1.0]],
        [[1.0, 2.0]],
        [True],
        ["a"],
        np.array(["a"], dtype=object),
        [1j],
        np.array(["2000-01-01"], dtype="datetime64[D]"),
        pd.Series([1.0, None], dtype="Float64"),
        np.ma.array([1.0, 2.0], mask=[False, True]),
    )
    for bad in bad_inputs:
        with pytest.raises(ValueError):
            m.add(bad)
        assert (m.record(), m.seen) == before
    with pytest.raises(ValueError):
        monitor(ENNIS, [[1.0, 2.0]])


def test_accepted_input_types_agree():
    expected = monitor(ENNIS, [1.0, 2.0, 3.0])
    for x in (
        (1, 2, 3),
        np.array([1, 2, 3], dtype=np.uint8),
        np.array([1, 2, 3], dtype=np.float32),
        pd.Series([1, 2, 3]),
        np.array([1, 2, 3], dtype=object),
    ):
        assert monitor(ENNIS, x) == expected


def test_arbitrary_chunking_is_exactly_invariant():
    rng = np.random.default_rng(3456)
    x = rng.normal(size=120) + np.linspace(-2, 2, 120)
    d = TrialDesign(
        sigma=0.91,
        superiority=0.83,
        equivalence=0.52,
        max_cycles=57,
        looks=(2, 5, 6, 11, 17, 36, 57),
        gamma=0.03,
    )
    whole = Monitor(d)
    whole.add(x)
    reference = whole.record()
    assert monitor(d, x) == whole.result
    for size in (1, 2, 3, 7, 40, 60):
        live = Monitor(d)
        for i in range(0, len(x), size):
            live.add(x[i : i + size])
        assert live.record() == reference


def test_no_unscheduled_looks_no_reset_at_terminal():
    d = replace(ENNIS, looks=(3, 7))
    m = Monitor(d)
    m.add([200, 200])
    assert m.result.next_look == 3
    m.add([-400, 0, 0, 0, 0])
    assert m.result.decision == Decision.INCONCLUSIVE
    assert m.result.next_look is None
    m.add(900)
    assert m.result.estimate == 0
    assert m.result.ignored == 1


def test_interval_edges_and_indifference_gap():
    d = TrialDesign(sigma=1, superiority=5, max_cycles=2, equivalence=3)
    w = d.half_width(2)
    # Setting the margin to the exact half-width must not count as equivalence.
    tight = replace(d, equivalence=w)
    assert monitor(tight, [0, 0]).decision == Decision.INCONCLUSIVE
    assert monitor(d, [0, 0]).decision == Decision.EQUIVALENT
    assert monitor(d, [4, 4]).decision == Decision.INCONCLUSIVE
    exact = replace(d, superiority=8 - w)
    for value, decision in ((8, Decision.B), (-8, Decision.A)):
        assert monitor(exact, [value, value]).decision == decision


def test_conditional_power_only_before_final_and_after_efficacy():
    d = replace(ENNIS, gamma=0.2)
    r = monitor(d, [0, 0, 50])
    assert r.decision == Decision.FUTILITY
    pa, pe, pb = r.history[0].conditional_probabilities
    assert pe == 0 and pa == pb and 0 < pa < 0.2
    r = monitor(d, [25, 25])
    assert r.decision == Decision.B
    final = replace(d, looks=(7,))
    last = monitor(final, [0] * 7)
    assert last.decision == Decision.INCONCLUSIVE
    assert last.history[-1].conditional_probabilities is None


def test_compensated_sum():
    design = replace(ENNIS, max_cycles=3, looks=(3,))
    result = monitor(design, [1e16, 1, -1e16])
    assert result.estimate == 1 / 3


@pytest.mark.parametrize(
    "kw",
    [
        {"sigma": np.nan},
        {"sigma": True},
        {"sigma": 0},
        {"sigma": 1e-150},
        {"superiority": -1},
        {"equivalence": 0},
        {"equivalence": 3},
        {"max_cycles": 0},
        {"max_cycles": 512.5},
        {"max_cycles": 513},
        {"max_cycles": True},
        {"looks": ()},
        {"looks": (3, 2, 7)},
        {"looks": (2, 2, 7)},
        {"looks": (1, 6)},
        {"looks": (0, 7)},
        {"alpha": 1e-12},
        {"alpha": 0.5},
        {"two_sided": 1},
        {"gamma": -0.1},
        {"gamma": 1},
        {"future_effect": float("inf")},
    ],
)
def test_protocol_validation(kw):
    with pytest.raises(ValueError):
        replace(ENNIS, **kw)


def test_masked_and_nonnumeric_inputs():
    masked = np.ma.array([[1, 2]], mask=[[False, True]])
    with pytest.raises(ValueError):
        paired_differences(masked, ["AB"])
    with pytest.raises(ValueError):
        paired_differences([[1, 2]], np.ma.array(["AB"], mask=[True]))
    for x in (masked, [True, False], np.array(["2000-01-01"], dtype="datetime64[D]")):
        with pytest.raises(ValueError):
            monitor(ENNIS, x)


def test_resolution_and_equivalence_feasibility():
    assert ENNIS.equivalence_looks == ()
    assert replace(ENNIS, max_cycles=52).equivalence_looks[-1] == 52
    with pytest.raises(ValueError, match="too small"):
        replace(ENNIS, sigma=1e-19)


def test_ba_ties_have_no_negative_zero_and_replay_digest_matches():
    x = paired_differences([[2, 2], [3, 3]], ["BA", "BA"])
    assert not np.signbit(x).any()
    assert monitor(ENNIS, x).digest == monitor(ENNIS, np.zeros(2)).digest


def _unscheduled_look():
    ENNIS.half_width(1)


def _bad_looks():
    TrialDesign(sigma=1, superiority=1, max_cycles=3, looks=3)


def _no_terminal_outcome():
    from seqnof1 import operating_characteristics

    operating_characteristics(ENNIS, tau=0).probability(Decision.CONTINUE)


@pytest.mark.parametrize(
    ("call", "message"),
    [
        (_unscheduled_look, "scheduled look"),
        (_bad_looks, "sequence of cycle counts"),
        (_no_terminal_outcome, "terminal outcome"),
    ],
)
def test_bad_arguments_raise_clear_errors(call, message):
    with pytest.raises(ValueError, match=message):
        call()


def test_import_forms():
    from seqnof1.monitor import Monitor as M
    from seqnof1.monitor import monitor as f

    assert M is Monitor and f is monitor


@pytest.mark.parametrize(
    "bad",
    [
        [Decimal("1.5"), 2],
        [1.5, Decimal(2)],
        [Fraction(1, 3), 2],
        [2**64, 1],
        ["1", "2"],
        pd.Series(["1", "2"], dtype="string"),
        pd.Series([True, False], dtype="boolean"),
    ],
)
def test_inputs_rejected(bad):
    with pytest.raises(ValueError):
        monitor(ENNIS, bad)


@pytest.mark.parametrize(
    "good",
    [
        [2**63, 1],
        np.array([Decimal("1.5"), 2], dtype=object),
        pd.Series([Decimal("1.5"), Decimal(2)]),
        np.array(["1", "2"], dtype=object),
        np.array([True, False], dtype=object),
    ],
)
def test_object_arrays_are_converted(good):
    assert monitor(ENNIS, good).cycles == 2
