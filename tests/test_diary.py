"""Exercise the documented study from the source checkout against the installed package."""

import csv
import json
import math
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

import pytest

from seqnof1 import Decision, cli, diary, monitor, operating_characteristics, plan_cycles

ROOT = Path(__file__).resolve().parents[1]
DEMO = diary.DEMO
SLEEP = {
    "treatment": "magnesium",
    "outcome": "deep_sleep_min",
    "unit": "min",
    "reading_range": (0, 1440),
}

LABEL_FLAGS = (
    "--treatment",
    "magnesium",
    "--outcome",
    "deep_sleep_min",
    "--unit",
    "min",
    "--range",
    "0",
    "1440",
)


def means(plan, rows, k):
    return diary.decide(plan, diary.read_weeks(plan, rows, k))[0]


def plan_for(**kwargs):
    base = {
        "start": date(2027, 4, 5),
        "transition": 2,
        "layout": "tail",
        "cycles": None,
        "paired_sd": 8,
        "margin": 10,
        "alternative": 20,
        "seed": 2026,
    }
    return diary.make_plan(**(base | SLEEP | kwargs))


def test_worked_example_and_information_times(capsys):
    plan, rows = diary.load_study(DEMO)
    assert plan_for() == plan
    assert len(rows) == 84
    assert sum(row["deep_sleep_min"] != "" for row in rows) == 49
    pairs = means(plan, rows, 6)
    assert pairs == [(82, 70), (72, 80), (69, 85), (84, 74), (65, 79), (71, 83)]
    first = diary.analyze(plan, rows, 1)
    assert first.history == () and first.estimate == 12 and first.next_look == 2
    interim = diary.analyze(plan, rows, 2)
    assert interim.decision == Decision.CONTINUE and interim.estimate == 10
    final = cli.demo()
    assert final.decision == Decision.INCONCLUSIVE
    assert final.estimate == 12
    assert [look.cycle for look in final.history] == [2, 3, 4, 5, 6]
    assert [(round(look.lower, 2), round(look.upper, 2)) for look in final.history] == [
        (-13.47, 33.47),
        (-3.34, 27.34),
        (0.15, 22.85),
        (2.99, 21.01),
        (4.53, 19.47),
    ]
    stdout = capsys.readouterr().out
    assert "Next analysis at the end of week 6" in stdout
    assert "Missing nights: intervals shown are already widened by up to 12%," in stdout
    assert "2027-06-09 (magnesium no, deviates from plan)" in stdout
    assert "2027-05-12 (magnesium no, deviates from plan, reading 85 not used)" in stdout
    assert "2027-06-15 (magnesium no)" in stdout
    assert "85.6%" in stdout and "70.7%" in stdout


@pytest.mark.parametrize("sd,alt,n,power", [(8, 20, 6, 85.6), (10, 20, 9, 83.9), (8, 15, 22, 81.7)])
def test_planning_table(sd, alt, n, power):
    d = diary.design_for(plan_for(paired_sd=sd, alternative=alt))
    assert d.max_cycles == n
    assert round(100 * operating_characteristics(d, tau=alt).b, 1) == power
    if n == 6:
        both = plan_cycles(sigma=d.sigma, superiority=d.superiority, tau=alt, two_sided=True)
        assert both.design.max_cycles == 7


@pytest.mark.parametrize(
    "layout,planned,score",
    [
        ("tail", "yyyyynnnnnnnnn", "11111001111100"),
        ("start", "yyyyyyynnnnnnn", "00111110011111"),
    ],
)
def test_matched_weekdays_and_washout(layout, planned, score):
    plan = plan_for(layout=layout)
    rows = list(diary.calendar_rows(plan))
    assert "".join(row["magnesium"][0] for row in rows[:14]) == planned
    assert "".join(str(int(row["scored"])) for row in rows[:14]) == score
    for row in rows[:28]:
        row["deep_sleep_min"] = (
            "900" if not row["scored"] else ("80" if row["magnesium"] == "yes" else "70")
        )
    assert means(plan, rows, 2) == [(80, 70), (70, 80)]


