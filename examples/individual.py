"""Replay the first three cycles in section 5.1 and compare two sizing approaches."""

import json

from seqnof1 import (
    Monitor,
    TrialDesign,
    operating_characteristics,
    paired_differences,
    paper_cycles,
    plan_cycles,
)


def main() -> None:
    design = TrialDesign(sigma=3.54, superiority=2.1, max_cycles=7)
    # Illustrative raw pairs producing the approximate published differences.
    x = paired_differences([[40, 50], [49.5, 40], [40, 44.5]], ["AB", "BA", "AB"])
    live = Monitor(design)
    for value in x:
        live.add(value)
    print(json.dumps(live.record(), indent=2, allow_nan=False))
    print("Possible equivalence looks", design.equivalence_looks)
    print("Operating characteristics", operating_characteristics(design, tau=6.9))
    print("Approximate cycle counts", paper_cycles(sigma=3.54, superiority=2.1, tau=6.9))
    print("Full joint design", plan_cycles(sigma=3.54, superiority=2.1, tau=6.9))


if __name__ == "__main__":
    main()
