#!/usr/bin/env python3
"""Bring status changes made in the Desk into tracker.csv.

Usage: python3 scripts/desk_to_tracker.py --apps <dir> [--versions <json>] [--apply]

<dir> is an ArtifactData out_dir export of the Desk's `apps` collection. A document
counts as changed when updatedAt > syncedAt. Prints every proposed row; writes only
with --apply, through scripts/tracker_append.py. tracker.csv stays the ledger.

  applied   writes the row with the Desk's applied time and, as /outcome does, moves
            the role folder to "2 Submitted/". A folder that
            can't move is printed and the row isn't written
  ghosted   the Desk's own label, skipped
  new       a Desk-only application gets a first row unless it's still saved. A Desk
            document is matched to the ledger by company plus posting URL or requisition
            id, then exact title, then normalized title ("Intern" and "Opportunities"
            dropped), so a retitled copy of a role never becomes a second row
Conflicts (the ledger moved after the Desk's last sync) are printed and skipped.
"""
import datetime
import json
import sys
from pathlib import Path
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parent))
import desk_sync  # noqa: E402
import tracker_append  # noqa: E402

BACK = {"saved": "pending", "applied": "applied", "oa": "oa", "oa_submitted": "oa_submitted", "screen": "interview", "interview": "interview",
        "final": "interview", "offer": "offer", "rejected": "rejected", "withdrawn": "withdrawn"}


def applied_fields(d):
    """Row fields for a Desk move to applied, timed by appliedAt, else the Desk edit."""
    ms = d.get("appliedAt") or d.get("updatedAt")
    when = datetime.datetime.fromtimestamp(ms / 1000, ZoneInfo("America/Los_Angeles"))
    return {"status": "applied", "applied_date": when.strftime("%Y-%m-%d"),
            "applied_at": when.strftime("%Y-%m-%dT%H:%M"), "notes": "desk: marked applied in the Desk"}


def move_to_submitted(path, root=tracker_append.ROOT):
    """Move a pending role folder as /outcome step 2 does; return the new posting_path."""
    parts = Path(path or "").parts
    if len(parts) < 3 or parts[0] != "1 Pending Submission":
        return path
    src = root.joinpath(*parts[:3])
    dst = root.joinpath("2 Submitted", *parts[1:3])
    if not src.exists() or dst.exists():
        raise FileExistsError(f"can't move {src} to {dst}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    src.rename(dst)
    if not any(src.parent.iterdir()):
        src.parent.rmdir()
    return str(Path("2 Submitted", *parts[1:]))


def plan(docs, last, urls=None, store=None):
    """urls and store (applications/apply-urls.json) let a retitled Desk copy of a role match
    the ledger by posting URL or requisition id before falling back to title text."""
    writes, notes = [], []
    for d in docs:
        if not d.get("updatedAt") or (d.get("syncedAt") and d["updatedAt"] <= d["syncedAt"]):
            continue
        key = (d.get("company", ""), d.get("title", ""))
        known = desk_sync.resolve_key(key[0], key[1], d.get("url", ""), last, urls, store)
        if known and known != key:
            notes.append(f"MATCH {key[0]} / {key[1]}: same role as the ledger's {known[1]}")
            key = known
        target = BACK.get(d.get("status"))
        if target is None:
            notes.append(f"SKIP {key[0]} / {key[1]}: Desk status {d.get('status')}")
            continue
        cur = last.get(key)
        if cur is None:
            if target != "pending":
                writes.append(("new", key, {"company": key[0], "role": key[1], "track": d.get("track", ""),
                                            "status": target, "notes": "desk: added in the Desk"}))
            continue
        if cur["status"] == target or (target == "pending"):
            continue
        synced = d.get("syncedAt") or 0
        if (desk_sync.to_ms(cur["last_update"]) or 0) > synced + 86400000:
            notes.append(f"CONFLICT {key[0]} / {key[1]}: ledger {cur['status']} is newer than the Desk's {target}")
            continue
        if target == "applied":
            writes.append(("applied", key, applied_fields(d)))
            continue
        writes.append(("carry", key, {"status": target, "notes": f"desk: moved to {d.get('status')} in the Desk"}))
    return writes, notes


def main(argv):
    if "--apps" not in argv:
        print(__doc__)
        return 2
    versions = desk_sync.load_versions(argv[argv.index("--versions") + 1]) if "--versions" in argv else None
    docs = [v for _, v in desk_sync.load_existing(argv[argv.index("--apps") + 1], versions).values()]
    last = tracker_append.last_rows()
    writes, notes = plan(docs, last, desk_sync.load_urls(), desk_sync.load_store())
    written = 0
    for kind, key, fields in writes:
        print(f"{'WRITE' if '--apply' in argv else 'WOULD WRITE'} {kind} {key[0]} / {key[1]}: {fields.get('status')}")
        if "--apply" in argv:
            if kind == "applied":
                try:
                    fields["posting_path"] = move_to_submitted(last[key].get("posting_path"))
                except FileExistsError as err:
                    notes.append(f"SKIP {key[0]} / {key[1]}: {err}")
                    continue
            if kind == "new":
                tracker_append.new(fields)
            else:
                tracker_append.carry(key[0], key[1], fields)
            written += 1
    for line in notes:
        print(line)
    print(f"{written if '--apply' in argv else len(writes)} rows, {len(notes)} skipped")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