def test_cli_from_different_working_directory(tmp_path):
    def run(*args):
        return subprocess.run(
            [sys.executable, "-m", "seqnof1.cli", *args],
            cwd=tmp_path,
            text=True,
            capture_output=True,
            check=True,
        ).stdout

    assert "inconclusive" in run("demo")
    args = (
        "plan",
        "log",
        "--start",
        "2027-04-05",
        "--transition",
        "2",
        "--cycles",
        "2",
        "--seed",
        "2026",
        *LABEL_FLAGS,
    )
    made = run(*args)
    assert "Descriptive pilot" in made
    plan, rows = diary.load_study(tmp_path / "log")
    assert f"Plan fingerprint {diary.fingerprint(plan)}. Note it" in made
    assert plan["paired_sd"] is None
    assert len(rows) == 28 and rows[-1]["date"] == "2027-05-02"
    assert all(row["deep_sleep_min"] == "" for row in rows)
    assert "Scored: nights 1-5 of every week" in made
    assert (
        run(
            "plan",
            "log2",
            "--start",
            "2027-01-04",
            "--transition",
            "2",
            "--cycles",
            "2",
            "--layout",
            "start",
            *LABEL_FLAGS,
        ).count("Scored: nights 3-7")
        == 1
    )
    with pytest.raises(FileExistsError):
        diary.save_plan(tmp_path / "log", plan)
    _, data = diary.load_study(DEMO)
    with (tmp_path / "log" / "nights.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=diary.columns(plan_for()))
        writer.writeheader()
        writer.writerows(data[:28])
    text = run("analyze", "log", "--through", "2")
    assert "Pilot mean difference +10.00" in text
    assert f"Plan fingerprint {diary.fingerprint(plan)} | margin 10" in text
    assert "paired differences 2.83" in text and "No formal decision" in text


def test_analysis_reads_only_requested_prefix(capsys):
    plan, rows = diary.load_study(DEMO)
    saved = [row["deep_sleep_min"] for row in rows[28:33]]
    for row in rows[28:33]:
        row["deep_sleep_min"] = ""
    assert diary.analyze(plan, rows, 2).estimate == 10
    with pytest.raises(ValueError, match="week 5"):
        diary.analyze(plan, rows, 3)
    for row, value in zip(rows[28:33], saved, strict=True):
        row["deep_sleep_min"] = value
    for row in rows:
        if row["deep_sleep_min"]:
            row["deep_sleep_min"] = "140" if row["magnesium"] == "yes" else "50"
    result = diary.analyze(plan, rows, 6)
    assert result.cycles == 2 and result.ignored == 4 and result.decision == Decision.B
    assert "Ignored 4 cycles" in capsys.readouterr().out


@pytest.mark.parametrize(
    "index,field,value",
    [
        (0, "date", "2027-05-08"),
        (1, "date", "2027-04-05"),
        (0, "deep_sleep_min", "nan"),
        (0, "deep_sleep_min", "-1"),
        (0, "deep_sleep_min", "01:12"),
        (0, "deep_sleep_min", "1450"),
    ],
)
def test_missing_or_inconsistent_data(index, field, value):
    plan, rows = diary.load_study(DEMO)
    when = rows[index]["date"]
    rows[index][field] = value
    with pytest.raises(ValueError, match=when):
        means(plan, rows, 1)


@pytest.mark.parametrize("index,value", [(0, "Yes"), (0, " yes "), (5, " NO "), (5, "no")])
def test_magnesium_ignores_case_and_spaces(index, value):
    plan, rows = diary.load_study(DEMO)
    expected = means(plan, rows, 1)
    rows[index]["magnesium"] = value
    assert means(plan, rows, 1) == expected


@pytest.mark.parametrize("value", ["", "y", "1", "maybe"])
def test_magnesium_must_be_yes_or_no(value):
    plan, rows = diary.load_study(DEMO)
    rows[0]["magnesium"] = value
    with pytest.raises(ValueError, match=rf"{rows[0]['date']}: magnesium must be yes or no"):
        means(plan, rows, 1)


def test_unscored_readings_and_extra_columns_are_ignored():
    plan, rows = diary.load_study(DEMO)
    rows[5]["deep_sleep_min"] = "9999"
    rows[0]["mood"] = "fine"
    assert means(plan, rows, 1) == means(plan, diary.load_study(DEMO)[1], 1)


def test_missing_required_column(tmp_path):
    shutil.copytree(DEMO, tmp_path / "s")
    path = tmp_path / "s" / "nights.csv"
    path.write_text(path.read_text().replace("magnesium", "mg", 1), encoding="utf-8")
    with pytest.raises(ValueError, match="magnesium"):
        diary.load_study(tmp_path / "s")


def test_template_matches_demo_schedule(tmp_path):
    diary.save_plan(tmp_path / "t", diary.load_study(DEMO)[0])

    def cols(folder):
        with (folder / "nights.csv").open(encoding="utf-8", newline="") as f:
            return [(r["date"], r["condition"], r["magnesium"]) for r in csv.DictReader(f)]

    # the demo logs two nights that did not follow the plan
    differs = [(a, b) for a, b in zip(cols(tmp_path / "t"), cols(DEMO), strict=True) if a != b]
    assert [(a[0], a[2], b[2]) for a, b in differs] == [
        ("2027-05-12", "yes", "no"),
        ("2027-06-09", "yes", "no"),
    ]


def test_condition_column_is_optional(tmp_path):
    shutil.copytree(DEMO, tmp_path / "s")
    path = tmp_path / "s" / "nights.csv"
    with path.open(encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=["date", "magnesium", "deep_sleep_min"])
        writer.writeheader()
        writer.writerows({k: r[k] for k in writer.fieldnames} for r in rows)
    plan, data = diary.load_study(tmp_path / "s")
    assert diary.analyze(plan, data, 6).cycles == 6


@pytest.mark.parametrize(
    "change",
    [
        {"transition": -1},
        {"transition": 7},
        {"cycles": 1},
        {"paired_sd": 0},
        {"paired_sd": None},
        {"margin": 20},
        {"alternative": 5},
        {"layout": "unexpected"},
    ],
)
def test_reject_invalid_protocol(change):
    with pytest.raises(ValueError):
        plan_for(**change)


def test_no_missing_rows_or_out_of_range_looks():
    plan, rows = diary.load_study(DEMO)
    with pytest.raises(ValueError):
        means(plan, rows[:13], 1)
    for k in [0, 7]:
        with pytest.raises(ValueError):
            means(plan, rows, k)


def test_fingerprint_makes_plan_edits_visible(capsys):
    plan = plan_for()
    edited = plan | {"margin": 5}
    assert diary.fingerprint(plan) == diary.fingerprint(dict(reversed(plan.items())))
    assert diary.fingerprint(plan) != diary.fingerprint(edited)
    assert len(diary.fingerprint(plan)) == 12
    loaded, rows = diary.load_study(DEMO)
    diary.analyze(loaded, rows, 6)
    out = capsys.readouterr().out
    assert f"Plan fingerprint {diary.fingerprint(loaded)}" in out
    assert "margin 10" in out and "6 planned cycles" in out


def test_demo_notes_label_washout_and_missing_nights():
    plan, rows = diary.load_study(DEMO)
    scored = {row["date"]: row["scored"] for row in diary.calendar_rows(plan)}
    for row in rows:
        if not scored[row["date"]]:
            assert row["notes"] == "washout" and row["deep_sleep_min"] == ""
    gremlin = next(r for r in rows if r["date"] == "2027-06-15")
    assert "Gremlin" in gremlin["notes"] and gremlin["deep_sleep_min"] == ""
    weeks = diary.read_weeks(plan, rows, 6)
    assert all(len(w.missing) <= 1 for w in weeks)
    assert {(w.condition, taken) for w in weeks for _, taken, *_ in w.missing} == {
        ("A", "no"),
        ("B", "yes"),
        ("B", "no"),
    }
    assert [w.missing[0][3] for w in weeks if w.missing[0][2] and w.missing[0][3]] == ["85"]


@pytest.mark.parametrize(
    "layout,washout", [("tail", "00000110000011"), ("start", "11000001100000")]
)
def test_template_pre_fills_washout_notes(tmp_path, layout, washout):
    diary.save_plan(tmp_path / "t", plan_for(layout=layout))
    _, rows = diary.load_study(tmp_path / "t")
    assert "".join("1" if r["notes"] == "washout" else "0" for r in rows[:14]) == washout
    assert {r["notes"] for r in rows} == {"", "washout"}


def week_one(magnesium="yes", index=1):
    plan, rows = diary.load_study(DEMO)
    for row in rows[:5]:
        row["deep_sleep_min"] = "80"
    rows[index]["deep_sleep_min"] = ""
    rows[index]["magnesium"] = magnesium
    return plan, rows


@pytest.mark.parametrize("magnesium", ["yes", "no"])
def test_blank_reading_is_missing_whether_magnesium_was_taken_or_forgotten(magnesium):
    plan, rows = week_one(magnesium=magnesium)
    rows[0]["deep_sleep_min"] = "100"
    weeks = diary.read_weeks(plan, rows, 1)
    assert weeks[0].values == [100, 80, 80, 80]
    assert weeks[0].missing == [(rows[1]["date"], magnesium, magnesium == "no", "")]
    assert means(plan, rows, 1)[0][0] == 85


@pytest.mark.parametrize("index,magnesium", [(2, "no"), (7 + 2, "yes")])
def test_night_off_plan_is_not_used_even_with_a_reading(index, magnesium, capsys):
    """A forgotten dose in a magnesium week, and a dose taken in an off week."""
    plan, rows = week_one()
    rows[7:12] = [r | {"deep_sleep_min": "70"} for r in rows[7:12]]
    rows[index]["magnesium"] = magnesium
    rows[index]["deep_sleep_min"] = "999"
    weeks = diary.read_weeks(plan, rows, 1)
    week = weeks[index // 7]
    assert 999 not in week.values and len(week.values) == 3 + (index >= 7)
    assert week.missing[-1] == (rows[index]["date"], magnesium, True, "999")
    diary.report_missing(weeks, [], "magnesium")
    assert (
        f"{rows[index]['date']} (magnesium {magnesium}, deviates from plan, reading 999 not used)"
        in (capsys.readouterr().out)
    )


def test_deviation_on_an_unscored_night_is_ignored():
    plan, rows = diary.load_study(DEMO)
    rows[5]["magnesium"] = "yes"
    assert means(plan, rows, 1) == means(plan, diary.load_study(DEMO)[1], 1)


def test_week_without_any_usable_night_names_the_week():
    plan, rows = diary.load_study(DEMO)
    for row in rows[7:12]:
        row["deep_sleep_min"] = ""
    with pytest.raises(ValueError, match=r"week 2 \(A\): no scored night has a reading"):
        means(plan, rows, 1)
    plan, rows = diary.load_study(DEMO)
    for row in rows[7:12]:
        row["magnesium"] = "yes"  # every scored night off plan
    with pytest.raises(ValueError, match=r"week 2 \(A\)"):
        diary.analyze(plan, rows, 1)


def test_widening_is_worst_case_from_counts_only():
    plan, rows = diary.load_study(DEMO)
    weeks = diary.read_weeks(plan, rows, 1)
    assert diary.widening(weeks) == pytest.approx(math.sqrt(5 / 4))
    for w in weeks:
        w.values[:] = [70.0] * 5
    assert diary.widening(weeks) == 1


def test_widening_factor_is_per_look():
    plan, rows = diary.load_study(DEMO)
    weeks = diary.read_weeks(plan, rows, 6)
    weeks[0].values.append(70.0)  # week 1 full, week 2 has 4 of 5
    assert diary.widening(weeks[:2]) == pytest.approx(math.sqrt((1 + 5 / 4) / 2))
    assert diary.widening(weeks[:4]) == pytest.approx(math.sqrt(5 / 4))  # noisiest pair so far


def full_weeks(plan, gap, diff=0.0):
    """Synthetic weeks: n scored nights, `gap` recorded fewer, B-A difference `diff`."""
    order = "".join(plan["order"])
    return [
        diary.Week(i + 1, c, 5, [70.0 + diff * (c == "B")] * (5 - gap)) for i, c in enumerate(order)
    ]


def test_without_missing_nights_decisions_equal_the_plain_engine():
    plan, _ = diary.load_study(DEMO)
    d = diary.design_for(plan)
    weeks = full_weeks(plan, 0)
    for i, w in enumerate(weeks):
        w.values[:] = [70.0 + (3 * i % 7) + (10 * (w.condition == "B"))] * 5
    _, x, result = diary.decide(plan, weeks)
    plain = monitor(d, x)
    assert result.decision == plain.decision and result.cycles == plain.cycles
    assert result.next_look == plain.next_look and result.ignored == plain.ignored
    assert [look.cycle for look in result.history] == [look.cycle for look in plain.history]
    for mine, theirs in zip(result.history, plain.history, strict=True):
        assert (mine.lower, mine.upper) == pytest.approx((theirs.lower, theirs.upper))


def test_decision_uses_the_widened_interval():
    plan, _ = diary.load_study(DEMO)
    d = diary.design_for(plan)
    _, _, whole = diary.decide(plan, full_weeks(plan, 0, diff=33))
    assert whole.decision == Decision.B and whole.cycles == 2
    _, _, widened = diary.decide(plan, full_weeks(plan, 3, diff=33))  # 2 of 5 nights: w = sqrt(2.5)
    w = math.sqrt(5 / 2)
    first = widened.history[0]
    assert first.upper - first.lower == pytest.approx(2 * d.half_width(2) * w)
    assert (
        first.decision == Decision.CONTINUE
        and first.lower < d.superiority <= whole.history[0].lower
    )
    # every earlier look uses its own factor, and the critical value does not change
    assert [look.critical_value for look in widened.history] == list(
        d.critical_values[: len(widened.history)]
    )


def test_look_factor_changes_between_looks():
    plan, _ = diary.load_study(DEMO)
    d = diary.design_for(plan)
    weeks = full_weeks(plan, 0, diff=5)
    for w in weeks[:4]:
        w.values.pop()  # cycles 1-2 have 4 of 5 nights, later cycles are complete
    _, _, result = diary.decide(plan, weeks)
    half = [(look.upper - look.lower) / 2 for look in result.history]
    assert half[0] == pytest.approx(d.half_width(2) * math.sqrt(5 / 4))
    assert half[1] == pytest.approx(d.half_width(3) * math.sqrt(5 / 4))
    assert half[2] == pytest.approx(d.half_width(4) * math.sqrt(5 / 4))


def test_widening_follows_the_noisiest_pair_so_far():
    plan, _ = diary.load_study(DEMO)
    d = diary.design_for(plan)
    weeks = full_weeks(plan, 0, diff=5)
    for w in weeks[4:6]:
        w.values.pop()  # cycle 3 has 4 of 5 nights, the others are complete
    weeks[8].values[:] = weeks[8].values[:3]  # cycle 5: 3 of 5 in one week
    _, _, result = diary.decide(plan, weeks)
    half = [(look.upper - look.lower) / 2 for look in result.history]
    late = math.sqrt((5 / 3 + 1) / 2)
    factors = [1, math.sqrt(5 / 4), math.sqrt(5 / 4), late, late]
    for h, k, f in zip(half, (2, 3, 4, 5, 6), factors, strict=True):
        assert h == pytest.approx(d.half_width(k) * f)
    assert diary.widening(weeks[:12]) == pytest.approx(math.sqrt((5 / 3 + 1) / 2))


def test_missing_night_error_rates_script_runs():
    out = subprocess.run(
        [sys.executable, str(ROOT / "validation" / "missing_nights.py"), "--paths", "3000"],
        text=True,
        capture_output=True,
        check=True,
    ).stdout
    assert "none" in out and "ABOVE BASELINE" not in out


def test_worst_case_is_the_largest_over_looks_rounded_up(capsys):
    plan, rows = diary.load_study(DEMO)
    weeks = diary.read_weeks(plan, rows, 6)
    diary.report_missing(weeks[:2], [1], "magnesium")  # 5/4 for both weeks: sqrt(1.25) = 11.8 -> 12
    assert "already widened by up to 12%" in capsys.readouterr().out
    weeks[1].values.append(70.0)  # one week full: sqrt((1.25 + 1) / 2) = 6.07 -> 7
    diary.report_missing(weeks[:2], [1], "magnesium")
    assert "up to 7%" in capsys.readouterr().out
    weeks[1].values.pop()
    diary.report_missing(weeks[:4], [1, 2], "magnesium")  # max over looks, not the last look
    assert "up to 12%" in capsys.readouterr().out


def test_analyze_prints_nothing_extra_without_missing_nights(capsys):
    plan, rows = diary.load_study(DEMO)
    for row, original in zip(rows, diary.calendar_rows(plan), strict=True):
        row["magnesium"] = original["magnesium"]
        if row["deep_sleep_min"] == "" and original["scored"]:
            row["deep_sleep_min"] = "70"
    diary.analyze(plan, rows, 6)
    assert "Missing nights" not in capsys.readouterr().out


def test_pilot_lists_missing_nights_without_an_interval_claim(capsys):
    plan, rows = diary.load_study(DEMO)
    plan = plan | {"paired_sd": None}
    diary.analyze(plan, rows, 2)
    out = capsys.readouterr().out
    assert "Week  1 B: 1 of 5 scored nights not used" in out and "widened" not in out


def run_plan(monkeypatch, tmp_path, *extra):
    if "--paired-sd" in extra:
        extra = (*extra, "--margin", "10", "--alternative", "20")
    argv = ["seqnof1", "plan", str(tmp_path / "s"), "--start", "2027-04-05", "--transition", "2"]
    monkeypatch.setattr(sys, "argv", argv + list(extra))
    cli.main()


def test_limit_is_forwarded_and_defaults_to_100(monkeypatch, tmp_path):
    seen = []

    def fake(**kw):
        seen.append(kw["limit"])
        return plan_cycles(**kw | {"limit": 10})

    monkeypatch.setattr(diary, "plan_cycles", fake)
    run_plan(monkeypatch, tmp_path, "--paired-sd", "8")
    run_plan(monkeypatch, tmp_path / "b", "--paired-sd", "8", "--limit", "300")
    assert seen == [100, 300]
    assert "limit" not in (tmp_path / "s" / "plan.json").read_text()


@pytest.mark.parametrize("limit", ["1", "513"])
def test_invalid_limit_is_a_clean_cli_error(monkeypatch, tmp_path, capsys, limit):
    with pytest.raises(SystemExit) as stop:
        run_plan(monkeypatch, tmp_path, "--paired-sd", "8", "--limit", limit)
    assert stop.value.code == 2
    assert "limit" in capsys.readouterr().err


def test_failure_at_limit_mentions_limit_option():
    with pytest.raises(ValueError, match="--limit"):
        plan_for(alternative=12, planning_limit=20)


def test_explicit_cycles_ignore_limit():
    assert len(plan_for(cycles=4, planning_limit=2)["order"]) == 4


def test_cli_analyze_and_errors(monkeypatch, capsys, tmp_path):
    monkeypatch.setattr(sys, "argv", ["seqnof1", "analyze", str(DEMO), "--through", "6"])
    cli.main()
    assert "Plan fingerprint" in capsys.readouterr().out
    monkeypatch.setattr(sys, "argv", ["seqnof1", "analyze", str(tmp_path), "--through", "1"])
    with pytest.raises(SystemExit) as stop:
        cli.main()
    assert stop.value.code == 2


def test_cli_demo_command(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["seqnof1", "demo"])
    cli.main()
    assert "Plan fingerprint" in capsys.readouterr().out


GENERIC = {
    "start": date(2027, 4, 5),
    "transition": 2,
    "layout": "tail",
    "cycles": None,
    "paired_sd": 8,
    "margin": 10,
    "alternative": 20,
    "seed": 2026,
}


def test_generic_labels_without_unit_or_range(tmp_path, capsys):
    plan = diary.make_plan(**GENERIC)
    assert (plan["treatment"], plan["outcome"], plan["unit"], plan["range"]) == (
        "treatment",
        "outcome",
        "",
        None,
    )
    diary.save_plan(tmp_path / "g", plan)
    header = (tmp_path / "g" / "nights.csv").read_text().splitlines()[0]
    assert header == "date,condition,treatment,outcome,notes"
    _, rows = diary.load_study(tmp_path / "g")
    for i, row in enumerate(rows):
        row["outcome"] = str(100.0 + i % 3 + (3 if row["treatment"] == "yes" else 0))
    diary.analyze(plan, rows, 2)
    out = capsys.readouterr().out
    assert "(per night)" in out and "margin 10 |" in out and "min" not in out
    rows[1]["outcome"] = "inf"
    with pytest.raises(ValueError, match="outcome must be a finite number"):
        diary.analyze(plan, rows, 2)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"alternative": float("inf")}, "finite 0 < margin"),
        ({"reading_range": (0, 15), "unit": "kg"}, "alternative < 15 kg"),
        ({"reading_range": (5, 5)}, "low below high"),
        ({"reading_range": (0, float("inf"))}, "low below high"),
    ],
)
def test_generic_bounds(change, message):
    with pytest.raises(ValueError, match=message):
        diary.make_plan(**GENERIC | change)


