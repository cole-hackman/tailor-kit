#!/usr/bin/env python3
"""Tests for scripts/desk_to_tracker.py. Run: python3 scripts/test_desk_to_tracker.py"""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import desk_to_tracker as d  # noqa: E402

LAST = {("Acme", "PM"): {"status": "applied", "last_update": "2026-11-01"},
        ("Beta", "SWE"): {"status": "pending", "last_update": "2026-11-01"},
        ("Gamma", "SWE"): {"status": "applied", "last_update": "2027-01-01"}}
T = 1793700000000


def doc(co, role, status, updated=T + 5, synced=T):
    return {"company": co, "title": role, "status": status, "updatedAt": updated, "syncedAt": synced}


def run(*docs):
    return d.plan(list(docs), LAST)


def moved():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        role = root / "1 Pending Submission" / "Beta" / "SWE"
        role.mkdir(parents=True)
        (role / "posting.md").write_text("x")
        path = d.move_to_submitted("1 Pending Submission/Beta/SWE/posting.md", root)
        return (path == "2 Submitted/Beta/SWE/posting.md"
                and (root / path).exists() and not (root / "1 Pending Submission" / "Beta").exists())


def blocked():
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        (root / "1 Pending Submission" / "Beta" / "SWE").mkdir(parents=True)
        (root / "2 Submitted" / "Beta" / "SWE").mkdir(parents=True)
        try:
            d.move_to_submitted("1 Pending Submission/Beta/SWE/posting.md", root)
        except FileExistsError:
            return True
        return False


MS_A = "Software Engineer, Teamwork Experiences Internship Opportunities"
MS_B = "Software Engineer Intern, Teamwork Experiences"
MS_LAST = {("Microsoft", MS_A): {"status": "applied", "last_update": "2026-11-01", "posting_path": "",
                                 "source": "https://apply.careers.microsoft.com/careers/job/1970393556633331"},
           ("Microsoft", "Product Manager Intern"): {"status": "pending", "last_update": "2026-11-04"}}


def ms(title, status="applied", url=""):
    return d.plan([dict(doc("Microsoft", title, status), url=url)], MS_LAST)


CASES = [
    ("the two Microsoft titles collapse to one (no row written)", ms(MS_B)[0] == []
     and "MATCH" in ms(MS_B)[1][0]),
    ("retitled Desk copy matches by posting URL", ms("Totally Different Title", url=
        "https://apply.careers.microsoft.com/careers/job/1970393556633331?utm_x=1")[0] == []),
    ("a retitled copy that moves status carries on the ledger's title",
     ms(MS_B, "oa")[0][0][1] == ("Microsoft", MS_A)),
    ("a different Microsoft role is still new", ms("Hardware Engineer Intern")[0][0][0] == "new"),
    ("applied twice in a row stays at no changes", ms(MS_B)[0] == [] and ms(MS_B)[0] == []),
    ("unchanged doc writes nothing", run(doc("Acme", "PM", "interview", updated=T)) == ([], [])),
    ("Desk move becomes a carry", run(doc("Acme", "PM", "screen"))[0][0][2]["status"] == "interview"),
    ("same status writes nothing", run(doc("Acme", "PM", "applied")) == ([], [])),
    ("applied writes a dated row", run(dict(doc("Beta", "SWE", "applied"), appliedAt=T))[0][0][0] == "applied"
     and run(dict(doc("Beta", "SWE", "applied"), appliedAt=T))[0][0][2]["applied_date"] == "2026-11-03"),
    ("applied moves the role folder", moved()),
    ("an occupied target blocks the move", blocked()),
    ("newer ledger row is a conflict", "CONFLICT" in run(doc("Gamma", "SWE", "rejected"))[1][0]),
    ("ghosted is skipped", "SKIP" in run(doc("Acme", "PM", "ghosted"))[1][0]),
    ("Desk-only saved role stays out", run(doc("New", "PM", "saved")) == ([], [])),
    ("Desk-only applied role gets a first row", run(doc("New", "PM", "oa"))[0][0][0] == "new"),
]
bad = 0
for name, ok in CASES:
    print(("ok  " if ok else "FAIL") + " " + name)
    bad += not ok
print(f"\n{len(CASES) - bad}/{len(CASES)} cases as expected")
sys.exit(1 if bad else 0)
