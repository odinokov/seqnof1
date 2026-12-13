"""Plan and replay a weekly on/off self-experiment with a nightly numeric reading.

The plan names the treatment and outcome columns, the unit and an optional plausible range of
readings. The demo (magnesium and device-estimated deep-sleep minutes) is illustrative.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import math
from collections.abc import Iterator, Sequence
from dataclasses import dataclass, field, replace
from datetime import date, timedelta
from importlib.resources import files
from importlib.resources.abc import Traversable
from pathlib import Path
from statistics import fmean, stdev
from typing import Any

import numpy as np

from . import (
    Decision,
    Look,
    TrialDesign,
    TrialResult,
    operating_characteristics,
    paired_differences,
    plan_cycles,
    randomize_cycles,
)
from .design import OUTCOMES, classify

Plan = dict[str, Any]
Row = dict[str, str]

DEMO = files("seqnof1").joinpath("data", "sleep_demo")
WORDS = {"min": "minutes"}
REQUIRED = ("start", "transition", "layout", "seed", "order", "paired_sd", "margin", "alternative")
_NUM = (int, float)
KINDS: dict[str, Any] = {  # type of each plan.json value, None where the key may be null
    "start": str,
    "transition": int,
    "layout": str,
    "seed": int,
    "order": list,
    "paired_sd": (*_NUM, type(None)),
    "margin": _NUM,
    "alternative": _NUM,
    "treatment": str,
    "outcome": str,
    "unit": str,
    "range": (list, type(None)),
}
GENERATED = ("date", "condition", "notes", "week", "scored")  # keys of calendar_rows


def labels(plan: Plan) -> tuple[str, str, str, tuple[float, float] | None]:
    """Treatment column, outcome column, unit text and optional plausible range."""
    if "treatment" not in plan or "outcome" not in plan:
        raise ValueError(
            "plan.json has no treatment/outcome labels (written before labels existed). "
            "Plan again, or add the keys treatment, outcome, unit and range"
        )
    bounds = plan.get("range")
    return (
        plan["treatment"],
        plan["outcome"],
        plan.get("unit", ""),
        None if bounds is None else (bounds[0], bounds[1]),
    )


def columns(plan: Plan) -> tuple[str, ...]:
    treatment, outcome, _, _ = labels(plan)
    return ("date", "condition", treatment, outcome, "notes")


def _places(plan: Plan) -> int:
    """Extra decimals so that a margin below 1 stays readable. 0 for a margin of 1 or more."""
    margin = plan["margin"]
    return 0 if margin >= 1 or margin <= 0 else -math.floor(math.log10(margin))


def _per_night(unit: str) -> str:
    return f"{unit}/night" if unit else "per night"


def design_for(plan: Plan) -> TrialDesign | None:
    """Freeze the information horizon, including when reading a partial log."""
    if plan["paired_sd"] is None:
        return None
    return TrialDesign(
        max_cycles=len(plan["order"]),
        sigma=plan["paired_sd"] / math.sqrt(2),
        superiority=plan["margin"],
        equivalence=plan["margin"],
        two_sided=True,
        alpha=0.05,
    )


def make_plan(
    *,
    start: date,
    transition: int,
    layout: str,
    cycles: int | None,
    paired_sd: float | None,
    margin: float | None,
    alternative: float | None,
    seed: int,
    planning_limit: int = 100,
    treatment: str = "treatment",
    outcome: str = "outcome",
    unit: str = "",
    reading_range: tuple[float, float] | None = None,
) -> Plan:
    """Compute the schedule once. A pilot has no significance or stopping rule."""
    if layout not in ("tail", "start") or not 0 <= transition < 7:
        raise ValueError("Choose tail or start and 0 to 6 transition nights")
    if cycles is not None and not 2 <= cycles <= 512:
        raise ValueError("Choose 2 to 512 complete cycles")
    for name in (treatment, outcome):
        if not name.strip():
            raise ValueError("The treatment and outcome names must not be blank")
        if name in GENERATED:
            raise ValueError(f"{name!r} is a generated column. Choose another name")
    if treatment == outcome:
        raise ValueError("The treatment and outcome names must differ")
    if paired_sd is not None and (margin is None or alternative is None):
        raise ValueError("Specify --margin and --alternative")
    # A pilot stores 10 and 20 when they are not given, and checks only what the user gave.
    width = math.inf
    if reading_range is not None:
        low, high = reading_range
        if not low < high < math.inf or low <= -math.inf:
            raise ValueError("The range must be two finite numbers, low below high")
        width = high - low
    given = [v for v in (margin, alternative) if v is not None]
    if not all(0 < v < width for v in given) or (
        margin is not None and alternative is not None and not margin < alternative
    ):
        if reading_range is None:
            raise ValueError("Require finite 0 < margin < alternative")
        word = WORDS.get(unit, unit)
        raise ValueError(f"Require 0 < margin < alternative < {width:g} {word}".rstrip())
    margin = 10 if margin is None else margin
    alternative = 20 if alternative is None else alternative
    if cycles is None:
        if paired_sd is None:
            raise ValueError("Specify --cycles for a descriptive pilot or supply --paired-sd")
        try:
            cycles = plan_cycles(
                sigma=paired_sd / math.sqrt(2),
                superiority=margin,
                equivalence=margin,
                tau=alternative,
                power=0.8,
                equivalence_power=None,
                two_sided=True,
                limit=planning_limit,
            ).design.max_cycles
        except ValueError as exc:
            if "unattained" in str(exc):
                raise ValueError(f"{exc}. Raise --limit (up to 512) or set --cycles") from exc
            raise
    plan = {
        "start": start.isoformat(),
        "transition": transition,
        "layout": layout,
        "seed": seed,
        "order": list(randomize_cycles(cycles, seed=seed)),
        "paired_sd": paired_sd,
        "margin": margin,
        "alternative": alternative,
        "treatment": treatment,
        "outcome": outcome,
        "unit": unit,
        "range": None if reading_range is None else list(reading_range),
    }
    design_for(plan)  # Check explicit horizons as well as automatic plans.
    return plan


def fingerprint(plan: Plan) -> str:
    """Short hash of the frozen plan, so later edits to plan.json show up."""
    canonical = json.dumps(plan, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()[:12]


def calendar_rows(plan: Plan) -> Iterator[dict[str, Any]]:
    """Use the same weekdays in both weeks, even at same-condition boundaries."""
    start = date.fromisoformat(plan["start"])
    transition = plan["transition"]
    treatment = labels(plan)[0]
    for i, order in enumerate(plan["order"]):
        if order not in ("AB", "BA"):
            raise ValueError("Each cycle needs one A and one B week")
        for j, condition in enumerate(order):
            for day in range(7):
                when = start + timedelta(days=14 * i + 7 * j + day)
                tail = plan["layout"] == "tail"
                score = day < 7 - transition if tail else day >= transition
                planned = condition == "B" and (not tail or score)
                yield {
                    "date": when.isoformat(),
                    "week": 2 * i + j + 1,
                    "condition": condition,
                    treatment: "yes" if planned else "no",
                    "scored": score,
                    "notes": "" if score else "washout",
                }


def show_plan(plan: Plan) -> None:
    n = len(plan["order"])
    d = design_for(plan)
    print(
        f"{n} cycles | {2 * n} weeks | {14 * n} nights | {2 * n * (7 - plan['transition'])} scored"
    )
    print("Order:", " ".join(plan["order"]), "(A off, B intervention)")
    if d is None:
        print("Descriptive pilot only. No known paired SD, no sequential decisions.")
        return
    alt = plan["alternative"]
    u = f" {labels(plan)[2]}".rstrip()
    print(f"Assumed paired SD {d.paired_sd:g}{u} | margin ±{d.margin:g}{u} | two-sided 5%")
    print(f"Power for B at +{alt:g}{u}: {operating_characteristics(d, tau=alt).b:.1%}")
    print(f"Power for equivalence at zero: {operating_characteristics(d, tau=0).equivalent:.1%}")
    print("Analyze after cycles:", *d.schedule)
    if not d.equivalence_looks:
        print("The interval cannot fit inside the equivalence margin at any look.")


def save_plan(folder: Path, plan: Plan) -> None:
    """Create new files only. A study's order is never redrawn at analysis."""
    rows = list(calendar_rows(plan))  # first, so a date overflow leaves no folder
    folder.mkdir(mode=0o700, parents=True, exist_ok=False)
    (folder / "plan.json").write_text(json.dumps(plan, indent=2) + "\n", encoding="utf-8")
    with (folder / "nights.csv").open("x", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=columns(plan))
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row[k] for k in ("date", "condition", labels(plan)[0], "notes")})


