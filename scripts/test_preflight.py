#!/usr/bin/env python3
"""Tests for scripts/preflight.py and liveness URL parsing, on temp fixtures with no
network. Run: python3 scripts/test_preflight.py"""
import datetime
import json
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import liveness  # noqa: E402
import preflight  # noqa: E402
import tracker_append as t  # noqa: E402

TODAY = datetime.date(2026, 11, 5)
REL = "1 Pending Submission/Acme/PM Intern"


def stage(posting="We build things.", status="pending", packet=None, extra=()):
    root = Path(tempfile.mkdtemp())
    tr = root / "tracker.csv"
    tr.write_text(",".join(t.FIELDS) + "\r\n")
    t.new({"company": "Acme", "role": "PM Intern", "status": status, "posting_path": f"{REL}/PM Intern.md"}, tr)
    for row in extra:
        t.new(row, tr)
    (root / REL).mkdir(parents=True)
    (root / REL / "PM Intern.md").write_text(posting)
    if packet:
        (root / REL / "packet.json").write_text(json.dumps(packet))
    return root, tr


def run(root, tr, **kw):
    return preflight.run(REL, network=False, tracker=tr, today=TODAY, root=root,
                         urls={"Acme/PM Intern": {"posting_url": "https://x"}}, **kw)


def clear():
    s, a = run(*stage())
    return not s and not a


def not_pending():
    s, _ = run(*stage(status="applied"))
    return any("not pending" in x for x in s)


def duplicate():
    other = {"company": "ACME, ", "role": "PM Intern", "status": "applied", "applied_date": "2026-10-01"}
    s, _ = run(*stage(extra=[other]))
    return any("already sent" in x for x in s)


def recent():
    other = {"company": "Acme", "role": "SWE Intern", "status": "applied", "applied_date": "2026-11-01"}
    s, a = run(*stage(extra=[other]))
    return not s and any("recent application" in x for x in a)


def limit():
    other = {"company": "Acme", "role": "SWE Intern", "status": "applied", "applied_date": "2026-11-01"}
    root, tr = stage(extra=[other])
    s, _ = run(root, tr, limits=[{"company": "Acme", "max": 1, "days": 30}])
    return any("limit full" in x for x in s)


def knockout():
    _, a = run(*stage(posting="Must be a U.S. citizen.\nWe will not sponsor visas.\nCome build."))
    lines = [x for x in a if x.startswith("knock-out")]
    return len(lines) == 2 and not any("Come build" in x for x in lines)


def required():
    p = {"fields": [{"label": "Address", "required": True, "status": "ask"},
                    {"label": "Pronouns", "required": False, "status": "ask"}]}
    s, _ = run(*stage(packet=p))
    return len(s) == 1 and "Address" in s[0]


def urls():
    e = liveness.endpoint
    return (e("https://job-boards.greenhouse.io/acme/jobs/123456")[0] == "greenhouse"
            and e("https://jobs.lever.co/acme/" + "a" * 8 + "-1111-2222-3333-" + "b" * 12)[0] == "lever"
            and e("https://jobs.ashbyhq.com/acme/" + "a" * 8 + "-1111-2222-3333-" + "b" * 12 + "/application")[0] == "ashby"
            and e("https://hp.wd5.myworkdayjobs.com/en-US/ExternalCareerSite/job/Texas/Intern_123")[1]
            == "https://hp.wd5.myworkdayjobs.com/wday/cxs/hp/ExternalCareerSite/job/Texas/Intern_123"
            and e("https://www.example.com/careers/1") is None)


CASES = [("clean role clears", clear), ("non-pending role stops", not_pending),
         ("same role already sent stops", duplicate), ("other recent role asks", recent),
         ("full company limit stops", limit), ("knock-out lines are quoted", knockout),
         ("required ask stops, optional ask doesn't", required), ("posting URLs map to endpoints", urls)]
bad = 0
for name, fn in CASES:
    ok = fn()
    print(("ok  " if ok else "FAIL") + " " + name)
    bad += not ok
print(f"\n{len(CASES) - bad}/{len(CASES)} cases as expected")
sys.exit(1 if bad else 0)