def test_analyze_json_schema(capsys):
    plan, rows = diary.load_study(DEMO)
    result = diary.analyze(plan, rows, 6, as_json=True)
    data = json.loads(capsys.readouterr().out)
    assert data["fingerprint"] == diary.fingerprint(plan)
    assert data["labels"] == {
        "treatment": "magnesium",
        "outcome": "deep_sleep_min",
        "unit": "min",
        "range": [0, 1440],
    }
    assert [c["cycle"] for c in data["cycles"]] == list(range(1, len(data["cycles"]) + 1))
    assert {"cycle", "week", "estimate", "lower", "upper", "decision"} == set(data["looks"][0])
    assert data["decision"] == str(result.decision)
    gremlin = [n for w in data["missing"] for n in w["not_used"] if n["date"] == "2027-06-15"]
    assert gremlin == [
        {"date": "2027-06-15", "treatment": "no", "deviates": False, "reading": None}
    ]
    assert data["widening_percent"] is not None
    diary.analyze(plan | {"paired_sd": None}, rows, 2, as_json=True)
    pilot = json.loads(capsys.readouterr().out)
    assert pilot["pilot"]["mean_difference"] is not None and pilot["pilot"]["sd"] is None
    assert pilot["looks"] == [] and pilot["decision"] is None
    assert pilot["widening_percent"] is None


