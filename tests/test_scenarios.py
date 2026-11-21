"""Data-driven regression: every CSV in tests/scenarios is replayed burst by burst.
Adding a new scenario file adds new regression coverage without writing code."""
import csv
from pathlib import Path
import pytest
from pyrepeater import Repeater, Result

SCENARIOS = sorted((Path(__file__).parent / "scenarios").glob("*.csv"))


def load(path):
    rows = [r for r in csv.reader(line for line in path.read_text().splitlines() if line and not line.startswith("#"))]
    return [(int(t), int(s), int(src), int(tg), bool(int(e)), int(cc), exp) for t, s, src, tg, e, cc, exp in rows]


@pytest.mark.req("REQ-01", "REQ-02", "REQ-03", "REQ-05", "REQ-08")
@pytest.mark.parametrize("path", SCENARIOS, ids=[p.stem for p in SCENARIOS])
def test_scenario(path):
    r = Repeater()
    failures = []
    for i, (t, slot, src, tg, emergency, cc, expected) in enumerate(load(path), start=1):
        got = r.burst(slot, src, tg, t, emergency=emergency, cc=cc)
        if got != Result[expected]:
            failures.append(f"step {i} t={t}ms slot {slot} radio {src}: expected {expected}, got {got.name}")
    assert not failures, "\n".join(failures)
