#!/usr/bin/env python3
"""Append one row to applications/tracker.csv under a lock. Every tracker write uses this.

Usage:
  python3 scripts/tracker_append.py carry "<company>" "<role>" field=value [field=value ...]
      Copy the application's last row, apply the fields, set last_update to today
      unless given, and append. Fails if the application has no row.
  python3 scripts/tracker_append.py new company=... role=... track=... status=pending [...]
      Append a first row. Fails if the application already has one.
  python3 scripts/tracker_append.py show "<company>" "<role>"
      Print the application's current row as JSON.

Add --dry-run to print the row without writing. tracker.csv stays append-only with its
13 columns, and the last row per (company, role) is current. Two sessions can write
within minutes of each other, so the read and the append happen inside one exclusive
lock on applications/.tracker.lock. Importable: append_row(), carry(), last_rows().
"""
import csv
import datetime
import fcntl
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TRACKER = ROOT / "applications" / "tracker.csv"
STATUSES = {"pending", "applied", "oa", "oa_submitted", "interview", "offer", "accepted", "declined", "rejected", "withdrawn"}
FIELDS = ["company", "role", "track", "posting_path", "date_posted", "applied_date", "applied_at",
          "resume_variant", "status", "last_update", "source", "referral", "notes"]


class TrackerError(Exception):
    pass


class locked:
    """Exclusive lock beside the tracker, held across the read and the append."""

    def __init__(self, path):
        self.lock = Path(path).with_name(".tracker.lock")

    def __enter__(self):
        self.f = open(self.lock, "w")
        fcntl.flock(self.f, fcntl.LOCK_EX)
        return self

    def __exit__(self, *exc):
        fcntl.flock(self.f, fcntl.LOCK_UN)
        self.f.close()


def read_rows(path):
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != FIELDS:
            raise TrackerError(f"unexpected header: {reader.fieldnames}")
        return list(reader)


def last_rows(path=TRACKER):
    """{(company, role): last row}."""
    return {(r["company"], r["role"]): r for r in read_rows(path)}


def _check(row):
    extra = set(row) - set(FIELDS)
    if extra:
        raise TrackerError(f"unknown columns: {sorted(extra)}")
    for need in ("company", "role", "status"):
        if not row.get(need):
            raise TrackerError(f"{need} is required")
    if row["status"] not in STATUSES:
        raise TrackerError(f"unknown status {row['status']!r}")
    for k, v in row.items():
        if "\n" in (v or "") or "\r" in (v or ""):
            raise TrackerError(f"line break in {k}")


def _write(row, path):
    raw = Path(path).read_bytes()
    with open(path, "a", newline="") as f:
        if raw and not raw.endswith(b"\n"):
            f.write("\r\n")
        csv.DictWriter(f, FIELDS).writerow(row)  # csv's default CRLF, as the file has
        f.flush()
        os.fsync(f.fileno())


def today():
    return datetime.date.today().isoformat()


def new(fields, path=TRACKER, dry_run=False):
    row = {k: "" for k in FIELDS} | {"last_update": today()} | fields
    _check(row)
    with locked(path):
        if (row["company"], row["role"]) in last_rows(path):
            raise TrackerError(f"{row['company']} / {row['role']} already has a row; use carry")
        if not dry_run:
            _write(row, path)
    return row


def carry(company, role, fields, path=TRACKER, dry_run=False):
    with locked(path):
        cur = last_rows(path).get((company, role))
        if cur is None:
            raise TrackerError(f"no row for {company} / {role}")
        row = dict(cur) | {"last_update": today()} | fields
        _check(row)
        if not dry_run:
            _write(row, path)
    return row


def parse(pairs):
    out = {}
    for p in pairs:
        if "=" not in p:
            raise TrackerError(f"expected field=value, got {p!r}")
        k, v = p.split("=", 1)
        out[k] = v
    return out


def main(argv):
    dry = "--dry-run" in argv
    argv = [a for a in argv if a != "--dry-run"]
    if not argv:
        print(__doc__)
        return 2
    cmd = argv[0]
    try:
        if cmd == "show":
            print(json.dumps(last_rows().get((argv[1], argv[2])), indent=1))
            return 0
        if cmd == "carry":
            row = carry(argv[1], argv[2], parse(argv[3:]), dry_run=dry)
        elif cmd == "new":
            row = new(parse(argv[1:]), dry_run=dry)
        else:
            print(__doc__)
            return 2
    except (TrackerError, IndexError) as e:
        print(f"tracker_append: {e}", file=sys.stderr)
        return 1
    print(("DRY RUN " if dry else "appended ") + json.dumps(row))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