def test_cli_json_flag(monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["seqnof1", "analyze", str(DEMO), "--through", "6", "--json"])
    cli.main()
    assert json.loads(capsys.readouterr().out)["planned_cycles"] == 6


@pytest.mark.parametrize(
    ("treatment", "outcome", "message"),
    [
        ("", "reading", "must not be blank"),
        ("   ", "reading", "must not be blank"),
        ("dose", "", "must not be blank"),
        ("same", "same", "must differ"),
        *[(name, "reading", "generated column") for name in diary.GENERATED],
        *[("dose", name, "generated column") for name in diary.GENERATED],
    ],
)
def test_label_names_are_validated(treatment, outcome, message, monkeypatch, tmp_path, capsys):
    with pytest.raises(ValueError, match=message):
        diary.make_plan(**GENERIC | {"treatment": treatment, "outcome": outcome})
    argv = ["seqnof1", "plan", str(tmp_path / "x"), "--start", "2027-04-05", "--transition", "2"]
    argv += ["--cycles", "2", "--treatment", treatment, "--outcome", outcome]
    monkeypatch.setattr(sys, "argv", argv)
    with pytest.raises(SystemExit) as stop:
        cli.main()
    assert stop.value.code == 2 and message in capsys.readouterr().err
    assert not (tmp_path / "x").exists()


