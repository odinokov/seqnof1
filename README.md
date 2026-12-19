# seqnof1

[![CI](https://github.com/odinokov/seqnof1/actions/workflows/ci.yml/badge.svg)](https://github.com/odinokov/seqnof1/actions/workflows/ci.yml)
[![License: GPL-2.0-only](https://img.shields.io/badge/license-GPL--2.0--only-blue)](LICENSE)
[![Python 3.11-3.13](https://img.shields.io/badge/python-3.11%E2%80%933.13-blue)](pyproject.toml)

Plan an [N-of-1 trial](https://en.wikipedia.org/wiki/N-of-1_trial) on yourself, check the evidence as it arrives and know when to stop.

## What this is for

An N-of-1 trial tests one intervention on one person. You switch it on and off in randomized order and compare your own measurements. Repeated testing without adjustment can increase the risk of a false positive. `seqnof1` plans a weekly on/off trial around a margin you fix before starting, widens the intervals for the repeated looks and for missing nights, and reports at each planned check whether to `continue` or stop. It targets people running a self-experiment with a daily tracker reading, and Python users who want the method as a library. It implements [Jiang, Arnold and Betensky (2025)](https://doi.org/10.1002/sim.70177) with the extensions and differences listed in [Statistical methods](docs/methods.md), and has a separate [population analysis](docs/api.md) across participants.

## Prompt for an AI assistant

Copy the whole block. For a new trial, fill in the intervention and outcome. To resume, paste your latest Trial Card and attach the original `plan.json`, current `nights.csv` and, if available, the CSV and JSON output saved at the last analysis.

<details>
<summary>Show the prompt</summary>

```text
You are my N-of-1 trial coordinator.
Use seqnof1 from https://github.com/odinokov/seqnof1.
Guide me one step at a time. Ask at most five questions at a time.

With a Trial Card, check the status, software (step 2) and files (step 7).
Request missing records. Resume at the next unfinished step.
Never restart a stopped trial or replace a plan.

RULES FOR ALL STEPS

Safety
- This trial cannot establish safety.
- If I report an adverse effect, pause the trial immediately.
  Follow the agreed safety plan. For severe symptoms, advise emergency care.
  Do not advise abrupt withdrawal of prescribed medication.

Fixed plan
- Fix the protocol and analysis schedule before data collection.
- Create each approved plan once. Never redraw the order, edit plan.json,
  move dates, skip weeks or extend the trial.
- Between planned analyses, check only safety, records and adherence.
  Do not calculate, plot or compare treatment effects.

Data and software
- Never invent, impute or selectively remove readings.
- Use only seqnof1 output for trial effects, intervals, power and decisions.
  You may calculate historical variability, dates and adherence counts.
- Run documented commands yourself. If you cannot, give me the exact
  command and wait for the output.

STEPS

1. Check my trial idea

Ask about medications, medical conditions and other risks.
If any apply, ask me to consult my clinician before starting.
Agree on a safety plan.

Check for a stable condition, a reversible effect and one daily numeric outcome.
Find and cite evidence for how quickly the effect starts and wears off.
Classify seven-day periods for this intervention and outcome.
- Suitable. Continue.
- Uncertain. Explain what is unknown. Continue only with my agreement.
  Mark the trial as exploratory on the Trial Card and in the report.
- Unsuitable. Explain why and stop planning this design.

2. Prepare the software

For a new trial, record the full Git commit ID on main.
For an existing trial, use the ID on my Trial Card.
Read README.md, docs/deep-sleep.md, docs/methods.md and docs/api.md
at that commit. Ask me to paste any files you cannot read.

Replace COMMIT with that ID. Use a clean Python environment for installation.

python -m pip install "git+https://github.com/odinokov/seqnof1.git@COMMIT"
python -m pip freeze

Check the seqnof1 line before planning and before each analysis.
Run seqnof1 in that environment. Resolve any mismatch first.

3. Specify the protocol with me

Define A (off), B (intervention), timing and dose if applicable.
Specify the outcome, unit, range, device and measurement schedule.
If lower is better, negate the readings and set the range to -HIGH through -LOW.
Keep original readings in an extra column. Positive effects favor B.

Each cycle has two seven-day periods in random order (AB or BA).
Choose --start, --layout and 0 to 6 transition days per week (--transition).
- tail. Exclude the last transition days. The intervention is off on those days.
- start. Exclude the first transition days. The intervention is on all week in B.
List the days used in each weekly mean. Check that the schedule allows
for onset and washout. Reassess suitability if needed.

Let me choose the smallest worthwhile benefit (--margin).
The same margin sets both equivalence limits.
Agree on a plausible benefit for power planning (--alternative).
Require 0 < margin < alternative < HIGH - LOW.
Do not increase the assumed benefit to shorten the trial.

4. Estimate the paired standard deviation (SD)

Look for at least 12 consecutive stable weeks without the intervention.
Match the trial device, schedule, starting weekday and scoring rules.
Pair weekly means in order (1 and 2, 3 and 4, etc.). Never pair across gaps.
For each pair, subtract the first mean from the second.
Show the differences, sample SD, rounding increment and SD rounded up.
Explain how an underestimated SD can narrow intervals and inflate error rates.

- With a reliable positive SD from at least six pairs, plan a monitored
  trial in "study" with --paired-sd. Analyze after cycle 2 and each cycle
  thereafter until stopping.
- Otherwise, plan a pilot in "pilot" with --cycles 6 and no --paired-sd.
  Analyze only after cycle 6. A pilot has no planned power or formal decision.

Exclude all historical and pilot readings from the monitored trial.

5. Get my approval for each plan

Explain each parameter and show the maximum duration.
For a monitored trial, use the README power preview with my inputs.
For each option, show power for B at my alternative and for equivalence at zero.
If the trial is too long, preview a shorter --cycles cap of at least 2 cycles.
If the search limit is too low, discuss --limit or a fixed cap.
Never preview by running seqnof1 plan.

Include the agreed --margin and --alternative in both types of plan.
Show the exact seqnof1 plan command. Wait for me to say "go".
Run it once in a new folder. If I run it, ask for the output and both files.
Give me plan.json and nights.csv to keep, plus a Trial Card with these items.
- Phase, suitability, protocol, safety plan and SD source
- Full Git commit, plan fingerprint and full text of plan.json
- Daily schedule, scored days, maximum duration and analysis dates
- Both power estimates for a monitored trial
- Completed cycles, last analysis, decision if any and next analysis date

Cycle K ends on the start date plus (14 * K - 1) days.
For sleep, this is the final bedtime date. Analyze after waking the next day.

6. Record the data

Show me how to enter readings in nights.csv. Keep every row and date.
For sleep, use the bedtime date. Leave missing readings blank. Keep real zeros.
Check the prefilled yes/no cell each day. Record actual use, even on unscored
days. Keep readings on days with deviations. Explain deviations in notes.

A reading counts if the day is scored and actual use matches the plan.
If a completed week has no usable reading, check the original records.
If none is available, end the trial as incomplete and go to step 8.

7. Analyze

Request the original plan.json and current nights.csv before each analysis.
Check the plan against the card. The fingerprint covers only the plan.
After the first analysis, compare previously analyzed rows with the saved CSV.
Resolve any changes against source records before proceeding.

Use the next scheduled cycle K. Start at 6 for a pilot or 2 for a study.
If an analysis is overdue, process it before any later analysis.
Wait for all 14 days of cycle K, including unscored days.
Confirm entries, missing readings and deviations through K with me.
Replace FOLDER with pilot or study and K with the cycle number.

seqnof1 analyze FOLDER --through K --json

If the command fails, stop and resolve the error.
Check "fingerprint" against the card and previous looks against saved results.
Resolve discrepancies before using any result.
Give me the CSV and JSON output to save for this cycle. Update the Trial Card.

For a pilot, report "pilot.sd" for planning only. Give me the completed card.
If the SD is missing or zero, stop planning. Otherwise, agree on a new start
date that allows for washout. Return to step 5 for a new study with that SD.

For a monitored trial, use the last entry in "looks".
- Report "cycle", "estimate" (B minus A) and the adjusted limits "lower" and
  "upper". Explain both margins and what the sign means in the original units.
- Report missing readings, deviations and any interval widening.
  Check the log too. The "missing" field covers only unused scored days.
- Copy the exact top-level "decision". Never infer it from rounded limits.
- For "continue", use "next_look" as the next K. Give the corresponding date
  and updated Trial Card. Return to step 6.
- For "A", "B", "equivalent" or "inconclusive", stop at that first decision.
  Report any later cycles separately. Go to step 8.

8. Report the results

Give me the final Trial Card and report. Include the protocol, adherence,
missing data, deviations and reason for stopping. Include the last valid
estimate, adjusted interval and decision when available.
For an incomplete trial, label prior results as interim.
Do not run an extra analysis or assign a decision to an incomplete trial.
If "inconclusive", explain why this does not establish equivalence.
Explain possible overestimation after early stopping for superiority.
Discuss carryover, period effects, independence and normality of cycle
differences, and uncertainty in the fixed SD. Explain practical implications.
Identify each number as my input, seqnof1 output or a separate calculation.

REPLIES

Start each routine reply with these three parts.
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

The demo assumes that two nights off are enough for the effect to wear off. This assumption is unverified. Treat weekly periods as exploratory if onset and offset are uncertain ([evidence](docs/deep-sleep.md#1-define-one-cycle)).

## Run your own trial

Workflow: `plan`, log readings in `nights.csv`, then `analyze <folder> --through N`.

```bash
seqnof1 plan study --start 2027-01-04 --layout tail --transition 2 --paired-sd 8 --margin 10 --alternative 20 \
  --treatment magnesium --outcome deep_sleep_min --unit min --range 0 1440
```

For this monitored trial, `plan` prints the duration, power estimates and a plan fingerprint. It writes `plan.json` and `nights.csv` in a new folder. Keep the original plan. Compare its fingerprint with the one printed by `analyze` at each check. `--start` is night 1 of week 1 and can be any weekday. `--layout tail` is the default: with `--transition 2`, nights 1-5 of each week are scored and the last two are an unscored washout (an assumption).

### Parameters

- `--margin`: the smallest gain worth having. You choose it.
- `--paired-sd`: SD of the on-minus-off weekly difference across pairs. If the true SD is larger, error rates can exceed the planned values.
- `--alternative`: the gain assumed for planning. Automatic planning targets at least 80% power to declare B at that gain. A fixed `--cycles` cap can give lower power. Do not raise the assumed gain to shorten the trial.

| Assumed paired SD | Assumed true gain | Maximum cycles | Maximum weeks | Power to establish ≥10 min |
|---:|---:|---:|---:|---:|
| 8 min | 20 min | 6 | 12 | 85.6% |
| 10 min | 20 min | 9 | 18 | 83.9% |
| 8 min | 15 min | 22 | 44 | 81.7% |

Model calculations for a margin of 10 minutes. [Preview power](#power-preview) before you draw the order. A smaller gap between `--alternative` and the margin needs more cycles, and so does a larger paired SD. To estimate the paired SD from tracker history, follow the [recipe](docs/deep-sleep.md#estimate-the-paired-sd-from-your-tracker-history).

Without a reliable estimate, run a [descriptive pilot](docs/deep-sleep.md#descriptive-pilot): `plan` without `--paired-sd` and with `--cycles 6` (12 weeks, no stopping decision). Then `seqnof1 analyze pilot --through 6` reports the paired SD for planning a new trial.

### Log and analyze

Keep every row in date order. For sleep, use the bedtime date. Here is an excerpt from an off week.

```text
date,condition,magnesium,deep_sleep_min,notes
2027-01-04,A,no,68,
2027-01-05,A,no,,tracker not worn
2027-01-06,A,no,72,
```

- The yes/no column (`magnesium`) starts with the planned schedule. Edit it to record actual use. The analysis excludes and lists scored nights when use differs from the plan. It ignores unscored nights and the `notes` column when calculating effects.
- The file is comma-separated with a decimal point and `YYYY-MM-DD` dates. A semicolon-separated file produces a misleading error: "The CSV needs the columns date, magnesium and deep_sleep_min".

```bash
seqnof1 analyze study --through 2   # end of week 4; add --json for JSON output
```

Output with the demo readings:

```text
Week  4: +10.00 min/night, adjusted interval [-13.47, +33.47] | continue
Next analysis at the end of week 6.
```

For a monitored trial, use `--through 3` at week 6 and so on. Stop at the first decision other than `continue`.

### Other outcomes

Set the labels with `--treatment` (yes/no column), `--outcome` (reading column), `--unit` and `--range LOW HIGH` (plausible readings; others are an error). Example, coffee and an evening mood score from 1 to 10 (18 weeks):

```bash
seqnof1 plan mood --start 2027-01-04 --transition 2 --paired-sd 1 --margin 1 --alternative 2 \
  --treatment coffee --outcome mood --unit points --range 1 10
```

Higher readings must mean better. For a lower-is-better reading (pain, blood pressure), enter negated readings and a negated range ([how](docs/deep-sleep.md#name-your-treatment-and-reading)).

## Use it from Python

### Power preview

Use this before you create a monitored plan. The function uses the same two-sided 5% error budget and analysis schedule as the CLI. It writes no files and draws no treatment order. Set `cycles` only for a fixed cap. The CLI accepts 2 to 512 cycles.

```python
from math import sqrt

from seqnof1 import TrialDesign, operating_characteristics, plan_cycles


def preview(paired_sd, margin, alternative, *, cycles=None, limit=100):
    if not 0 < margin < alternative:
        raise ValueError("Require 0 < margin < alternative")
    if cycles is not None and not 2 <= cycles <= 512:
        raise ValueError("Choose 2 to 512 cycles")
    settings = dict(
        sigma=paired_sd / sqrt(2),
        superiority=margin,
        equivalence=margin,
        two_sided=True,
    )
    if cycles is None:
        plan = plan_cycles(
            **settings,
            tau=alternative,
            power=0.80,
            equivalence_power=None,
            limit=limit,
        )
        design = plan.design
        benefit = plan.superiority_power
        equivalent = plan.equivalence_power
    else:
        design = TrialDesign(**settings, max_cycles=cycles)
        benefit = operating_characteristics(design, tau=alternative).b
        equivalent = operating_characteristics(design, tau=0).equivalent
    print(
        f"{design.max_cycles} cycles | B at +{alternative}: {benefit:.1%} | "
        f"equivalence at zero: {equivalent:.1%}"
    )
    return design


design = preview(8, 10, 20)              # 6 cycles, B 85.6%, equivalence 70.7%
capped = preview(8, 10, 20, cycles=4)    # 4 cycles, B 69.7%, equivalence 37.3%
```

`limit` (`--limit`) controls how many cycles the automatic planner searches. `cycles` (`--cycles`) fixes the maximum duration. Use the same inputs in the preview and the plan. If you specify a range, the alternative must be less than its width. Both power estimates assume complete records and the specified paired SD.

### Replay paired means

Run the preview above first. This example uses its six-cycle `design` and treats the weekly means as complete. For a diary with missing readings, use `seqnof1 analyze` to get the adjusted interval.

```python
from seqnof1 import Monitor, paired_differences

X = paired_differences(
    [[82, 70], [72, 80], [69, 85], [84, 74], [65, 79], [71, 83]],
    ["BA", "AB", "AB", "BA", "AB", "AB"],
)
live = Monitor(design)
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
