#!/usr/bin/env python3
"""Plain-assert tests for scripts/desk_sync.py. Run: python3 scripts/test_desk_sync.py"""

import csv
import io
import json
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import desk_sync  # noqa: E402

COLS = "company,role,track,posting_path,date_posted,applied_date,applied_at,resume_variant,status,last_update,source,referral,notes"
SYNCED = 1_800_000_000_000


def rows(text):
    return list(csv.DictReader(io.StringIO(COLS + "\n" + text.strip() + "\n")))


HISTORY = rows("""
Acme,SWE Intern,swe,1 Pending Submission/Acme/SWE Intern/acme.md,,,,resumes/tailored/swe-acme.tex,pending,2026-10-08,,,tailored
Acme,SWE Intern,swe,2 Submitted/Acme/SWE Intern/acme.md,,2026-10-09,2026-10-09T09:30,resumes/tailored/swe-acme.tex,applied,2026-10-09,https://jobs.ashbyhq.com/acme/1,,applied
Acme,SWE Intern,swe,2 Submitted/Acme/SWE Intern/acme.md,,2026-10-09,2026-10-09T09:30,resumes/tailored/swe-acme.tex,oa,2026-10-20,,,oa invite
Beta,PM Intern,pm,1 Pending Submission/Beta/PM Intern/beta.md,,,,resumes/tailored/pm-beta.tex,pending,2026-11-01,,,tailored
Gamma,Data Intern,swe,3 Archived/Gamma/Data Intern/g.md,,,,,withdrawn,2026-10-15,,,closed posting
""")


def test_one_doc_per_application_with_stable_id():
    apps = desk_sync.build_apps(HISTORY, {}, SYNCED)
    assert len(apps) == 3
    again = desk_sync.build_apps(HISTORY, {}, SYNCED + 5)
    assert set(apps) == set(again)
    assert desk_sync.app_id("Acme", "SWE Intern") in apps
    print("ok one doc per (company, role), stable ids")


def test_status_events_and_times():
    a = desk_sync.build_apps(HISTORY, {}, SYNCED)[desk_sync.app_id("Acme", "SWE Intern")]
    assert a["status"] == "oa" and a["furthest"] == "oa"
    assert [e["status"] for e in a["events"]] == ["saved", "applied", "oa"]
    assert a["events"][1]["from"] == "saved"
    assert a["appliedAt"] == desk_sync.to_ms("2026-10-09T09:30")
    assert a["firstResponseAt"] == desk_sync.to_ms("2026-10-20")
    assert "closedAt" not in a
    assert a["url"] == "https://jobs.ashbyhq.com/acme/1"
    assert a["resume"] == "tailored" and a["variant"] == "resumes/tailored/swe-acme.tex"
    assert a["folder"] == "2 Submitted/Acme/SWE Intern"
    assert a["notes"] == "oa invite"
    print("ok status history, appliedAt, firstResponseAt, url, variant, folder")


def test_pending_and_withdrawn():
    apps = desk_sync.build_apps(HISTORY, {}, SYNCED)
    beta = apps[desk_sync.app_id("Beta", "PM Intern")]
    assert beta["status"] == "saved" and "appliedAt" not in beta
    assert beta["tags"] == ["pm", "ready-to-submit"] and beta["family"] == "pm"
    gamma = apps[desk_sync.app_id("Gamma", "Data Intern")]
    assert gamma["status"] == "withdrawn" and gamma["closedAt"] == desk_sync.to_ms("2026-10-15")
    assert "ready-to-submit" not in gamma["tags"] and gamma["furthest"] == "saved"
    print("ok pending -> saved + ready-to-submit; withdrawn closes")


def test_url_from_apply_urls():
    urls = {"Beta/PM Intern": "https://job-boards.greenhouse.io/beta/jobs/9"}
    beta = desk_sync.build_apps(HISTORY, urls, SYNCED)[desk_sync.app_id("Beta", "PM Intern")]
    assert beta["url"] == "https://job-boards.greenhouse.io/beta/jobs/9"
    print("ok url from apply-urls.json")