def load_study(folder: Path | Traversable) -> tuple[Plan, list[Row]]:
    plan = json.loads((folder / "plan.json").read_text(encoding="utf-8"))
    for key in REQUIRED:
        if key not in plan:
            raise ValueError(f"plan.json is missing the key {key!r}")
    for key, kinds in KINDS.items():
        if key in plan and (isinstance(plan[key], bool) or not isinstance(plan[key], kinds)):
            raise ValueError(f"plan.json has a wrong value for the key {key!r}")
    bounds = plan.get("range")
    if bounds is not None and (
        len(bounds) != 2 or any(isinstance(v, bool) or not isinstance(v, _NUM) for v in bounds)
    ):
        raise ValueError("plan.json has a wrong value for the key 'range'")
    text = (folder / "nights.csv").read_bytes().decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(text, newline=""))
    treatment, outcome = labels(plan)[:2]
    if not {"date", treatment, outcome} <= set(reader.fieldnames or ()):
        raise ValueError(f"The CSV needs the columns date, {treatment} and {outcome}")
    return plan, list(reader)


def reading(row: Row, field: str, plan: Plan) -> float:
    """One nightly reading: a finite number, inside the plan's range when it has one."""
    try:
        value = float(row[field])
    except (TypeError, ValueError):
        raise ValueError(f"{row['date']}: missing or invalid {field}") from None
    bounds = labels(plan)[3]
    if bounds is None:
        if not math.isfinite(value):
            raise ValueError(f"{row['date']}: {field} must be a finite number")
    elif not bounds[0] <= value <= bounds[1]:
        unit = labels(plan)[2]
        word = WORDS.get(unit, unit) or "values"
        raise ValueError(
            f"{row['date']}: {field} must be finite {word} from {bounds[0]:g} to {bounds[1]:g}"
        )
    return value


