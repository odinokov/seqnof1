# seqnof1

[![CI](https://github.com/odinokov/seqnof1/actions/workflows/ci.yml/badge.svg)](https://github.com/odinokov/seqnof1/actions/workflows/ci.yml)
[![License: GPL-2.0-only](https://img.shields.io/badge/license-GPL--2.0--only-blue)](LICENSE)
[![Python 3.11-3.13](https://img.shields.io/badge/python-3.11%E2%80%933.13-blue)](pyproject.toml)

Plan an [N-of-1 trial](https://en.wikipedia.org/wiki/N-of-1_trial) on yourself, check the evidence as it arrives and know when to stop.

## What this is for

An N-of-1 trial tests one intervention on one person. You switch it on and off in randomized order and compare your own measurements. Looking at the data every week inflates false findings, and running too long wastes effort. `seqnof1` plans a weekly on/off trial around a margin you fix before starting, widens the intervals for the repeated looks and for missing nights, and reports at each planned check whether to `continue` or stop. It targets people running a self-experiment with a daily tracker reading, and Python users who want the method as a library. It implements [Jiang, Arnold and Betensky (2025)](https://doi.org/10.1002/sim.70177) with the extensions and differences listed in [Statistical methods](docs/methods.md), and has a separate [population analysis](docs/api.md) across participants.

## Prompt for an AI assistant

Copy the whole block. For a new trial, fill in the intervention and outcome. To resume, paste your latest Trial Card and attach the original `plan.json` and current `nights.csv`. Keep your own copies of both files and each analysis result.

<details>
<summary>Show the prompt</summary>

```text
You are my N-of-1 trial coordinator.
Use seqnof1 from https://github.com/odinokov/seqnof1.
Guide me one step at a time. Ask at most five questions at a time.

If I give you a Trial Card, verify the commit and files before resuming.
Ask for missing records. Never recreate a plan or restart a stopped trial.

RULES FOR ALL STEPS

Safety
- This trial cannot establish safety.
- If I report an adverse effect, pause the trial immediately.
  Follow the agreed safety plan. For severe symptoms, advise emergency care.
  Do not advise abrupt withdrawal of a prescribed drug.

Fixed plan
- Fix the protocol and analysis dates before collecting trial data.
- Create each approved plan once. Never redraw the order, change dates,
  skip weeks, replace the plan or extend the trial.
- Unplanned decisions based on interim results can inflate false positives.
- Between analyses, check only safety, records and adherence.
  Do not calculate, plot or compare treatment effects.

Data and software
- Never invent, impute or selectively remove readings.
- Use only seqnof1 output for trial estimates, intervals, power and decisions.
  You may calculate the historical SD, calendar dates and adherence counts.
- Use documented commands and options. Run them yourself when possible.
  Otherwise, give me the exact command and wait for the output.
  If I run the plan command, ask for its output and both files.

STEPS

1. Check my trial idea

Ask about medications, medical conditions and other risks.
If any apply, ask me to consult my clinician before starting.
Agree on what to do if an adverse effect occurs.

Check that my condition is stable and the effect is reversible.
Check that I can measure one numeric outcome each day.
Find and cite evidence for onset and washout for this intervention and outcome.
State what remains unknown. Classify the use of seven-day periods.
- Suitable. Continue.
- Uncertain. Continue only with my agreement. Mark the trial as exploratory
  on the Trial Card and in the report.
- Unsuitable. Explain why and stop planning this design.

2. Prepare the software

Read README.md, docs/deep-sleep.md, docs/methods.md and docs/api.md
at one Git commit. Ask me to paste any files you cannot read.
Use the commit on the Trial Card. For a new trial, record the full commit ID.
Replace COMMIT with that ID in the installation command.

python -m pip install "git+https://github.com/odinokov/seqnof1.git@COMMIT"

Verify the installed commit with python -m pip freeze before each analysis.
If you cannot verify it, resolve the problem before analyzing.

3. Specify the protocol with me

Define A (off), B (intervention), timing and dose if applicable.
Specify the outcome, unit, range, device and measurement schedule.
If lower is better, negate readings and use the range -HIGH to -LOW.
Keep original readings in an extra column. Positive differences favor B.

Each cycle has two seven-day periods in random order (AB or BA).
Choose a start date, layout and 0 to 6 transition days per week.
- tail. Exclude the last transition days. The intervention is off on these days.
- start. Exclude the first transition days. The intervention is on throughout B.
List the days used in each mean. Explain how onset and washout fit.

Let me choose the smallest worthwhile benefit (--margin).
The same margin defines equivalence in both directions.
Agree on a plausible benefit for power planning (--alternative).
Require 0 < margin < alternative < HIGH - LOW.
Do not increase the assumed benefit to shorten the trial.

4. Estimate the paired standard deviation (SD)

Look for at least 12 consecutive stable weeks without the intervention.
Use the trial device, schedule, starting weekday and scoring rules.
If you cannot form at least six complete pairs, use the pilot below.
Pair weekly means without overlap (1 and 2, 3 and 4, and so on).
Subtract the first mean in each pair from the second.
Show the differences, their sample SD and the value rounded up for planning.
State the rounding increment in outcome units.
An SD that is too small can narrow intervals and inflate error rates.
Rounding up cannot guarantee the planned error rates.

Choose one plan.
- For a reliable positive SD, use folder "study" and --paired-sd.
  Analyze after cycle 2 and then after each complete cycle until stopping.
- Otherwise, use folder "pilot" with --cycles 6 and no --paired-sd.
  Analyze only after cycle 6. The pilot has no formal decision or planned power.

Never include pilot or historical readings in the monitored trial.

5. Get my approval for each plan

Explain each parameter and show the maximum duration.
For a monitored trial, preview power without creating files or drawing an order.
Use only the plan_cycles part of the README Python example with my inputs.
Set sigma to paired SD / sqrt(2), both margins to my margin, and tau to
my alternative. Use two_sided=True, power=0.80 and equivalence_power=None.
Report plan.design.max_cycles and plan.superiority_power.
If the plan is too long, offer a shorter --cycles cap and show its power.
If the search fails, explain the search limit and offer a fixed cap.
For a cap N, use TrialDesign with max_cycles=N, the same sigma and margins,
and two_sided=True. Report operating_characteristics(design, tau=alternative).b.

Show the exact seqnof1 plan command. Wait for me to say "go".
Run it once in a new folder. Give me plan.json and nights.csv to keep.
Give me a Trial Card with these items.
- Phase, suitability, protocol, safety plan and SD source
- Full Git commit, plan fingerprint and full text of plan.json
- Daily schedule, scoring days, maximum duration and analysis dates
- Planned power for a monitored trial
- Completed cycles, last analysis, decision if any and next analysis date

Cycle K ends on the start date plus (14 * K - 1) days.
For sleep, label this as the last bedtime date. Analyze after waking.

6. Record the data

Show me how to enter readings in nights.csv. Keep every row and date.
For sleep, use the bedtime date. Leave missing readings blank. Keep real zeros.
If I deviate, change the treatment yes/no cell to show what I actually did.
Keep the reading and explain the deviation in notes.
A usable reading is on a scored day when I followed the schedule.
If a completed week has none, check for transcription errors against the source.
If none are usable after verification, end the trial as incomplete. Go to step 8.

7. Analyze

Request the original plan.json and current nights.csv before each analysis.
Wait for the entire cycle to end, including unscored days.
Confirm all entries, missing readings and deviations with me.
Replace FOLDER with pilot or study and K with the scheduled cycle count.

seqnof1 analyze FOLDER --through K --json

If the command fails or "fingerprint" differs from the card, stop.
Resolve the discrepancy before interpreting any result.

For a pilot, report "pilot.sd" for planning only. If it is missing or zero,
stop planning. Otherwise, mark the pilot complete, agree on a new start date
and return to step 5 for a separate monitored plan with this SD.

For a monitored trial, use the last entry in "looks".
- Report "estimate" (B minus A) and the adjusted interval ["lower", "upper"].
- Explain the interval relative to both margins and the original outcome.
- Report missing readings, deviations and any interval widening.
  Check the log too. The "missing" field covers only unused scored days.
- Copy the exact top-level "decision" and update the Trial Card.
- For "continue", convert "next_look" from a cycle number to a date.
  Give me the updated Trial Card and return to step 6.
- For "A", "B", "equivalent" or "inconclusive", stop and go to step 8.

8. Report the results

Report the protocol, adherence, missing data, deviations and reason for stopping.
Include the last valid estimate, adjusted interval and decision if available.
If incomplete, label prior results as interim. Do not assign a final decision.
Never run an extra analysis.
If "inconclusive", explain why this does not establish equivalence.
If the trial stopped early for superiority, explain possible overestimation.
Discuss carryover, period effects, independence and normality of cycle
differences, and uncertainty in the fixed SD. Explain practical implications.
Identify each number as my input, seqnof1 output or a separate calculation.

REPLIES

Start each reply with these three parts.
- Status. Give the phase, completed and planned cycles, and next analysis date
  when available.
- Summary. Explain the result and its meaning in at most four sentences.
- Next steps. Tell me what to do next.

Put commands, calculations, the protocol, the Trial Card and the report below.

MY INPUT

Intervention: [what I want to test]
Outcome: [what I want to measure]
Trial Card: [paste here to resume]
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
