#!/usr/bin/env python3
"""Tests for scripts/assessments.py on a temp file. Run: python3 scripts/test_assessments.py"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import assessments as a  # noqa: E402

P = Path(tempfile.mkdtemp()) / "assessments.csv"
base = {"company": "Acme", "role": "Intern", "status": "invited", "source": "invite 11-04"}


def raises(row):
    try:
        a.write(row, P)
    except ValueError:
        return True
    return False


a.write(base | {"platform": "HackerRank"}, P)
a.write(a.current(P)[("Acme", "Intern")] | {"status": "submitted"}, P)
CASES = [
    ("append keeps history", len(a.read(P)) == 2),
    ("last row is current and carries fields",
     a.current(P)[("Acme", "Intern")]["status"] == "submitted"
     and a.current(P)[("Acme", "Intern")]["platform"] == "HackerRank"),
    ("no source fails", raises({"company": "A", "role": "B", "status": "invited"})),
    ("unknown status fails", raises(base | {"status": "done"})),
    ("unknown column fails", raises(base | {"score": "9"})),
]
bad = 0
for name, ok in CASES:
    print(("ok  " if ok else "FAIL") + " " + name)
    bad += not ok
print(f"\n{len(CASES) - bad}/{len(CASES)} cases as expected")
sys.exit(1 if bad else 0)