@dataclass
class Week:
    number: int
    condition: str = ""
    scored: int = 0
    values: list[float] = field(default_factory=list)
    missing: list[tuple[str, str, bool, str]] = field(default_factory=list)


def week_mean(week: Week) -> float:
    if not week.values:
        raise ValueError(f"week {week.number} ({week.condition}): no scored night has a reading")
    return fmean(week.values)


def check_night(plan: Plan, row: Row, original: dict[str, Any]) -> tuple[str, bool, bool]:
    """Validate one logged night against the schedule. Return (taken, blank, deviates)."""
    when = original["date"]
    if row.get("date") != when:
        raise ValueError(f"{when}: date missing, duplicated or out of order in the CSV")
    treatment, outcome = labels(plan)[:2]
    taken = (row.get(treatment) or "").strip().lower()
    if taken not in ("yes", "no"):
        raise ValueError(f"{when}: {treatment} must be yes or no, not {row.get(treatment)!r}")
    blank = not (row.get(outcome) or "").strip()
    return taken, blank, taken != original[treatment]


def read_weeks(plan: Plan, rows: Sequence[Row], through: int) -> list[Week]:
    """Join the log to the schedule by date. A scored night is used only if it has a reading
    and followed the plan. Other scored nights are missing and listed."""
    if not 1 <= through <= len(plan["order"]):
        raise ValueError("--through must be a cycle number in the frozen plan")
    outcome = labels(plan)[1]
    weeks = [Week(k + 1) for k in range(through * 2)]
    for i, original in enumerate(list(calendar_rows(plan))[: 14 * through]):
        row = rows[i] if i < len(rows) else {}
        taken, blank, deviates = check_night(plan, row, original)
        week = weeks[original["week"] - 1]
        week.condition = original["condition"]
        if original["scored"]:
            week.scored += 1
            if blank or deviates:
                unused = "" if blank else row[outcome].strip()
                week.missing.append((original["date"], taken, deviates, unused))
            else:
                week.values.append(reading(row, outcome, plan))
    return weeks


