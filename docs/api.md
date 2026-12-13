# API guide

## Inputs and protocol

To install the library alone from a built wheel, run `python -m build`, then `python -m pip install dist/seqnof1-0.1.0-py3-none-any.whl`.

All public names are exported from `seqnof1`. Frozen dataclasses represent designs and results. Use `dataclasses.replace` for sensitivity analyses, and a new `Monitor` for any changed design.

| Argument of `TrialDesign` | Meaning |
|---|---|
| `sigma` | Positive per-occasion residual SD. The paired SD is `sqrt(2) * sigma`. |
| `superiority` | Positive minimum clinically meaningful advantage Δ in outcome units. |
| `equivalence` | Positive Δ₀ at most Δ. Omitting it uses Δ, as in both worked examples. |
| `max_cycles` | Integer 1 to 512. The final analysis always occurs here if still active. |
| `looks` | Strictly increasing tuple of cycle counts ending at the maximum. Default 2 through maximum, or (1,) for one cycle. Use `(max_cycles,)` for a fixed design. |
| `alpha` | Nominal budget in [10⁻⁸, 0.5). Default 0.05. |
| `two_sided` | False gives alpha to each direction, following the article. True gives half to each direction. |
| `gamma` | Futility threshold in [0, 1). Zero disables the rule. A nonzero value can materially reduce power. |
| `future_effect` | Fixed mean B−A assumed for each remaining cycle for futility. Default zero. |

`schedule` and `critical_values` align by position. `half_width(k)` accepts a scheduled cycle count. `margin` resolves the equivalence margin. `equivalence_looks` lists cycles where equivalence is possible. Input limits avoid extreme float64 scales and uncontrolled numerical work. Extreme ratios of effect to noise may still lose precision.

`randomize_cycles(n, seed=...)` returns a reproducible, independent AB/BA allocation for each cycle using PCG64. A predictable seed is unsuitable as allocation concealment. `paired_differences(outcomes, order)` expects two numeric occasions per row and one corresponding AB or BA label and returns a 1-D vector of B−A differences, one per cycle. It matches by position. Confirm alignment before conversion. When you already have paired differences, pass them straight to `monitor` or `Monitor.add`.

## Monitoring and history

`seqnof1.monitor` is this function, not the module. Import classes from the module with `from seqnof1.monitor import Monitor`.

`monitor(design, differences)` replays one chronological stream of paired differences and returns a `TrialResult`. It is a pure function of its arguments. `differences` is a 1-D sequence of real, finite numbers (lists, tuples, NumPy arrays and pandas Series all work). Boolean, string, datetime and complex arrays, lists of `Decimal`, `Fraction` or integers of 2**64 and more, pandas `string` and nullable `boolean` Series, masked values, NaN, infinities, empty input, 2-D input and magnitudes above 1e140 raise `ValueError`. An object ndarray or object Series is converted to float64 first, so numbers, numeric strings and booleans inside it are accepted. Every supplied value is validated, including post-stop values.

`Monitor(design)` does the same incrementally. `add(values)` appends a scalar or a 1-D chunk and returns `None`. A call that raises leaves the monitor unchanged. `.result` is the current `TrialResult`, `.seen` counts the values received (including ignored ones after a stop) and `.record()` returns the audit record. Before any data the result has zero cycles, estimate `0.0` and decision `continue`. Copying and pickling a monitor work, and the result of any chunking equals `monitor(design, all_values)`. One monitor is one trial. Run several trials with several monitors.

A `TrialResult` has `cycles`, the number used before and including the stop, `ignored`, the count of later values, `estimate`, which includes all currently used differences, and `next_look`, which is absent after stopping. `history` contains a `Look` for each scheduled analysis reached. Its bounds describe data through that look. Between scheduled looks the running estimate can change while the decision stays pending. Conditional probabilities, when computed, have order A, equivalence, B.

| Decision value | Interpretation |
|---|---|
| `continue` | Still active, including before the first analysis |
| `A` | Upper limit at or below −Δ |
| `B` | Lower limit at or above Δ |
| `equivalent` | Both limits strictly inside (−Δ₀, Δ₀) |
| `futility` | All three final-look probabilities below gamma at a nonfinal look, after checking the scientific decisions |
| `inconclusive` | Reached the final analysis without a scientific decision |

Decisions are absorbing. The design of a monitor cannot change. Start a new `Monitor` for another protocol. The monitor does not track cycle identifiers, impute missing values, estimate unknown variance or synchronize concurrent writers. Use one writer per monitor.

`record()` returns a JSON-ready dictionary with the keys `schema` (`"seqnof1/1"`), `versions` (seqnof1, numpy, scipy), `design`, `schedule`, `critical_values`, `seen` and `result`. The digest starts with 32 zero bytes. Each included value updates it as SHA-256(previous bytes concatenated with the big-endian binary64 observation). Ignored values are excluded. The digest is useful for replay comparisons. It provides neither authentication nor de-identification. Keep original data, order and protocol separately, and protect the snapshot as trial data. Only load trusted pickle files.

