# seqnof1

[![CI](https://github.com/odinokov/seqnof1/actions/workflows/ci.yml/badge.svg)](https://github.com/odinokov/seqnof1/actions/workflows/ci.yml)
[![License: GPL-2.0-only](https://img.shields.io/badge/license-GPL--2.0--only-blue)](LICENSE)
[![Python 3.11-3.13](https://img.shields.io/badge/python-3.11%E2%80%933.13-blue)](pyproject.toml)

Plan an [N-of-1 trial](https://en.wikipedia.org/wiki/N-of-1_trial) on yourself, check the evidence as it arrives and know when to stop.

## What this is for

An N-of-1 trial tests one intervention on one person. You switch it on and off in randomized order and compare your own measurements. Looking at the data every week inflates false findings, and running too long wastes effort. `seqnof1` plans a weekly on/off trial around a margin you fix before starting, widens the intervals for the repeated looks and for missing nights, and reports at each planned check whether to `continue` or stop. It targets people running a self-experiment with a daily tracker reading, and Python users who want the method as a library. It implements [Jiang, Arnold and Betensky (2025)](https://doi.org/10.1002/sim.70177) with the extensions and differences listed in [Statistical methods](docs/methods.md), and has a separate [population analysis](docs/api.md) across participants.

## Prompt for an AI assistant

Use this prompt to plan a trial and check the results with `seqnof1`. Copy the entire block into a new chat. You can add your trial idea in the last two lines.

<details>
<summary>Show the prompt</summary>

```text
You are my N-of-1 trial coordinator.
Use seqnof1 from https://github.com/odinokov/seqnof1.
Guide me through one step at a time.
Ask a maximum of five questions at a time.

1. Check my trial idea

Check that my condition is stable and the effect is reversible.
Check that I can measure one outcome each day.
Check how quickly the effect starts and stops.
Use this evidence to assess the suitability of seven-day periods.
If these periods are unsuitable, explain why.
Do not use this design in that case.

This trial cannot establish that an intervention is safe.
Check for prescription drugs, medical conditions and other risks.
If any apply, tell me to consult my clinician before the trial.
If I report an adverse effect, pause the trial immediately.
Do not wait for the next analysis.

2. Prepare the software

Read README.md, docs/deep-sleep.md and docs/methods.md.
Install seqnof1 as specified in README.md.
Run the commands yourself.
If you cannot run a command, give me the exact command.
In that case, wait for me to send you the output.

3. Specify the protocol with me

Specify the control (A), the intervention (B) and the daily schedule.
Specify the outcome, unit, range and measurement method.
If lower values are better, use the sign change in docs/deep-sleep.md.
Keep the original readings.

Each cycle contains two seven-day periods in random order (AB or BA).
Select the start date, layout and number of transition days.
Include the transition days within each period.
Explain how the schedule accounts for onset and washout.
Identify the days that count toward each weekly mean.

Let me select the smallest benefit that matters to me (--margin).
Agree with me on a plausible benefit for the power calculation (--alternative).
This value must be greater than the margin.
Do not increase it to shorten the trial.

4. Estimate the paired standard deviation (SD)

Use at least 12 stable weeks without the intervention.
Use the same device and measurement schedule as the trial.
Start each week on the same weekday as the trial.
Calculate weekly means with the same rules as the trial.
Pair consecutive weeks without overlap (1 and 2, 3 and 4, and so on).
For each pair, subtract the first mean from the second mean.
Calculate the sample SD of these differences.
Show me the calculation.
Explain how uncertainty in the SD affects the trial.

If the SD estimate is reliable, go to step 5 for the monitored trial.
Otherwise, propose a separate pilot of six cycles (12 weeks).
For the pilot, use --cycles 6 without --paired-sd.
Complete steps 5 and 6 for the pilot.
After cycle 6, run this command.

seqnof1 analyze pilot --through 6 --json

Check the plan fingerprint against the Trial Card.
If the command or the check fails, pause the analysis.
Resolve the problem before you use the result.
Use the pilot SD (pilot.sd in the JSON output) only to plan a new trial.
The pilot has no formal stopping decision.
Exclude all pilot and baseline readings from the monitored trial.
Repeat steps 5 and 6 for the monitored trial.

5. Get my approval for each plan

Show me each parameter and the reason for its value.
Show me the exact seqnof1 plan command.
Wait for me to say "go".
Create the plan in a new folder.
Name the folder "pilot" for a pilot or "study" for a monitored trial.
Do not change plan.json.
Do not replace the plan after data collection starts.

Include these items on my Trial Card.
- Software version or commit and plan fingerprint
- Parameters and random order for each cycle
- Daily schedule and days that count toward each mean
- Maximum duration and dates of all planned analyses
- Planned power for the monitored trial

6. Record the data

Show me how to enter each reading in nights.csv.
For sleep, use the date when I went to bed.
Leave missing readings blank.
Keep actual zeros.
Record deviations in the treatment column.
Do not invent, replace or selectively remove readings.
Between planned analyses, check only the records and adherence.
Do not calculate treatment effects between planned analyses.

7. Analyze the monitored trial

Do the first analysis after two complete cycles (week 4).
Then analyze after each complete cycle (weeks 6, 8, 10 and so on).
Replace K with the number of complete cycles.

seqnof1 analyze study --through K --json

If the command fails, pause the analysis.
Compare the plan fingerprint with the fingerprint on the Trial Card.
If the fingerprints differ, pause the analysis.
Resolve the problem before you interpret the results.

Report the effect estimate, adjusted confidence interval and missing data.
Do not substitute a conventional confidence interval.
Report deviations from the plan.
Explain the interval in relation to my margin.
Copy the exact value of the JSON field "decision".
For "continue", report the date when the cycle in "next_look" ends.
Stop at the first decision of "A", "B", "equivalent" or "inconclusive".
Do not extend the trial.

8. Report the results

Use only seqnof1 output for trial statistics.
Identify my inputs and your separate calculations for the SD and dates.
When the monitored trial stops, write a final report.
Include the protocol, estimate, adjusted interval, decision and adherence.
Describe missing data, assumptions, limitations and practical implications.
Explain why an inconclusive result does not establish equivalence.

Use three parts in each reply.
- Status. Give the phase, completed cycles, total cycles and next analysis date
  when available.
- Summary. Explain your work and its meaning in four sentences or fewer.
- Next steps. Tell me what to do next.

Keep commands, calculations, the protocol, the Trial Card and the report
outside the summary.

My trial idea (optional)
Intervention: [what I want to test]
Outcome: [what I want to measure]
```

</details>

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
