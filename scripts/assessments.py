#!/usr/bin/env python3
"""OA tracker: applications/assessments.csv, append-only. The last row per (company, role) is current.

Usage:
  python3 scripts/assessments.py add "<company>" "<role>" field=value [...]
  python3 scripts/assessments.py update "<company>" "<role>" field=value [...]
  python3 scripts/assessments.py list [--open]

Columns: company, role, platform, received, due, time_limit, status, source.
status is invited, started, submitted or expired. received and due are YYYY-MM-DD or
YYYY-MM-DDTHH:MM with a UTC offset if the invite gives one. Due dates, time limits and
rules come only from the invite, never estimated: leave them blank until you have it.
source names the invite (sender, date, subject). tracker.csv keeps its `oa` status.
"""
import csv
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tracker_append  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STORE = ROOT / "applications" / "assessments.csv"
FIELDS = ["company", "role", "platform", "received", "due", "time_limit", "status", "source"]
STATUSES = {"invited", "started", "submitted", "expired"}


def read(path=STORE):
    if not Path(path).exists():
        return []
    with open(path, newline="") as f:
        return list(csv.DictReader(f))


def current(path=STORE):
    return {(r["company"], r["role"]): r for r in read(path)}


def write(row, path=STORE):
    extra = set(row) - set(FIELDS)
    if extra:
        raise ValueError(f"unknown columns: {sorted(extra)}")
    if not row.get("company") or not row.get("role"):
        raise ValueError("company and role are required")
    if row.get("status") not in STATUSES:
        raise ValueError(f"status must be one of {sorted(STATUSES)}")
    if not row.get("source"):
        raise ValueError("source is required: name the invite or your note")
    with tracker_append.locked(path):
        fresh = not Path(path).exists()
        with open(path, "a", newline="") as f:
            w = csv.DictWriter(f, FIELDS)
            if fresh:
                w.writeheader()
            w.writerow({k: row.get(k, "") for k in FIELDS})


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    cmd = argv[0]
    if cmd == "list":
        for r in current().values():
            if "--open" in argv and r["status"] not in ("invited", "started"):
                continue
            print(f"{r['status']:10} {r['due'] or 'no due date':17} {r['company']} | {r['role']} | {r['platform']}")
        return 0
    try:
        fields = tracker_append.parse(argv[3:])
        key = (argv[1], argv[2])
        cur = current().get(key)
        if cmd == "add":
            if cur:
                raise ValueError("already recorded; use update")
            write({"company": key[0], "role": key[1], "status": "invited"} | fields)
        elif cmd == "update":
            if not cur:
                raise ValueError("no row yet; use add")
            write(dict(cur) | fields)
        else:
            print(__doc__)
            return 2
    except (ValueError, IndexError, tracker_append.TrackerError) as e:
        print(f"assessments: {e}", file=sys.stderr)
        return 1
    print("recorded", key)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