## Planning

`paper_cycles` returns separate approximate superiority and equivalence counts, with their maximum as `joint`. `plan_cycles` exhaustively checks designs with every look from cycle two onward through `limit`, default 100 and maximum 512. It returns a `CyclePlan` with the first qualifying design and achieved powers. Each requested power must be at least 0.5 and below 1. The signed alternative must lie beyond a superiority margin. Custom schedules can be assessed directly with `operating_characteristics`.

`operating_characteristics(design, tau=...)` and `simulate(design, tau=..., repetitions=..., seed=..., psi=0, true_sigma=None)` return `Performance`. Fields `a`, `equivalent`, `b`, `futility` and `inconclusive` are unconditional probabilities. `conclusive` sums the first three. `stop_probabilities` follows the schedule. `expected_cycles` includes incomplete decisions. `mcse(Decision.B)` gives a plug-in standard error in simulations only. A zero empirical count carries uncertainty even when this plug-in estimate is zero.

Simulation draws a single latent effect with SD `psi` per person. `true_sigma` changes the data-generating noise only. Use separate seeds for independent simulations. The integrations assume a fixed individual effect. Simulation supports the article's normal spread within each latent class.

## Population analysis

The tuple order is always **A, equivalence, B**. `conditional_proportions` implements the latent-class conversion given three probabilities of obtaining any conclusive result. `population_rates(prevalence, by_class)` takes three `Performance` objects. It returns overall selection probability `conclusive`, selected true class weights `latent` and observed decision weights `declared`. `rate(target)` uses the latter. Targets are `A`, `equivalent`, `B` or `different`, the union of A and B superiority. `worst_case_null(max_prevalence, by_class, target=...)` returns the largest conditional declaration probability, an attaining mixture and the corresponding conclusive probability.

`PopulationDesign(null=..., alternative=..., target="B", alpha=.05, power=.8, conclusive_rate=None, limit=100_000)` assumes independent identically distributed conclusive trials in prespecified order. The conditional null must be below the alternative. The search limit is a maximum conclusive count, with an implementation ceiling of ten million. Construction is a synchronous exhaustive search: when the target power is unattainable it examines every count up to `limit` before raising `ValueError`, which took about a second at 100,000 and about ten seconds at 1,000,000 on a developer machine (machine-dependent), so keep `limit` near the plausible size. The smallest count is `m_star`. Reject once the observed count is at least `critical_successes`, which equals `w + 1`. `size` and `achieved_power` refer to this binomial design.

Supply `conclusive_rate` under the alternative to use `mean_accrual_ceiling`, `enrollment_for(assurance)` or `power_at_cap(participants)`. The last quantity includes early success and treats all paths without rejection by the cap as non-rejections for power accounting.

`monitor(records)` is a pure replay of an ordered iterable of unique string IDs and terminal decisions. Submit the full observed prefix each time. It consumes only through the first irreversible decision. A pending participant raises an error. Futility and inconclusive results count in `participants` and `excluded`, outside the conclusive denominator. `no_rejection` means the success count is unreachable. A `continue` result when a hard enrollment cap has been exhausted is an incomplete design. Record it separately from a finding of equivalence.

## Python quick start

If you already have period means, supply each pair in chronological order. The order codes tell the package which week is B. Use `sigma = paired_sd / sqrt(2)` because the API parameter is the SD of one period's outcome under the model.

```python
from math import sqrt

from seqnof1 import Monitor, monitor, paired_differences, plan_cycles

plan = plan_cycles(
    sigma=8 / sqrt(2),
    superiority=10,
    equivalence=10,
    tau=20,
    power=0.80,
    equivalence_power=None,
    two_sided=True,
)
design = plan.design
print(design.max_cycles, design.schedule)  # 6 (2, 3, 4, 5, 6)

X = paired_differences(
    [[82, 70], [72, 80], [69, 85], [84, 74], [65, 79], [71, 83]],
    ["BA", "AB", "AB", "BA", "AB", "AB"],
)
live = Monitor(design)
live.add(X[:2])
print(live.result.decision)  # continue
live.add(X[2:])  # only the four new cycles
r = live.result
assert r == monitor(design, X)
print(r.decision, r.estimate)  # inconclusive 12.0
print(round(r.history[-1].lower, 2), round(r.history[-1].upper, 2))  # 5.32 18.68
```

