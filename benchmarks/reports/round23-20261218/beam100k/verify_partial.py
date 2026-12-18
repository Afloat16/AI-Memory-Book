"""Recompute a conservative range, never a leaderboard score."""
import json
import math
from pathlib import Path
import sys

here = Path(__file__).resolve().parent
sys.path.insert(0, str(here.parents[1] / "round22-20261218" / "beam100k"))
from verify import recompute

o = json.loads((here / "partial.json").read_bytes())
items = o["records"]
positions = [i["index"] for i in items]
if len(items) != 374 or sorted(set(positions)) != positions or min(positions) < 0 or max(positions) >= 400:
    raise ValueError("position check")
if sum(len(i["verdict_sha256"]) for i in items) != 807 or any(i["parse_failures"] for i in items):
    raise ValueError("judgment counts")
values = [recompute(i) for i in items]
if not all(math.isclose(i["nugget_score"], v, abs_tol=1e-12) for i, v in zip(items, values, strict=True)):
    raise ValueError("score check")
low = 100 * math.fsum(values) / 400
high = low + 100 * (400 - len(items)) / 400
if not math.isclose(o["lower"], low) or not math.isclose(o["upper"], high):
    raise ValueError("range")
print(f"Unresolved items: {400-len(items)}. Endpoints: {low:.6f} and {high:.6f}")
