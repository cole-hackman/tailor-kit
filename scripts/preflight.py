#!/usr/bin/env python3
"""Checks that run before /fill opens a form. Reads only; never touches a form.

Usage: python3 scripts/preflight.py "<role folder>" [--no-network]

STOP lines end the /fill run:
  - the application isn't pending, or the company+role was already sent
  - the posting is closed
  - a company limit is full (config/company-limits.json, mirroring the Desk's
    reapplyRules)
  - a required packet field still has status ask or eligibility
ASK lines go to you with the packet:
  - another application to this company in the last 30 days
  - knock-out language in the posting (citizenship, clearance, sponsorship, degree
    timing, GPA floors, on-site days). Lines are quoted, never answered from here.
Prints PREFLIGHT CLEAR, PREFLIGHT ASK or PREFLIGHT STOP. Exits 1 on STOP.
Duplicate, knock-out and sweep ideas follow career-ops modes/apply.md 5, 5b, 7b
(commit ff56c249; see docs/third-party/career-ops-NOTICE.md).
"""
import datetime
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import liveness  # noqa: E402
import tracker_append  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
URLS = ROOT / "applications" / "apply-urls.json"
LIMITS = ROOT / "config" / "company-limits.json"
SENT = {"applied", "oa", "oa_submitted", "interview", "offer", "rejected"}
KNOCKOUT = re.compile(
    r"(u\.?s\.? citizen|citizenship|security clearance|\bclearance\b|\bITAR\b|export control"
    r"|sponsor|authorized to work|work authorization|right to work"
    r"|graduat\w+ (date|between|in|by|before|after)|expected graduation|returning to school|return to school"
    r"|currently enrolled|must be (a )?(junior|senior|rising)|master'?s|\bph\.?d"
    r"|minimum gpa|gpa of|\bgpa\b.{0,12}\d\.\d|\d\.\d.{0,12}\bgpa\b"
    r"|days? (a|per) week|on-?site|in[- ]office|relocat\w+)", re.I)


def norm_co(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def posting_text(folder):
    skip = {"packet.md", "Application_Answers.md"}
    return "\n".join(p.read_text(errors="ignore") for p in sorted(folder.glob("*.md")) if p.name not in skip)


def knockouts(text):
    seen, out = set(), []
    for line in text.splitlines():
        if KNOCKOUT.search(line):
            s = re.sub(r"\s+", " ", line).strip(" -*•")[:200]
            if s.lower() not in seen:
                seen.add(s.lower())
                out.append(s)
    return out


def run(rel, network=True, tracker=tracker_append.TRACKER, today=None, root=ROOT, urls=None, limits=None):
    today = today or datetime.date.today()
    stops, asks = [], []
    folder = root / rel
    parts = Path(rel).parts
    rows = tracker_append.read_rows(tracker)
    cur = tracker_append.last_rows(tracker)
    mine = [r for r in cur.values() if r["posting_path"].startswith(rel + "/")]
    company = mine[0]["company"] if mine else (parts[1] if len(parts) > 1 else "")
    if not mine:
        asks.append("no tracker row points at this folder")
    for r in mine:
        if r["status"] != "pending":
            stops.append(f"tracker status is {r['status']}, not pending: {r['company']} / {r['role']}")
    roles = {norm_co(r["role"]) for r in mine}
    co = norm_co(company)
    window = datetime.timedelta(days=30)
    sent = []
    for r in cur.values():
        if norm_co(r["company"]) != co or r["status"] not in SENT:
            continue
        if norm_co(r["role"]) in roles:
            stops.append(f"already sent: {r['company']} / {r['role']} ({r['status']}, {r['applied_date']})")
        sent.append(r)
    recent = [r for r in sent if r["applied_date"][:10] and
              today - datetime.date.fromisoformat(r["applied_date"][:10]) <= window]
    for r in recent:
        asks.append(f"recent application to {r['company']}: {r['role']} on {r['applied_date']}")
    limit_rules = limits if limits is not None else (json.loads(LIMITS.read_text()) if LIMITS.exists() else [])
    for rule in limit_rules:
        if norm_co(rule["company"]) == co:
            span = datetime.timedelta(days=rule["days"])
            n = sum(1 for r in sent if r["applied_date"][:10] and
                    today - datetime.date.fromisoformat(r["applied_date"][:10]) <= span)
            if n >= rule["max"]:
                stops.append(f"{rule['company']} limit full: {n} of {rule['max']} in {rule['days']} days")
    urlmap = urls if urls is not None else (json.loads(URLS.read_text()) if URLS.exists() else {})
    entry = urlmap.get("/".join(parts[1:])) or {}
    url = entry.get("posting_url") or entry.get("apply_url")
    if not url:
        asks.append("no apply URL on file")
    elif network:
        state, why = liveness.check(url)
        if state == "expired":
            stops.append(f"posting closed: {why} ({url})")
        elif state == "unknown":
            asks.append(f"couldn't confirm the posting is live: {why}")
    packet = folder / "packet.json"
    if packet.exists():
        for f in json.loads(packet.read_text()).get("fields", []):
            if f.get("required") and f.get("status") in ("ask", "eligibility"):
                stops.append(f"required field needs the candidate: {f.get('label')} ({f.get('status')})")
    for line in knockouts(posting_text(folder)):
        asks.append(f"knock-out line: {line}")
    return stops, asks


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    if not args:
        print(__doc__)
        return 2
    rel = args[0].rstrip("/")
    if not rel.startswith(("1 Pending Submission/", "0 Pending", "2 Submitted/")):
        rel = "1 Pending Submission/" + rel
    stops, asks = run(rel, network="--no-network" not in argv)
    for s in stops:
        print("STOP", s)
    for a in asks:
        print("ASK ", a)
    print("PREFLIGHT", "STOP" if stops else "ASK" if asks else "CLEAR")
    return 1 if stops else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
