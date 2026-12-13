"""Compare a fresh reference run with validation/reference.json.

Usage: python validation/compare_reference.py NEW.json [SAVED.json]
Ignores the recorded Python version (the `python` key). Floats match at relative tolerance 1e-9
(absorbs last-bit differences across CPU instruction sets); all else matches exactly.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

IGNORED = {"python"}
RTOL = 1e-9


def diff(a: object, b: object, path: str = "") -> list[str]:
    if isinstance(a, dict) and isinstance(b, dict):
        if a.keys() != b.keys():
            return [f"{path}: keys differ"]
        return [
            d for k in a for d in diff(a[k], b[k], f"{path}/{k}") if not (not path and k in IGNORED)
        ]
    if isinstance(a, list) and isinstance(b, list):
        if len(a) != len(b):
            return [f"{path}: length {len(a)} != {len(b)}"]
        return [
            d for i, (x, y) in enumerate(zip(a, b, strict=True)) for d in diff(x, y, f"{path}[{i}]")
        ]
    if isinstance(a, float) and isinstance(b, float):
        return [] if math.isclose(a, b, rel_tol=RTOL, abs_tol=0.0) else [f"{path}: {a!r} != {b!r}"]
    return [] if type(a) is type(b) and a == b else [f"{path}: {a!r} != {b!r}"]


def main(argv: list[str]) -> int:
    new = json.loads(Path(argv[1]).read_text())
    saved = json.loads(
        Path(argv[2] if len(argv) > 2 else Path(__file__).with_name("reference.json")).read_text()
    )
    problems = diff(new, saved)
    print("\n".join(problems[:20]) or "reference matches")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