def widening(weeks: Sequence[Week]) -> float:
    """Width factor w_k from the counts alone. A week mean of m of n nights has at most n/m
    times the variance of a full week when nights are independent or positively correlated.
    Use the noisiest pair so far, so late gaps cannot push the error rates above the plan."""
    inflation = [w.scored / len(w.values) for w in weeks]
    return math.sqrt(max((a + b) / 2 for a, b in zip(inflation[::2], inflation[1::2], strict=True)))


def widening_percent(weeks: Sequence[Week], looks: Sequence[int]) -> int:
    """Largest widening over the looks, as a whole percent rounded up."""
    return math.ceil(round(100 * (max(widening(weeks[: 2 * k]) for k in looks) - 1), 9))


def report_missing(weeks: Sequence[Week], looks: Sequence[int], treatment: str) -> None:
    """List the scored nights that are not used, and how much the intervals are widened
    for them (the largest over the looks shown, rounded up to a whole percent)."""
    gaps = [w for w in weeks if w.missing]
    if not gaps:
        return
    for w in gaps:
        nights = ", ".join(
            f"{day} ({treatment} {taken}"
            + (", deviates from plan" if dev else "")
            + (f", reading {reading} not used" if reading else "")
            + ")"
            for day, taken, dev, reading in w.missing
        )
        print(
            f"Week {w.number:2} {w.condition}: {len(w.missing)} of {w.scored} scored nights not used: {nights}"
        )
    if looks:
        pct = widening_percent(weeks, looks)
        print(
            f"Missing nights: intervals shown are already widened by up to {pct}%, "
            "assuming a bad night is not usually followed by a rebound."
        )


def decide(
    plan: Plan, weeks: Sequence[Week]
) -> tuple[list[tuple[float, float]], Any, TrialResult | None]:
    """Replay the looks. Look k uses the plan's critical value with the SD scaled by the
    worst-case factor w_k of the noisiest pair so far (see widening). validation/missing_nights.py
    checks that the error rates stay at or below the planned level for a list of patterns.
    With no missing nights w_k is 1 and this is the plain engine."""
    means = [week_mean(w) for w in weeks]
    pairs = list(zip(means[::2], means[1::2], strict=True))
    through = len(pairs)
    x = paired_differences(pairs, plan["order"][:through])
    d = design_for(plan)
    if d is None:
        return pairs, x, None
    looks: list[Look] = []
    decision = Decision.CONTINUE
    for k in (k for k in d.schedule if k <= through):
        scaled = replace(d, sigma=d.sigma * widening(weeks[: 2 * k]))
        estimate = math.fsum(x[:k]) / k
        code = classify(scaled, k, np.array([estimate]))[0][0]
        decision = OUTCOMES[code] if code >= 0 else Decision.CONTINUE
        half = scaled.half_width(k)
        critical = d.critical_values[len(looks)]
        looks.append(
            Look(
                k,
                estimate,
                scaled.paired_sd / math.sqrt(k),
                critical,
                estimate - half,
                estimate + half,
                decision,
                None,
            )
        )
        if decision != Decision.CONTINUE:
            break
    used = looks[-1].cycle if decision != Decision.CONTINUE else through
    result = TrialResult(
        used,
        math.fsum(x[:used]) / used,
        decision,
        tuple(looks),
        through - used,
        d.schedule[len(looks)] if decision == Decision.CONTINUE else None,
        "",  # no audit digest: the engine's stream does not see the widened looks
    )
    return pairs, x, result


