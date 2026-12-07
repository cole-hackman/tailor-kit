#!/usr/bin/env python3
"""Tests for scripts/parsed-diff.py with the fixture identity. Run: python3 scripts/test_parsed_diff.py"""
import importlib.util
import sys
from pathlib import Path

spec = importlib.util.spec_from_file_location("pd", Path(__file__).with_name("parsed-diff.py"))
pd = importlib.util.module_from_spec(spec)
spec.loader.exec_module(pd)

RESUME = """Testy Fixture
Portland, OR | 555-0100 | fixture.test@example.com | linkedin.com/in/example
Experience
Acme Tools, Software Engineering Intern
"""
PACKET = {"fields": [{"id": "email", "value": "fixture.test@example.com"}, {"id": "phone", "value": "555-0100"},
                     {"id": "name", "value": "Testy Fixture"}]}


def f(fid, value, ftype="text", label=None):
    return {"id": fid, "label": label or fid, "type": ftype, "value": value}


CLEAN = [f("email", "fixture.test@example.com", "email"), f("phone", "(555) 0100", "phone"), f("name", "Testy Fixture"),
         f("org", "Acme Tools"), f("resume", "AVERY.PDF", "file"), f("blank", "")]
CASES = [
    ("clean form passes, phone format ignored", CLEAN, []),
    ("changed field caught", [f("name", "Testy Fixtur")], ["CHANGED"]),
    ("parser value absent from the resume caught", [f("org", "Globex Corporation")], ["ABSENT"]),
    ("planted title not on the resume caught", [f("title", "Senior Staff Engineer")], ["ABSENT"]),
    ("missing packet value caught", [f("email", "", "email")], ["MISSING"]),
    ("resume-derived location passes", [f("location", "Portland, OR", "location")], []),
]
bad = 0
for name, fields, want in CASES:
    got = [x.split()[0] for x in pd.diff({"dump": fields}, RESUME, PACKET)]
    ok = got == want
    print(("ok  " if ok else "FAIL") + " " + name + ("" if ok else f" got {got}"))
    bad += not ok
print(f"\n{len(CASES) - bad}/{len(CASES)} cases as expected")
sys.exit(1 if bad else 0)
