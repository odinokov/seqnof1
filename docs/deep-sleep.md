# Run your own sleep trial

This guide covers the weekly magnesium crossover of the [README](../README.md) in detail, using the `seqnof1` command. The README shows the 12-week demo. Here you plan, record and analyze your own. A "pair" of weeks is called a cycle in the code (`--cycles`, `--through`). All numbers are illustrative research-software examples, not medical advice.

The question: does the intervention add **at least 10 minutes per night** of deep sleep as estimated by the same wearable? Pick the smallest change that would matter to you **before** starting. Ten minutes is an example preference.

## 1. Define one cycle

A cycle lasts **two weeks**. Each week produces one mean. Subtract the off-week mean from the magnesium-week mean, whichever came first. This gives **one observation per 14 nights**.

Here is the first cycle of the demo, starting on a Monday. The two unscored nights are inside each seven-night period.

| Week | Mon–Fri | Sat–Sun | Scored deep sleep in minutes | Mean |
|---|---|---|---|---:|
| 1 · B | Magnesium | Off, proposed washout | 79, (blank), 80, 87, 82 | 82 |
| 2 · A | Off | Off, excluded to match weekdays | 68, 74, (blank), 69, 69 | 70 |

A blank night is missing, so each mean uses the four recorded nights. Cycle 1 contributes **82 − 70 = +12 minutes/night**. In cycle 2 the off week comes first. Its mean is 72 and the magnesium week's mean is 80, so the difference is **80 − 72 = +8**.

The planner randomly picks AB or BA independently for every cycle. Always starting with magnesium would confound the condition with being first. Consecutive weeks can have the same assignment at a cycle boundary. Keep the original order and scoring rule.

| If your schedule is… | Command options | Nights used in both weeks |
|---|---|---|
| Five nights on and two nights off inside week B, all of A off | `--layout tail --transition 2` | 1–5 |
| Seven nights on in B, all seven off in A | `--layout start --transition 2` | 3–7 |

In the second schedule, the first two nights of B allow for onset. The first two nights of A allow for washout when A follows B. The two schedules measure different exposure windows.