def _report(
    plan: Plan,
    weeks: Sequence[Week],
    pairs: Sequence[tuple[float, float]],
    x: Any,
    result: TrialResult | None,
    through: int,
) -> dict[str, Any]:
    """The analysis as plain data, for --json."""
    orders = plan["order"][:through]
    used = result.cycles if result else through
    treatment, outcome, unit, bounds = labels(plan)
    looks = [look.cycle for look in result.history] if result else []
    return {
        "schema": "seqnof1-analyze/1",
        "fingerprint": fingerprint(plan),
        "labels": {
            "treatment": treatment,
            "outcome": outcome,
            "unit": unit,
            "range": None if bounds is None else list(bounds),
        },
        "margin": plan["margin"],
        "paired_sd": plan["paired_sd"],
        "planned_cycles": len(plan["order"]),
        "cycles": [
            {
                "cycle": i + 1,
                "order": orders[i],
                "off": pairs[i][0 if orders[i] == "AB" else 1],
                "on": pairs[i][1 if orders[i] == "AB" else 0],
                "difference": float(x[i]),
            }
            for i in range(used)
        ],
        "missing": [
            {
                "week": w.number,
                "condition": w.condition,
                "scored": w.scored,
                "not_used": [
                    {"date": day, "treatment": taken, "deviates": dev, "reading": r or None}
                    for day, taken, dev, r in w.missing
                ],
            }
            for w in weeks[: 2 * used]
            if w.missing
        ],
        "widening_percent": widening_percent(weeks[: 2 * used], looks)
        if looks and any(w.missing for w in weeks[: 2 * used])
        else None,
        "pilot": None
        if result
        else {
            "mean_difference": fmean(x),
            "sd": stdev(x) if through == len(plan["order"]) else None,
        },
        "looks": [
            {
                "cycle": look.cycle,
                "week": 2 * look.cycle,
                "estimate": look.estimate,
                "lower": look.lower,
                "upper": look.upper,
                "decision": str(look.decision),
            }
            for look in (result.history if result else ())
        ],
        "decision": str(result.decision) if result else None,
        "next_look": result.next_look if result else None,
        "ignored": result.ignored if result else 0,
    }


def analyze(
    plan: Plan, rows: Sequence[Row], through: int, *, as_json: bool = False
) -> TrialResult | None:
    """Replay the completed prefix. Never count nights as independent trials."""
    weeks = read_weeks(plan, rows, through)
    pairs, x, result = decide(plan, weeks)
    if as_json:
        print(
            json.dumps(_report(plan, weeks, pairs, x, result, through), indent=2, allow_nan=False)
        )
        return result
    _, _, unit, _ = labels(plan)
    u = f" {unit}".rstrip()
    print(
        f"Plan fingerprint {fingerprint(plan)} | margin {plan['margin']:g}{u} | "
        f"paired SD {plan['paired_sd']} | {len(plan['order'])} planned cycles"
    )
    orders = plan["order"][:through]
    used = result.cycles if result else through
    p = _places(plan)
    print(f"Cycle  Order   Off A    On B    B - A  ({_per_night(unit)})")
    for i in range(used):
        first, second = pairs[i]
        a, b = (first, second) if orders[i] == "AB" else (second, first)
        print(
            f"{i + 1:5d}  {orders[i]:>5}  {a:{6 + p}.{1 + p}f}  {b:{6 + p}.{1 + p}f}  {x[i]:+{7 + p}.{1 + p}f}"
        )
    report_missing(
        weeks[: 2 * used],
        [look.cycle for look in result.history] if result else [],
        labels(plan)[0],
    )
    if result is None:
        print(
            f"Pilot mean difference {fmean(x):+.{2 + p}f} {_per_night(unit)}. No formal decision."
        )
        if through == len(plan["order"]):
            print(
                f"Pilot SD of paired differences {stdev(x):.{2 + p}f}{u}. Planning estimate only."
            )
        return None
    for look in result.history:
        print(
            f"Week {2 * look.cycle:2}: {look.estimate:+.{2 + p}f} {_per_night(unit)}, "
            f"adjusted interval [{look.lower:+.{2 + p}f}, {look.upper:+.{2 + p}f}] | {look.decision}"
        )
    # The second condition only narrows next_look for the type checker. CONTINUE always has one.
    if result.decision == Decision.CONTINUE and result.next_look is not None:
        print(f"Next analysis at the end of week {2 * result.next_look}.")
        return result
    messages = {
        Decision.A: "The off condition meets the superiority threshold.",
        Decision.B: "The intervention condition meets the superiority threshold.",
        Decision.EQUIVALENT: "The interval lies inside the equivalence margins.",
        Decision.INCONCLUSIVE: "The planned trial ended without resolving the threshold.",
    }
    print(messages[result.decision])
    if result.ignored:
        print(f"Ignored {result.ignored} cycles after stopping.")
    return result
