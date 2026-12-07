#!/usr/bin/env python3
"""Tests for scripts/tracker_append.py, on a temp copy of the header only.

Run: python3 scripts/test_tracker_append.py
"""
import csv
import multiprocessing
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tracker_append as t  # noqa: E402


def fresh():
    p = Path(tempfile.mkdtemp()) / "tracker.csv"
    p.write_text(",".join(t.FIELDS) + "\n")
    t.new({"company": "Acme", "role": "Intern", "track": "pm", "status": "pending"}, p)
    return p


def worker(args):
    path, i = args
    t.carry("Acme", "Intern", {"notes": f"n{i}"}, path)


def raises(fn):
    try:
        fn()
    except t.TrackerError:
        return True
    return False


def check_parallel():
    p = fresh()
    with multiprocessing.Pool(8) as pool:
        pool.map(worker, [(p, i) for i in range(64)])
    rows = list(csv.reader(open(p)))
    return len(rows) == 66 and all(len(r) == 13 for r in rows)


def check_carry():
    p = fresh()
    r = t.carry("Acme", "Intern", {"status": "applied", "applied_date": "2026-11-05"}, p)
    return r["track"] == "pm" and t.last_rows(p)[("Acme", "Intern")]["status"] == "applied"


def check_missing_newline():
    p = fresh()
    p.write_bytes(p.read_bytes().rstrip(b"\r\n"))
    t.carry("Acme", "Intern", {"status": "applied"}, p)
    rows = list(csv.reader(open(p, newline="")))
    return len(rows) == 3 and all(len(r) == 13 for r in rows)


CASES = [
    ("64 parallel writers lose no row", check_parallel),
    ("carry keeps earlier fields", check_carry),
    ("a file with no final newline stays well formed", check_missing_newline),
    ("carry on an unknown application fails", lambda: raises(lambda: t.carry("No", "Row", {}, fresh()))),
    ("new on an existing application fails", lambda: raises(
        lambda: t.new({"company": "Acme", "role": "Intern", "status": "pending"}, fresh()))),
    ("unknown status fails", lambda: raises(lambda: t.carry("Acme", "Intern", {"status": "maybe"}, fresh()))),
    ("unknown column fails", lambda: raises(lambda: t.carry("Acme", "Intern", {"salary": "1"}, fresh()))),
    ("line break in a note fails", lambda: raises(lambda: t.carry("Acme", "Intern", {"notes": "a\nb"}, fresh()))),
]


def main():
    bad = 0
    for name, fn in CASES:
        ok = fn()
        print(("ok  " if ok else "FAIL") + " " + name)
        bad += not ok
    print(f"\n{len(CASES) - bad}/{len(CASES)} cases as expected")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
