"""Verify numerical results in the portable reproduction export."""

from pathlib import Path
import json, math
from casework import investigate


def agrees(a, b):
    if type(a) == float and type(b) == float:
        return math.isclose(a, b, rel_tol=1e-10, abs_tol=1e-12)
    if type(a) != type(b):
        return False
    if isinstance(a, dict):
        return a.keys() == b.keys() and all(agrees(a[k], b[k]) for k in a)
    if isinstance(a, list):
        return len(a) == len(b) and all(agrees(x, y) for x, y in zip(a, b))
    return a == b


if __name__ == "__main__":
    root = Path(__file__).resolve().parents[1]
    case = json.loads((root / "inputs/case.json").read_bytes())
    expected = json.loads((root / "results/analyses.json").read_bytes())
    if not agrees(investigate(case)["analyses"], expected):
        raise SystemExit("Replay mismatch")
    print("Replay matched", len(expected), "analyses")