The analysis assumes independent Gaussian cycle differences with a stable effect and known variance. Averaging nights does not guarantee independence. Serial correlation across cycles, residual effects or uncertainty in an external SD can change error rates. The [simulation API](#planning) lets you vary the true noise level with `true_sigma`. To require 80% power for both superiority and equivalence, pass `equivalence_power=0.8` to `plan_cycles`.

### Input rules

- `sigma` is the known SD of one occasion. If a suitable external source reports the SD of paired differences, divide it by √2. Uncertainty in an externally estimated SD is outside the calibration.
- Outcomes should increase with benefit. Negate the differences once if lower outcomes are better. Use the same orientation for the design effects.
- One stream is one trial: a 1-D sequence with one difference per complete cycle in chronological order. Keep subject identifiers and timestamps outside the numbers.
- `monitor` replays a whole stream. `Monitor.add` appends new values. No decisions are taken between scheduled looks. Repeating a previously supplied value counts it twice. Enforce unique cycle IDs upstream.
- The monitor uses a directional alpha of 0.05 by default. Set `two_sided=True` to split alpha across both tails. Multiple endpoints or people require a separate multiplicity strategy.
- The implementation assumes independent Gaussian paired differences, constant person-specific effect, no period effect and known constant variance. Serial correlation, carryover, differential missingness or estimating the variance during the trial can change the error rates materially.

### Errors

Invalid values raise `ValueError` with a message that names the problem. Examples: `paper_cycles` needing more than 512 cycles to calibrate, `half_width(k)` for a `k` that is not a scheduled look, `Performance.probability(Decision.CONTINUE)` (only terminal outcomes have a probability), and `looks` that is not a sequence of cycle counts. A `design` that is not a `TrialDesign` raises `TypeError`. Failed validation in `Monitor.add` leaves the previous state intact.

### Replay the seven-cycle example from the paper

```python
from seqnof1 import TrialDesign, monitor, paired_differences

design = TrialDesign(sigma=3.54, superiority=2.1, max_cycles=7)
# Illustrative chronological outcomes with B-A differences 10, 9.5 and 4.5.
X = paired_differences([[40, 50], [49.5, 40], [40, 44.5]], ["AB", "BA", "AB"])
r = monitor(design, X)
print(r.decision, r.estimate, r.next_look)  # continue 8.0 4
print(r.history[-1].lower, r.history[-1].upper)  # about -0.051 and 16.051
print(design.equivalence_looks)  # ()
```

The mean favors B. The adjusted interval still includes the superiority margin of 2.1. No look in this design has a narrow enough interval to declare equivalence. Look at `equivalence_looks` before collecting data.

### Monitor incrementally

Continue from `design`, `r` and `X` of the replay above.

```python
import json

from seqnof1 import Monitor

live = Monitor(design)
for chunk in (X[:1], X[1:]):
    live.add(chunk)
assert live.result == r and live.seen == 3
snapshot = json.dumps(live.record(), allow_nan=False, indent=2)
```

Preserve row order and physical outcome units. Random shuffling, outcome-driven normalization or tuning a stopping rule on the same trial invalidate the design.

### Reproduce the paper's sample sizes

Uses `design` from the replay above.

```python
from seqnof1 import operating_characteristics, paper_cycles, plan_cycles, simulate

print(paper_cycles(sigma=3.54, superiority=2.1, tau=6.9))  # 7 and 52
plan = plan_cycles(sigma=3.54, superiority=2.1, tau=6.9)
print(plan.design.max_cycles, plan.equivalence_power)  # 52, about 0.8005
print(operating_characteristics(design, tau=6.9).b)  # about 0.79926
print(simulate(design, tau=6.9, repetitions=100_000, seed=33).b)
```

`paper_cycles` implements the authors' approximate sizing algorithm. `plan_cycles` integrates the first-stopping distribution over all scheduled analyses, including any futility rule. Set `equivalence_power=None` to require only superiority power. At the first study's parameters this stricter 80% superiority check needs eight cycles. The paper's seven-cycle approximation falls short by 0.074 percentage points.

### Test one population endpoint

This is a separate analysis for a group of people. A single person's weeks cannot substitute for independent participants.

```python
from seqnof1 import (
    PopulationDesign,
    TrialDesign,
    operating_characteristics,
    population_rates,
    worst_case_null,
)

trial = TrialDesign(sigma=4.2, superiority=11.1, max_cycles=10)
laws = [operating_characteristics(trial, tau=t) for t in (-15.89, 0, 15.89)]
# H0 places at most one third of people in the true B class.
h0 = worst_case_null(1 / 3, laws, target="B")
ha = population_rates((0, 0.3, 0.7), laws)
test = PopulationDesign(
    null=h0.rate, alternative=ha.rate("B"), target="B", conclusive_rate=ha.conclusive
)
print(test.m_star, test.critical_successes, test.enrollment_for(0.95))  # 16 9 22
print(test.monitor([("p01", "B"), ("p02", "inconclusive"), ("p03", "equivalent")]))
```

The exact test counts **recorded declarations among conclusive trials**. Class-specific operating characteristics connect these records to assumptions about the underlying population. The bound covers variation in the mixture weights with those class-specific probabilities fixed. Estimated class probabilities need sensitivity analysis. The event, order and handling of incomplete trials must be prespecified.