**A two-night washout is an unverified assumption.** A short crossover can miss a slow effect or carry it into the off week. [N-of-1 design guidance](https://pmc.ncbi.nlm.nih.gov/articles/PMC11241860/) ties washout length to the intervention. The [21-day magnesium L-threonate trial, Table 4](https://pmc.ncbi.nlm.nih.gov/articles/PMC11381753/) reported different group-by-time results for deep-sleep **minutes** (p = 0.070) and the proprietary **score** (p < 0.001). It did not establish a two-night washout. Treat weekly periods as exploratory if onset and offset are uncertain. Longer periods can be summarized manually using the [Python API](api.md#python-quick-start).

## 2. Choose a pilot or a monitored trial

### Estimate the paired SD from your tracker history

If you already have a tracker history, you can estimate `--paired-sd` without a pilot.

1. Take at least 12 recent weeks with no supplement and no big routine changes, from the same wearable.
2. For each week, average the nights the trial will score: nights 1–5 of each week for `--layout tail --transition 2` (Monday to Friday if weeks start on Monday), nights 3–7 for `--layout start --transition 2`.
3. Pair the weeks in order (1–2, 3–4, ..., not overlapping) and subtract the first week of each pair from the second.
4. The sample standard deviation of those differences (`STDEV` or `STDEV.S` in a spreadsheet) is your `--paired-sd`.

Example: weekly averages 74, 71, 78, 72, 70, 75, 77, 69, 73, 76, 71, 74 give differences −3, −6, +5, −8, +3, +3 and an SD of about 5.4 minutes.

More weeks give a better estimate. The trial's on/off switching can add variability that history does not show, and the analysis trusts this number: if the real SD is larger, the error rates are larger than planned. So round up (5.4 to 6). No pilot is then needed, and the history data are never analysed as part of the trial.

### Descriptive pilot

**If you have no reliable estimate of variability**, use your tracker history (previous subsection) if you have it, otherwise start with a descriptive pilot. Set `--start` to the date you go to bed on the first night. This example sets a six-cycle budget. A shorter pilot is possible, with a less precise estimate of variability.

```bash
seqnof1 plan private/pilot --start 2027-01-04 --layout tail --transition 2 --cycles 6 --treatment magnesium --outcome deep_sleep_min --unit min --range 0 1440
```

The pilot reports the mean difference and, at completion, the sample standard deviation (SD) of the differences across cycles. It makes no formal stopping decision. Use this SD to explore designs for a **new** study. Reusing the same pilot data for significance testing with their estimated SD invalidates the calibration.

### Monitored trial

**If you can prespecify the SD of the paired differences**, use a monitored design. This example uses four planning inputs. With `--paired-sd`, `--margin` and `--alternative` are required. A pilot stores what it is given, with defaults of 10 and 20.

| Input | Example | Interpretation |
|---|---:|---|
| `--margin` | 10 min | Minimum worthwhile gain. The example also treats differences strictly inside ±10 as equivalent. |
| `--alternative` | 20 min | True gain assumed when computing power. This is a hypothetical scenario. |
| `--paired-sd` | 8 min | SD across independent two-week differences measured with the same scoring rule. Night-to-night SD is a different quantity. |
| `--transition` | 2 nights | Number excluded from each week, decided before collecting outcomes. |

```bash
seqnof1 plan private/study --start 2027-01-04 --layout tail --transition 2 --paired-sd 8 --margin 10 --alternative 20 --treatment magnesium --outcome deep_sleep_min --unit min --range 0 1440
```

This finds the shortest plan with at least 80% power to establish the specified gain, using a two-sided 5% error budget. The first analysis follows two cycles. Later analyses occur after each complete cycle. The maximum stays fixed. Adding `--cycles 4` **at planning time** caps the study at eight weeks and lowers power to 69.7% for these inputs.

| Assumed paired SD | Assumed true gain | Maximum cycles | Maximum weeks | Power to establish ≥10 min |
|---:|---:|---:|---:|---:|
| 8 min | 20 min | 6 | 12 | 85.6% |
| 10 min | 20 min | 9 | 18 | 83.9% |
| 8 min | 15 min | 22 | 44 | 81.7% |

These are model calculations. A smaller gap between the true gain and your threshold requires more cycles. With the six-cycle plan, the probability of establishing equivalence if the effect is zero is 70.7%. To require 80% for both goals, set `equivalence_power=0.8` in the [Python quick start](api.md#python-quick-start). This raises the maximum to seven cycles.

Automatic planning searches up to 100 cycles by default. If no plan reaches 80% power, `plan` stops with an error that names `--limit`. Raise it, up to 512 (`--limit 512`). Searching is slow for large plans. With a paired SD of 8, margin 10 and gain 12, the search finds 133 cycles (power 80.1%) in about 10 seconds. A gain of 11.5 needs 236 cycles and takes about 40 seconds (timings on one developer machine, order of magnitude only). `--limit` affects only the search, so it is not saved in `plan.json` and does not change the fingerprint. Plans this long are rarely practical (133 cycles is more than five years).

### Name your treatment and reading

The plan records four labels in `plan.json`. They name the CSV columns and the unit in the messages. This guide uses the sleep labels, so every `plan` command above passes them.

| Option | Meaning | Default |
|---|---|---|
| `--treatment NAME` | CSV column holding `yes` or `no` for the intervention | `treatment` |
| `--outcome NAME` | CSV column holding the nightly reading | `outcome` |
| `--unit TEXT` | Unit of the reading, printed after values (`min` prints `min/night`) | none (output says `per night`) |
| `--range LOW HIGH` | Plausible readings. A reading outside is an error, and `--alternative` must be below `HIGH - LOW` | none (readings only need to be finite numbers) |

Higher readings must mean better. If lower is better (pain, blood pressure), enter negated readings and a negated range, for example `--range -10 0`. The verdict text stays correct for the negated numbers: "the off condition meets the superiority threshold" means the intervention made the reading worse. What reverses is the sign of the printed means and intervals.

The unit only labels the output. Readings, differences and intervals print with the same decimals as before when the margin is 1 or more. When the margin is below 1, they print with more: one extra decimal for each power of ten the margin lies below 1 (margin 0.5 or 0.1 gives one more, 0.05 or 0.01 two more). Choose a unit where the margin is at least 1 (ms, not s) to keep the output short.

The two names must differ, must not be blank and must not be `date`, `condition`, `notes`, `week` or `scored`. `plan` stops with an error otherwise. A `plan.json` without these labels (written before labels existed) must be planned again or given the keys by hand.

Without `--range` the planner only requires `0 < margin < alternative` with finite values. Any weekly on/off experiment with one number per night works the same way: run `seqnof1 plan study --start 2027-01-04 --transition 2 --paired-sd 3 --margin 2 --alternative 5 --treatment coffee --outcome mood_score --range 1 10` and fill in `coffee` and `mood_score`. The plan prints "Power for equivalence at zero: 0.0%" and "The interval cannot fit inside the equivalence margin at any look" because, with an SD of 3 and a margin of 2, no look has an interval narrow enough to fall inside ±2. The trial can still end with a superiority decision for either condition. Use a larger margin or a smaller SD if you want equivalence to be possible.

### Note the plan fingerprint

`plan` prints a **plan fingerprint** (12 hex characters) and asks you to note it. Write it down when you plan. `analyze` and `demo` print the same fingerprint again, together with the plan inputs it used. At every analysis, check that the fingerprint matches your note. A different value means `plan.json` was edited after planning, so the analysis no longer follows the plan you prespecified.

## 3. Record each night

Each plan command creates a new folder containing `plan.json` and `nights.csv`. It refuses to overwrite an existing folder. Keep `plan.json` unchanged. The CSV has one row per night of the whole plan, in date order, and five columns:

| Column | What to do |
|---|---|
| `date` | Generated. Leave it unchanged and keep every row. Dates must stay `YYYY-MM-DD` and the file must stay comma-separated with a decimal point, because spreadsheets often change these when they save. |
| `condition` | Generated: `A` (off week) or `B` (magnesium week). Information only; the analysis ignores it. |
| `magnesium` (your `--treatment` name) | Pre-filled `yes` on nights the intervention is planned and `no` on the others (`yes`/`no` in any case). Edit it only on a night you deviated. |
| `deep_sleep_min` (your `--outcome` name) | Enter deep-sleep minutes on every scored night. Convert 1 h 18 min to 78. Leave the cell blank only when no reading exists (dead battery, tracker not worn, forgot to start it). A genuine zero is a measurement. Entries on unscored nights are ignored. |
| `notes` | Optional. The template writes `washout` on every unscored night. Add illness, travel, alcohol, schedule changes, device updates, and why a reading is blank. Extra columns you add are ignored. |

Adherence is recorded by exception: an untouched pre-filled row counts as taken as planned, so edit `magnesium` on any night you deviated. `analyze` does not use that night and lists it as a deviation (see rule 2 below), because the analysis follows the plan only if every night it uses matches it.

Scored nights depend on the layout. With `--layout tail`, nights 1 to 7 minus `--transition` of every week are scored (1–5 with two transition nights) and the last nights are unscored. With `--layout start`, the first `--transition` nights of every week are unscored (nights 3–7 are scored with two). `plan` prints which nights are scored.

Use one device and the same sleep window. A wearable estimates sleep stage. Its [classification can differ from polysomnography](https://pmc.ncbi.nlm.nih.gov/articles/PMC11511193/). Prespecify the formulation, dose and timing. Keep bedtime, wake time, caffeine and other sleep routines as consistent as possible. An open comparison includes expectation effects. A matched, blinded placebo can help isolate the supplement's effect.

`analyze` follows two rules for scored nights.

1. **A blank is a missing reading.** Leave `deep_sleep_min` blank only when no reading exists (battery, tracker not worn, forgot to start it). Never use a blank to remove a bad night. A blank is missing whether you took the magnesium or not.
2. **A night that did not follow the plan does not count.** If `magnesium` differs from the plan on a scored night (you forgot it in a magnesium week, or took it in an off week), the night is not used even if it has a reading. `analyze` lists it as a deviation and notes the reading as "not used".

A week's mean uses the nights that are used. A week with no usable night has no mean, so `analyze` stops and names the week. Missing nights are never replaced: do not enter zero, relabel a week or selectively drop poor nights. Check source records for entry errors and prespecify how deviations are handled.

**Intervals are widened for missing nights.** With `n` scored nights and `m` used in a week, the mean of that week has at most `n/m` times the variance of a full week, provided nights in a week are independent or positively correlated (a bad night followed by a rebound could break this). A cycle with `m_on` and `m_off` used nights has a factor `v = (n/m_on + n/m_off) / 2`. At look `k`, `analyze` multiplies the planned SD by `w_k = sqrt(max of v over cycles 1 to k)`, the noisiest pair so far, so the interval is `estimate ± c_k · w_k · paired SD / sqrt(k)` with the plan's critical value `c_k`, and each look decides from that interval. With no missing nights `w_k = 1` and nothing changes. `plan.json` and the fingerprint are unchanged. `analyze` prints the largest widening over the looks shown, rounded up to a whole percent, for example `Missing nights: intervals shown are already widened by up to 12%`. Recompute it from the counts: four used nights of five in every week give `sqrt(5/4)`, which is 12%. A widened interval is more cautious, so a study with missing nights is less likely to stop early. [`validation/missing_nights.py`](../validation/missing_nights.py) simulates night-level data for the demo plan and ten missing-night patterns (none, 4 or 3 of 5 nights everywhere, gaps only early or only late, one heavy cycle, alternating) and checks that no error rate exceeds the no-missing baseline by more than two Monte Carlo SEs. It checks only those patterns, with independent nights and with week-to-week variation making up 0% or 50% of a full week's variance.

## 4. Evaluate after complete cycles

At the end of **week 4**, analyze the first **two cycles**. Replace `private/study` with `private/pilot` for a descriptive pilot, or the packaged sample data (copy `src/seqnof1/data/sleep_demo` from a source checkout, or just run `seqnof1 demo`).

```bash
seqnof1 analyze private/study --through 2
```

Averages print per night in your unit: `--unit mg/dL` gives `mg/dL/night`, and no unit gives `per night`.

If the decision is `continue`, repeat with `--through 3` at week 6, then 4 at week 8, and so on. Each call replays the completed history once. Stop at the first terminal decision. Check the plan fingerprint each time. The sample data have 12 scored nights that are not used (11 blank, 1 off plan with a reading), so the intervals are widened by up to 12%. They give the following results.

| End of week | Completed cycles | Mean B − A | Adjusted interval, min/night | Decision |
|---:|---:|---:|---:|---|
| 4 | 2 | +10.0 | −13.47 to +33.47 | Continue |
| 8 | 4 | +11.5 | +0.15 to +22.85 | Continue |
| 12 | 6 | +12.0 | +4.53 to +19.47 | Inconclusive |

**Why inconclusive with an average gain of 12 minutes?** The data are compatible with a gain of only 4.53 minutes. The interval excludes zero, yet it still crosses your +10-minute threshold.

| Output | Meaning for this experiment |
|---|---|
| `B` | Lower limit ≥ +10. The magnesium week meets the benefit criterion. |
| `A` | Upper limit ≤ −10. The off week meets the benefit criterion. |
| `equivalent` | The entire interval lies strictly inside −10 to +10. |
| `continue` | The result is unresolved and a planned analysis remains. |
| `inconclusive` | The final analysis resolved neither direction nor equivalence. Do not extend the trial after seeing this result. |

The analysis assumes independent Gaussian cycle differences with a stable effect, known variance and no period effect. See the [statistical methods](methods.md) for the assumptions and the effect of an unbalanced random order.

### Machine-readable output

`seqnof1 analyze private/study --through 2 --json` prints the same analysis as one JSON object instead of text. Keys:

| Key | Content |
|---|---|
| `schema` | `"seqnof1-analyze/1"` |
| `fingerprint` | Plan fingerprint |
| `labels` | `treatment`, `outcome`, `unit`, `range` (`null` or `[low, high]`) |
| `margin`, `paired_sd`, `planned_cycles` | Plan inputs (`paired_sd` is `null` for a pilot) |
| `cycles` | One object per used cycle: `cycle`, `order`, `off` and `on` (week means), `difference` (B − A) |
| `missing` | One object per week with unused scored nights: `week`, `condition`, `scored`, `not_used` (list of `date`, `treatment` as logged, `deviates`, `reading`, the text logged in the CSV, or `null` for a blank) |
| `widening_percent` | The largest widening in percent over the looks shown, or `null` |
| `pilot` | For a pilot: `mean_difference` and `sd` (`null` before the last cycle). Otherwise `null` |
| `looks` | One object per analysis: `cycle`, `week`, `estimate`, `lower`, `upper`, `decision` |
| `decision`, `next_look`, `ignored` | Final decision (`null` for a pilot), next planned cycle count or `null`, cycles ignored after a stop |