def test_plan_without_labels_is_rejected_at_analyze(tmp_path, monkeypatch, capsys):
    folder = tmp_path / "old"
    folder.mkdir()
    old = json.loads((DEMO / "plan.json").read_text())
    for key in ("treatment", "outcome", "unit", "range"):
        del old[key]
    (folder / "plan.json").write_text(json.dumps(old))
    (folder / "nights.csv").write_bytes((DEMO / "nights.csv").read_bytes())
    monkeypatch.setattr(sys, "argv", ["seqnof1", "analyze", str(folder), "--through", "2"])
    with pytest.raises(SystemExit) as stop:
        cli.main()
    assert stop.value.code == 2
    assert "no treatment/outcome labels" in capsys.readouterr().err


def _types(value):
    """Shape of a JSON value: nested types, with the first element standing for a list."""
    if isinstance(value, dict):
        return {k: _types(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_types(value[0])] if value else []
    return type(value).__name__


def test_analyze_json_structure_is_pinned(capsys):
    plan, rows = diary.load_study(DEMO)
    diary.analyze(plan, rows, 6, as_json=True)
    data = json.loads(capsys.readouterr().out)
    assert data["schema"] == "seqnof1-analyze/1"
    assert _types(data) == {
        "schema": "str",
        "fingerprint": "str",
        "labels": {
            "treatment": "str",
            "outcome": "str",
            "unit": "str",
            "range": ["int"],
        },
        "margin": "int",
        "paired_sd": "int",
        "planned_cycles": "int",
        "cycles": [
            {"cycle": "int", "order": "str", "off": "float", "on": "float", "difference": "float"}
        ],
        "missing": [
            {
                "week": "int",
                "condition": "str",
                "scored": "int",
                "not_used": [
                    {"date": "str", "treatment": "str", "deviates": "bool", "reading": "NoneType"}
                ],
            }
        ],
        "widening_percent": "int",
        "pilot": "NoneType",
        "looks": [
            {
                "cycle": "int",
                "week": "int",
                "estimate": "float",
                "lower": "float",
                "upper": "float",
                "decision": "str",
            }
        ],
        "decision": "str",
        "next_look": "NoneType",
        "ignored": "int",
    }
    texts = [n["reading"] for w in data["missing"] for n in w["not_used"] if n["reading"]]
    assert texts and all(isinstance(t, str) for t in texts)


def test_analyze_json_pilot_structure_is_pinned(capsys):
    plan, rows = diary.load_study(DEMO)
    diary.analyze(plan | {"paired_sd": None}, rows, 6, as_json=True)
    data = json.loads(capsys.readouterr().out)
    assert _types(data) == {
        "schema": "str",
        "fingerprint": "str",
        "labels": {"treatment": "str", "outcome": "str", "unit": "str", "range": ["int"]},
        "margin": "int",
        "paired_sd": "NoneType",
        "planned_cycles": "int",
        "cycles": [
            {"cycle": "int", "order": "str", "off": "float", "on": "float", "difference": "float"}
        ],
        "missing": [
            {
                "week": "int",
                "condition": "str",
                "scored": "int",
                "not_used": [
                    {"date": "str", "treatment": "str", "deviates": "bool", "reading": "NoneType"}
                ],
            }
        ],
        "widening_percent": "NoneType",
        "pilot": {"mean_difference": "float", "sd": "float"},
        "looks": [],
        "decision": "NoneType",
        "next_look": "NoneType",
        "ignored": "int",
    }


def run_cli(monkeypatch, *argv):
    monkeypatch.setattr(sys, "argv", ["seqnof1", *argv])
    cli.main()


@pytest.mark.parametrize("missing", [["--margin", "10"], ["--alternative", "20"], []])
def test_monitored_plan_needs_margin_and_alternative(missing, monkeypatch, tmp_path, capsys):
    base = ["plan", str(tmp_path / "s"), "--start", "2027-04-05", "--transition", "2"]
    with pytest.raises(SystemExit) as stop:
        run_cli(monkeypatch, *base, "--paired-sd", "8", *missing)
    assert stop.value.code == 2
    captured = capsys.readouterr()
    assert "Specify --margin and --alternative" in captured.err and captured.out == ""
    assert not (tmp_path / "s").exists()


def test_pilot_plan_keeps_its_defaults(monkeypatch, tmp_path):
    run_cli(
        monkeypatch, "plan", str(tmp_path / "p"), "--start", "2027-04-05", "--transition", "2",
        "--cycles", "2",
    )  # fmt: skip
    plan = json.loads((tmp_path / "p" / "plan.json").read_text())
    assert (plan["margin"], plan["alternative"], plan["paired_sd"]) == (10, 20, None)


def test_failed_plan_prints_no_plan_and_leaves_nothing(monkeypatch, tmp_path, capsys):
    base = ["plan", str(tmp_path / "s"), "--transition", "2", "--cycles", "2"]
    run_cli(monkeypatch, *base, "--start", "2027-04-05")
    assert "Saved" in capsys.readouterr().out
    with pytest.raises(SystemExit):  # the folder exists now
        run_cli(monkeypatch, *base, "--start", "2027-04-05")
    captured = capsys.readouterr()
    assert captured.out == "" and "File exists" in captured.err
    base[1] = str(tmp_path / "late")
    base[-1] = "3"  # 42 nights from 9999-12-01 pass the last supported date
    with pytest.raises(SystemExit):
        run_cli(monkeypatch, *base, "--start", "9999-12-01")
    captured = capsys.readouterr()
    assert captured.out == "" and not (tmp_path / "late").exists()


def test_plan_output_order(monkeypatch, tmp_path, capsys):
    run_cli(
        monkeypatch, "plan", str(tmp_path / "o"), "--start", "2027-04-05", "--transition", "2",
        "--cycles", "2",
    )  # fmt: skip
    lines = capsys.readouterr().out.splitlines()
    assert lines[-1].startswith("Saved ") and lines[-2].startswith("Plan fingerprint")


@pytest.mark.parametrize("key", diary.REQUIRED)
def test_plan_missing_a_key_names_it(key, tmp_path):
    plan = json.loads((DEMO / "plan.json").read_text())
    del plan[key]
    (tmp_path / "plan.json").write_text(json.dumps(plan))
    (tmp_path / "nights.csv").write_bytes((DEMO / "nights.csv").read_bytes())
    with pytest.raises(ValueError, match=f"missing the key '{key}'"):
        diary.load_study(tmp_path)


def test_small_margin_prints_more_decimals(capsys):
    plan, rows = diary.load_study(DEMO)
    plan = plan | {"margin": 0.1, "paired_sd": 0.08, "alternative": 0.2, "unit": "g"}
    for row in rows:
        if row["deep_sleep_min"]:
            row["deep_sleep_min"] = str(float(row["deep_sleep_min"]) / 100)
    diary.analyze(plan, rows, 6)
    lines = capsys.readouterr().out.splitlines()
    cycle1 = next(ln for ln in lines if ln.startswith("    1  "))
    assert cycle1.split()[2:] == ["0.70", "0.82", "+0.12"]
    week4 = next(ln for ln in lines if ln.startswith("Week  4:"))
    assert week4.startswith("Week  4: +0.100")
    assert week4.count(".") == 3 and all(
        len(n.split(".")[1]) == 3
        for n in week4.split("[")[1].replace("]", "").split(" | ")[0].split(", ")
    )


def test_margin_of_one_or_more_keeps_old_decimals():
    assert diary._places({"margin": 1}) == 0 and diary._places({"margin": 10}) == 0
    assert diary._places({"margin": 0.5}) == 1 and diary._places({"margin": 0.01}) == 2


def test_absurd_alternative_fails_before_anything_is_written(monkeypatch, tmp_path, capsys):
    argv = ["plan", str(tmp_path / "s"), "--start", "2027-04-05", "--transition", "2"]
    argv += ["--paired-sd", "8", "--margin", "10", "--alternative", "1e300"]
    with pytest.raises(SystemExit) as stop:
        run_cli(monkeypatch, *argv)
    captured = capsys.readouterr()
    assert stop.value.code == 2 and captured.out == "" and not (tmp_path / "s").exists()


def test_pilot_checks_only_what_the_user_gave(monkeypatch, tmp_path):
    base = [
        "plan",
        str(tmp_path / "a"),
        "--start",
        "2027-04-05",
        "--transition",
        "2",
        "--cycles",
        "2",
    ]
    run_cli(monkeypatch, *base, "--range", "1", "10")
    plan = json.loads((tmp_path / "a" / "plan.json").read_text())
    assert (plan["margin"], plan["alternative"], plan["range"]) == (10, 20, [1.0, 10.0])
    base[1] = str(tmp_path / "b")
    run_cli(monkeypatch, *base, "--range", "1", "10", "--margin", "2")
    assert json.loads((tmp_path / "b" / "plan.json").read_text())["margin"] == 2
    base[1] = str(tmp_path / "c")
    with pytest.raises(SystemExit):
        run_cli(monkeypatch, *base, "--range", "1", "10", "--margin", "30")
    assert not (tmp_path / "c").exists()


def test_pilot_sd_line_in_text(capsys):
    plan, rows = diary.load_study(DEMO)
    diary.analyze(plan | {"paired_sd": None}, rows, 6)
    assert "Pilot SD of paired differences" in capsys.readouterr().out


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("transition", "2"),
        ("order", 5),
        ("range", 3),
        ("range", [1]),
        ("range", [1, "x"]),
        ("margin", "10"),
        ("seed", True),
        ("paired_sd", "8"),
        ("treatment", 7),
    ],
)
def test_plan_with_a_wrong_type_names_the_key(key, value, tmp_path):
    plan = json.loads((DEMO / "plan.json").read_text()) | {key: value}
    (tmp_path / "plan.json").write_text(json.dumps(plan))
    (tmp_path / "nights.csv").write_bytes((DEMO / "nights.csv").read_bytes())
    with pytest.raises(ValueError, match=f"wrong value for the key '{key}'"):
        diary.load_study(tmp_path)
