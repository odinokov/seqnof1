# seqnof1

[![CI](https://github.com/odinokov/seqnof1/actions/workflows/ci.yml/badge.svg)](https://github.com/odinokov/seqnof1/actions/workflows/ci.yml)
[![License: GPL-2.0-only](https://img.shields.io/badge/license-GPL--2.0--only-blue)](LICENSE)
[![Python 3.11-3.13](https://img.shields.io/badge/python-3.11%E2%80%933.13-blue)](pyproject.toml)

Plan an [N-of-1 trial](https://en.wikipedia.org/wiki/N-of-1_trial) on yourself, check the evidence as it arrives and know when to stop.

## What this is for

An N-of-1 trial tests one intervention on one person. You switch it on and off in randomized order and compare your own measurements. Looking at the data every week inflates false findings, and running too long wastes effort. `seqnof1` plans a weekly on/off trial around a margin you fix before starting, widens the intervals for the repeated looks and for missing nights, and reports at each planned check whether to `continue` or stop. It targets people running a self-experiment with a daily tracker reading, and Python users who want the method as a library. It implements [Jiang, Arnold and Betensky (2025)](https://doi.org/10.1002/sim.70177) with the extensions and differences listed in [Statistical methods](docs/methods.md), and has a separate [population analysis](docs/api.md) across participants.

## Install and demo

Python 3.11 or later. The package is not on PyPI.

```bash
python -m pip install "git+https://github.com/odinokov/seqnof1.git"   # source checkout: pip install .
seqnof1 demo
```

The demo replays a synthetic 84-night log (does magnesium add at least 10 minutes of deep sleep per night?) and writes no files. A pair, also called a cycle, is one on-week and one off-week in random order. The first analysis comes after pair 2, then after every further pair. Each row below is one pair, B (magnesium) minus A (off):

```text
Cycle  Order   Off A    On B    B - A  (min/night)
    1     BA    70.0    82.0    +12.0
    2     AB    72.0    80.0     +8.0
    3     AB    69.0    85.0    +16.0
    4     BA    74.0    84.0    +10.0
    5     AB    65.0    79.0    +14.0
    6     AB    71.0    83.0    +12.0
Week 12: +12.00 min/night, adjusted interval [+4.53, +19.47] | inconclusive
```

"Adjusted interval" is the confidence interval widened for the repeated looks and for missing nights. Here the lower end (+4.53) is below the +10 margin and the last planned check has passed, so the trial ends `inconclusive`. [docs/deep-sleep.md](docs/deep-sleep.md) shows weeks 4, 8 and 12.

## Decisions

| Decision | Rule |
|---|---|
| `B` | Lower limit at or above the margin: the intervention meets the benefit criterion. |
| `A` | Upper limit at or below minus the margin: the off weeks meet it. |
| `equivalent` | The whole interval lies strictly inside minus to plus the margin. |
| `continue` | Unresolved, and a planned check remains. |
| `inconclusive` | The final check resolved nothing. Do not extend the trial after seeing this. |

The short washout (the nights excluded after each switch) is an unverified assumption. Treat weekly periods as exploratory if onset and offset are uncertain ([evidence](docs/deep-sleep.md#1-define-one-cycle)).

## Run your own trial

Workflow: `plan`, log readings in `nights.csv`, then `analyze <folder> --through N`.

```bash
seqnof1 plan study --start 2027-01-04 --layout tail --transition 2 --paired-sd 8 --margin 10 --alternative 20 \
  --treatment magnesium --outcome deep_sleep_min --unit min --range 0 1440
```

`plan` prints the length, power and a plan fingerprint (note it; `analyze` prints it again), writes `plan.json` and `nights.csv` and refuses an existing folder. The order and fingerprint differ per run. `--start` is night 1 of week 1 and can be any weekday. `--layout tail` is the default: with `--transition 2`, nights 1-5 of each week are scored and the last two are an unscored washout (an assumption).

### Parameters

- `--margin`: the smallest gain worth having. You choose it.
- `--paired-sd`: SD of the on-minus-off weekly difference across pairs. A larger true SD raises the error rates above the planned ones.
- `--alternative`: the gain assumed for planning. The plan has power of at least 80% for a gain that large; do not raise it to shorten the plan.

| Assumed paired SD | Assumed true gain | Maximum cycles | Maximum weeks | Power to establish ≥10 min |
|---:|---:|---:|---:|---:|
| 8 min | 20 min | 6 | 12 | 85.6% |
| 10 min | 20 min | 9 | 18 | 83.9% |
| 8 min | 15 min | 22 | 44 | 81.7% |

Model calculations for a margin of 10 minutes. A smaller gap between `--alternative` and the margin needs more cycles, and so does a larger paired SD. To estimate the paired SD from tracker history, follow the [recipe](docs/deep-sleep.md#estimate-the-paired-sd-from-your-tracker-history).

Without a reliable estimate, run a [descriptive pilot](docs/deep-sleep.md#descriptive-pilot): `plan` without `--paired-sd` and with `--cycles 6` (12 weeks, no stopping decision). Then `seqnof1 analyze pilot --through 6` reports the paired SD for planning a new trial.

### Log and analyze

Enter each reading on the row of its day; for sleep, that is the bedtime date.

```text
date,condition,magnesium,deep_sleep_min,notes
2027-01-04,A,no,68,
2027-01-05,A,no,,tracker not worn
2027-01-09,A,no,,washout
```

- The yes/no column (`magnesium`) is the schedule. To record a deviation, edit that night's yes/no cell; the analysis then leaves the night out and lists it. The `notes` column is not read, and washout rows are unscored.
- The file is comma-separated with a decimal point and `YYYY-MM-DD` dates. A semicolon-separated file produces a misleading error: "The CSV needs the columns date, magnesium and deep_sleep_min".

```bash
seqnof1 analyze study --through 2   # end of week 4; add --json for JSON output
```

Output with the demo readings:

```text
Week  4: +10.00 min/night, adjusted interval [-13.47, +33.47] | continue
Next analysis at the end of week 6.
```

Use `--through 3` at week 6 and so on, and stop at the first decision other than `continue`.

### Other outcomes

Set the labels with `--treatment` (yes/no column), `--outcome` (reading column), `--unit` and `--range LOW HIGH` (plausible readings; others are an error). Example, coffee and an evening mood score from 1 to 10 (18 weeks):

```bash
seqnof1 plan mood --start 2027-01-04 --transition 2 --paired-sd 1 --margin 1 --alternative 2 \
  --treatment coffee --outcome mood --unit points --range 1 10
```

Higher readings must mean better. For a lower-is-better reading (pain, blood pressure), enter negated readings and a negated range ([how](docs/deep-sleep.md#name-your-treatment-and-reading)).

## Use it from Python

```python
from math import sqrt
from seqnof1 import Monitor, paired_differences, plan_cycles

plan = plan_cycles(
    sigma=8 / sqrt(2),
    superiority=10,
    equivalence=10,
    tau=20,
    power=0.80,
    equivalence_power=None,
    two_sided=True,
)
print(plan.design.max_cycles, plan.design.schedule)  # 6 (2, 3, 4, 5, 6)
X = paired_differences(
    [[82, 70], [72, 80], [69, 85], [84, 74], [65, 79], [71, 83]],
    ["BA", "AB", "AB", "BA", "AB", "AB"],
)
live = Monitor(plan.design)
live.add(X)
print(live.result.decision, live.result.estimate)  # inconclusive 12.0
```

## Documentation

- [Sleep trial guide](docs/deep-sleep.md): plan, record and analyze your own trial
- [API guide](docs/api.md): inputs, monitoring, planning, population test
- [Statistical methods](docs/methods.md): model, assumptions, differences from the paper
- [Verification](docs/verification.md): checks, acceptance criteria, risks

## Scope, citation and license

Research software, not medical advice. No external statistical review, prospective validation or regulatory qualification is claimed. To cite it, use [CITATION.cff](CITATION.cff). License: GPL-2.0-only ([LICENSE](LICENSE)).
