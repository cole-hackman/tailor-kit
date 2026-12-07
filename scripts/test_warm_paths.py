#!/usr/bin/env python3
"""Tests for scripts/warm_paths.py on a fixture CSV. No network.
Run: python3 scripts/test_warm_paths.py"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import warm_paths as w  # noqa: E402

CSV = """Notes:
"When exporting your connection data..."

First Name,Last Name,URL,Email Address,Company,Position,Connected On
Testy,Fixture,https://www.linkedin.com/in/example,,Siemens Digital Industries Software,Engineer,01 Jan 2026
Ada,Example,https://www.linkedin.com/in/example2,,Stealth Startup,Founder,01 Jan 2026
Bo,Example,https://www.linkedin.com/in/example3,,Epic Games,Artist,01 Jan 2026
Cy,Example,https://www.linkedin.com/in/example4,,Loopio,PM,01 Jan 2026
"""
f = Path(tempfile.mkdtemp()) / "Connections.csv"
f.write_text(CSV)
people = w.read_connections(f)
goals = {"Siemens": ["Intern"], "Stealth Startup": ["Intern"], "Epic Systems": ["Intern"], "Loop": ["Intern"], "Acme": []}
strict = w.join(people, goals)
loose = w.join(people, goals, include_weak=True)
CASES = [
    ("planted connection found through filler words", strict.get("Siemens", {}).get("people", [{}])[0].get("name") == "Testy Fixture"),
    ("generic company name doesn't match", "Stealth Startup" not in strict),
    ("Epic Systems isn't Epic Games by default", "Epic Systems" not in strict),
    ("the Epic match shows only as weak", loose.get("Epic Systems", {}).get("people", [{}])[0].get("tier") == "weak"),
    ("no substring match: Loop vs Loopio", "Loop" not in loose),
    ("company with no one stays out", "Acme" not in loose),
]
bad = 0
for name, ok in CASES:
    print(("ok  " if ok else "FAIL") + " " + name)
    bad += not ok
print(f"\n{len(CASES) - bad}/{len(CASES)} cases as expected")
sys.exit(1 if bad else 0)