def test_desk_edits_are_never_overwritten():
    apps = desk_sync.build_apps(HISTORY, {}, SYNCED)
    acme, beta = desk_sync.app_id("Acme", "SWE Intern"), desk_sync.app_id("Beta", "PM Intern")
    existing = {
        acme: (4, {"syncedAt": SYNCED - 10, "updatedAt": SYNCED - 10}),  # untouched since last sync
        beta: (7, {"syncedAt": SYNCED - 10, "updatedAt": SYNCED - 1}),   # edited in the Desk
    }
    with tempfile.TemporaryDirectory() as d:
        writes, skipped = desk_sync.plan_writes(apps, existing, d)
        by_id = {w["doc_id"]: w for w in writes}
        assert by_id[acme]["if_version"] == 4
        assert beta not in by_id and skipped == ["Beta | PM Intern"]
        gamma = by_id[desk_sync.app_id("Gamma", "Data Intern")]
        assert "if_version" not in gamma
        doc = json.loads(Path(gamma["file_path"]).read_text())
        assert doc["company"] == "Gamma"
        assert json.loads((Path(d) / "writes-1.json").read_text()) == writes
    print("ok Desk-edited docs skipped, others pinned to their version")


def test_real_tracker():
    if not (ROOT / "applications" / "tracker.csv").exists():
        print("skip no applications/tracker.csv yet")
        return
    with open(ROOT / "applications" / "tracker.csv", newline="") as f:
        real = list(csv.DictReader(f))
    apps = desk_sync.build_apps(real, desk_sync.load_urls(), SYNCED)
    keys = {(r["company"].strip(), r["role"].strip()) for r in real}
    assert len(apps) == len(keys)
    last = {}
    for r in real:
        last[(r["company"].strip(), r["role"].strip())] = r["status"].strip()
    for (c, role), status in last.items():
        assert apps[desk_sync.app_id(c, role)]["status"] == desk_sync.STATUS[status], (c, role)
    print(f"ok real tracker: {len(apps)} applications, statuses match the last row")


def test_retitled_row_folds_into_one_application():
    dup = rows("""
Microsoft,"Software Engineer, Teamwork Experiences Internship Opportunities",swe,2 Submitted/Microsoft/SWE/m.md,,2026-11-04,2026-11-04T13:34,resumes/tailored/swe-ms.tex,applied,2026-11-04,,,applied
Microsoft,"Software Engineer Intern, Teamwork Experiences",,,,,,,applied,2026-11-09,,,desk: added in the Desk
""")
    apps = desk_sync.build_apps(dup, {}, SYNCED)
    assert len(apps) == 1, len(apps)
    print("ok the two Microsoft titles collapse to one Desk application")


def test_versions_pin_writes_and_missing_versions_do_not_break():
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp)
        (t / "tabc.json").write_text(json.dumps({"id": "tabc", "syncedAt": 5, "updatedAt": 5}))
        vf = t / "v.json"
        vf.write_text(json.dumps([{"doc_id": "tabc", "version": "v7"}]))
        got = desk_sync.load_existing(str(t), desk_sync.load_versions(str(vf)))
        assert got["tabc"][0] == "v7"
        assert desk_sync.load_existing(str(t))["tabc"][0] is None
    print("ok versions come from the list output")


def test_oa_submitted_sits_between_oa_and_screen():
    hist = HISTORY + rows("""
Acme,SWE Intern,swe,2 Submitted/Acme/SWE Intern/acme.md,,2026-10-09,2026-10-09T09:30,resumes/tailored/swe-acme.tex,oa_submitted,2026-10-22,,,finished the test
""")
    a = desk_sync.build_apps(hist, {}, SYNCED)[desk_sync.app_id("Acme", "SWE Intern")]
    assert a["status"] == "oa_submitted" and a["furthest"] == "oa_submitted"
    assert [e["status"] for e in a["events"]] == ["saved", "applied", "oa", "oa_submitted"]
    assert "closedAt" not in a
    assert desk_sync.RANK["oa"] < desk_sync.RANK["oa_submitted"] < desk_sync.RANK["screen"]
    print("ok oa_submitted ranks between oa and screen and stays open")


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"all {len(tests)} test groups passed")
