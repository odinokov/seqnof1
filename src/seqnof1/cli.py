"""Plan and replay a weekly on/off self-experiment with a nightly numeric reading.

Run `seqnof1 demo` for a synthetic example. All durations, thresholds and observations in the
demo are illustrative.
"""

from __future__ import annotations

import argparse
import contextlib
import io
import secrets
from datetime import date
from pathlib import Path

from .diary import DEMO, analyze, fingerprint, load_study, make_plan, save_plan, show_plan
from .monitor import TrialResult


def demo() -> TrialResult | None:
    """Replay synthetic nightly data, including washout rows."""
    plan, rows = load_study(DEMO)
    show_plan(plan)
    return analyze(plan, rows, len(plan["order"]))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("demo", help="Run a synthetic six-cycle trial")
    create = commands.add_parser(
        "plan", help="Write plan.json and a nightly CSV in a new directory"
    )
    create.add_argument("folder", type=Path)
    create.add_argument(
        "--start", required=True, type=date.fromisoformat, help="First day of the plan, YYYY-MM-DD"
    )
    create.add_argument(
        "--transition", required=True, type=int, help="Unscored nights per week (0 to 6)"
    )
    create.add_argument(
        "--layout",
        choices=("tail", "start"),
        default="tail",
        help="tail ends both weeks off. start keeps B on all week and excludes early nights",
    )
    create.add_argument(
        "--cycles",
        type=int,
        help="Fixed cap. With a paired SD omit it for 80%% superiority planning",
    )
    create.add_argument(
        "--limit",
        type=int,
        default=100,
        help="Maximum cycles searched by automatic planning, 2 to 512 (100). "
        "Larger searches can be slow: about 10 s to 40 s near 130 to 240 cycles",
    )
    create.add_argument(
        "--paired-sd",
        type=float,
        help="Prespecified SD of cycle differences in outcome units. Omit for a pilot",
    )
    create.add_argument(
        "--margin",
        type=float,
        help="Superiority and equivalence margin in outcome units (required with --paired-sd)",
    )
    create.add_argument(
        "--alternative",
        type=float,
        help="True gain assumed in power calculation (required with --paired-sd)",
    )
    create.add_argument("--seed", type=int, help="Optional fixed seed for reproducibility")
    create.add_argument(
        "--treatment", default="treatment", help="CSV column for the yes/no treatment (treatment)"
    )
    create.add_argument(
        "--outcome", default="outcome", help="CSV column for the nightly reading (outcome)"
    )
    create.add_argument("--unit", default="", help="Unit of the reading, for example min (none)")
    create.add_argument(
        "--range",
        nargs=2,
        type=float,
        metavar=("LOW", "HIGH"),
        help="Plausible readings. Anything outside is an error (none)",
    )
    evaluate = commands.add_parser(
        "analyze", help="Replay the completed cycles from a study directory"
    )
    evaluate.add_argument("folder", type=Path)
    evaluate.add_argument(
        "--through", type=int, required=True, help="Number of complete 14-night cycles"
    )
    evaluate.add_argument(
        "--json", action="store_true", help="Print the per-look results and missing nights as JSON"
    )
    args = parser.parse_args()
    try:
        if args.command == "demo":
            demo()
        elif args.command == "plan":
            plan = make_plan(
                start=args.start,
                transition=args.transition,
                layout=args.layout,
                cycles=args.cycles,
                paired_sd=args.paired_sd,
                margin=args.margin,
                alternative=args.alternative,
                planning_limit=args.limit,
                seed=args.seed if args.seed is not None else secrets.randbits(32),
                treatment=args.treatment,
                outcome=args.outcome,
                unit=args.unit,
                reading_range=None if args.range is None else (args.range[0], args.range[1]),
            )
            text = (
                io.StringIO()
            )  # show_plan can fail on extreme inputs, so before anything is written
            with contextlib.redirect_stdout(text):
                show_plan(plan)
            save_plan(args.folder, plan)
            print(text.getvalue(), end="")
            first, last = (
                (1, 7 - plan["transition"])
                if plan["layout"] == "tail"
                else (plan["transition"] + 1, 7)
            )
            print(f"Scored: nights {first}-{last} of every week. Other nights are unscored.")
            print(f"Plan fingerprint {fingerprint(plan)}. Note it: analysis prints it again.")
            print(f"Saved {args.folder / 'plan.json'} and {args.folder / 'nights.csv'}")
        else:
            plan, rows = load_study(args.folder)
            analyze(plan, rows, args.through, as_json=args.json)
    except (KeyError, ValueError, OverflowError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
