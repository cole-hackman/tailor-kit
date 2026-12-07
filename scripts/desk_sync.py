#!/usr/bin/env python3
"""Project applications/tracker.csv into Internship Desk `apps/` documents.

Usage:
  python3 scripts/desk_sync.py build --out <dir> [--existing <apps export dir>]

tracker.csv stays the ledger (append-only, 13 columns, STATE 2026-10-07). The
Desk's `apps` collection is a projection of it: one document per (company,
role), id "t" + sha1(company|role)[:12], so a re-run updates the same document.

Each document follows the Desk's newApp() shape (tracker/src/01-core.js):
  - status from the last row: pending -> saved (tagged "ready-to-submit" while
    its folder is under "1 Pending Submission/"), applied, oa, oa_submitted, interview, offer,
    rejected, withdrawn
  - events: one status event per change in the row history, timed by
    applied_at / applied_date for applied rows and last_update otherwise
    (America/Los_Angeles, noon when only a date is known)
  - appliedAt, firstResponseAt, closedAt, furthest as the Desk computes them
  - url from applications/apply-urls.json (posting_url) or an http `source`
  - resume "tailored" plus `variant` (the .tex path) when a variant exists;
    `folder` is the role folder; `track` and `family` come from the track column
  - queue on pending roles: ats, applyUrl, packet state, asks left, liveness,
    blocker and the one next action, from packet.json and apply-urls.json
  - assessment on OA roles: platform, due, time limit, status, from
    applications/assessments.csv. Due dates exist only when the invite gave one
  - syncedAt = updatedAt = build time

Writes <dir>/apps/<id>.json and <dir>/writes-<n>.json (ArtifactData batch
entries, at most 50 each). With --existing (an ArtifactData out_dir export of
`apps`), a document the Desk changed after its last sync (updatedAt > syncedAt,
or no syncedAt at all) is skipped and listed, never overwritten; the others get
their current version as if_version. Reads only; it never writes tracker.csv.
The Desk's own URL (for the ArtifactData calls) is kept in env DESK_ARTIFACT_URL.
"""
import argparse
import csv
import datetime
import hashlib
import json
import os
import re
import sys
from zoneinfo import ZoneInfo

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TRACKER = os.path.join(ROOT, "applications", "tracker.csv")
APPLY_URLS = os.path.join(ROOT, "applications", "apply-urls.json")
TZ = ZoneInfo("America/Los_Angeles")
BATCH = 50

STATUS = {"pending": "saved", "applied": "applied", "oa": "oa", "oa_submitted": "oa_submitted", "interview": "interview",
          "offer": "offer", "rejected": "rejected", "withdrawn": "withdrawn"}
# Mirrors STAGES in tracker/src/01-core.js.
RANK = {"saved": 0, "applied": 1, "oa": 2, "oa_submitted": 3, "screen": 4, "interview": 5, "final": 6, "offer": 7,
        "accepted": 8, "rejected": -1, "ghosted": -1, "withdrawn": -1}
OPEN = {"saved", "applied", "oa", "oa_submitted", "screen", "interview", "final", "offer"}


def app_id(company, role):
    return "t" + hashlib.sha1(f"{company}|{role}".encode()).hexdigest()[:12]


FILLER = {"intern", "interns", "internship", "internships", "opportunity", "opportunities"}


def norm_title(title):
    """Title tokens with punctuation, case and 'Intern/Internship/Opportunities' dropped, so
    'Software Engineer Intern, Teamwork Experiences' and 'Software Engineer, Teamwork Experiences
    Internship Opportunities' compare equal. Season, year and Co-op words are kept on purpose."""
    words = re.findall(r"[a-z0-9+#]+", (title or "").lower())
    return frozenset(w for w in words if w not in FILLER)


def norm_url(url):
    """Lower-cased host and path without query, fragment, trailing slash or '/application'."""
    url = (url or "").strip().lower()
    if not url.startswith("http"):
        return ""
    url = re.split(r"[?#]", url, 1)[0].rstrip("/")
    if url.endswith("/application"):
        url = url[: -len("/application")]
    return url


def tracker_urls(last, urls=None, store=None):
    """{(company, role): (set of normalized urls, set of requisition ids)} for the ledger's roles."""
    out = {}
    for key, row in last.items():
        folder = folder_of(row.get("posting_path", ""))
        sub = folder.split("/", 1)[1] if "/" in folder else ""
        entry = (store or {}).get(sub, {})
        found = {norm_url(u) for u in (entry.get("posting_url"), entry.get("apply_url"), (urls or {}).get(sub),
                                       row.get("source", "")) if u}
        found.discard("")
        ids = {str(entry["job_id"]).lower()} if entry.get("job_id") else set()
        out[key] = (found, ids)
    return out


def resolve_key(company, title, url, last, urls=None, store=None):
    """The ledger key for a Desk document or tracker row: posting URL or requisition id first
    (a Desk edit can retitle a role), exact title next, normalized title last. None if unknown."""
    company, title = (company or "").strip(), (title or "").strip()
    if (company, title) in last:
        return (company, title)
    mine = norm_url(url)
    index = tracker_urls(last, urls, store)
    same_company = [k for k in last if k[0].lower() == company.lower()]
    for k in same_company:
        found, ids = index[k]
        if mine and (mine in found or any(i in mine for i in ids)):
            return k
    wanted = norm_title(title)
    if wanted:
        for k in same_company:
            if norm_title(k[1]) == wanted:
                return k
    return None


def to_ms(value):
    """'YYYY-MM-DD' or 'YYYY-MM-DDTHH:MM' in Pacific time -> epoch ms; None if blank."""
    value = (value or "").strip()
    if not value:
        return None
    try:
        if "T" in value:
            dt = datetime.datetime.fromisoformat(value)
        else:
            dt = datetime.datetime.fromisoformat(value + "T12:00")
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=TZ)
    return int(dt.timestamp() * 1000)


def row_time(row):
    if row["status"] == "applied":
        return to_ms(row["applied_at"]) or to_ms(row["applied_date"]) or to_ms(row["last_update"])
    return to_ms(row["last_update"]) or to_ms(row["applied_date"])


def folder_of(posting_path):
    return os.path.dirname(posting_path) if posting_path else ""


def load_store(path=APPLY_URLS):
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        data = json.load(f)
    return {k: v for k, v in data.items() if isinstance(v, dict)}


FILLABLE = {"greenhouse", "ashby", "lever"}


def queue_of(folder, entry, root=ROOT):
    """What's blocking a pending role and the one thing to do next."""
    packet = None
    path = os.path.join(root, folder, "packet.json")
    if os.path.exists(path):
        with open(path) as f:
            packet = json.load(f)
    asks = [x.get("label", "") for x in (packet or {}).get("fields", [])
            if x.get("required") and x.get("status") in ("ask", "eligibility")]
    ats = entry.get("ats") or ""
    url = entry.get("apply_url") or entry.get("posting_url") or ""
    live = entry.get("live") or "unknown"
    if live == "expired":
        blocker, nxt = "Posting closed", "Confirm it's closed, then withdraw"
    elif not url:
        blocker, nxt = "No apply URL on file", "Find the apply URL"
    elif ats not in FILLABLE:
        blocker, nxt = "", "Simplify + you"
    elif packet is None:
        blocker, nxt = "No packet yet", "Build the packet"
    elif asks:
        blocker, nxt = f"{len(asks)} required {'ask' if len(asks) == 1 else 'asks'}", "Answer the asks"
    else:
        blocker, nxt = "", "/fill"
    return {"ats": ats, "applyUrl": url, "packet": (packet or {}).get("state") or "none", "asks": len(asks),
            "live": live, "blocker": blocker, "next": nxt}


def assessment_of(row):
    return {"platform": row.get("platform", ""), "due": to_ms(row.get("due")), "timeLimit": row.get("time_limit", ""),
            "status": row.get("status", ""), "received": to_ms(row.get("received"))}


def load_urls(path=APPLY_URLS):
    if not os.path.exists(path):
        return {}
    with open(path) as f:
        data = json.load(f)
    return {k: v.get("posting_url") or v.get("apply_url") for k, v in data.items() if isinstance(v, dict)}


def furthest(status, events):
    best = max([RANK.get(status, 0)] + [RANK.get(e.get("status"), 0) for e in events])
    best = max(best, 0)
    return next(k for k, r in RANK.items() if r == best)


def build_apps(rows, urls, synced_at, store=None, assessments=None):
    groups = {}
    for row in rows:
        key = (row["company"].strip(), row["role"].strip())
        if key[0] and key[1]:
            if key not in groups:
                # A Desk-added row can carry a retitled copy of an existing role; fold it in.
                known = resolve_key(key[0], key[1], row.get("source", ""),
                                    {k: h[-1] for k, h in groups.items()}, urls=None, store=store)
                key = known or key
            groups.setdefault(key, []).append(row)
    apps = {}
    for (company, role), hist in groups.items():
        events, prev, created = [], None, None
        for row in hist:
            status = STATUS.get(row["status"].strip())
            if not status:
                continue
            at = row_time(row) or synced_at
            created = created if created is not None else at
            if status != prev:
                ev = {"at": at, "type": "status", "status": status}
                if prev:
                    ev["from"] = prev
                events.append(ev)
                prev = status
        if prev is None:
            continue
        last = hist[-1]
        folder = folder_of(next((r["posting_path"] for r in reversed(hist) if r["posting_path"]), ""))
        url = urls.get(folder.split("/", 1)[1] if "/" in folder else "", "") or ""
        if not url:
            src = next((r["source"] for r in reversed(hist) if r["source"].startswith("http")), "")
            url = src
        applied = next((r for r in hist if r["status"] in ("applied", "oa", "oa_submitted", "interview", "offer", "rejected")), None)
        notes = next((r["notes"] for r in reversed(hist) if r["notes"].strip()), "")
        referral = next((r["referral"] for r in reversed(hist) if r["referral"].strip()), "")
        track = last["track"].strip()
        variant = next((r["resume_variant"] for r in reversed(hist) if r["resume_variant"].strip()), "")
        tags = [track] if track else []
        queue = None
        if prev == "saved" and folder.startswith("1 Pending Submission/"):
            tags.append("ready-to-submit")
            queue = queue_of(folder, (store or {}).get(folder.split("/", 1)[1], {}))
        app = {
            "id": app_id(company, role), "company": company, "title": role, "url": url, "location": "",
            "status": prev, "source": "tracker", "notes": notes, "tags": tags, "contacts": [], "interviews": [],
            "referral": bool(referral), "referrer": referral, "pay": "", "deadline": None, "nextAction": None,
            "priority": 2, "family": "pm" if track == "pm" else "swe", "resume": "tailored" if variant else "",
            "variant": variant, "folder": folder, "track": track, "createdAt": created or synced_at,
            "updatedAt": synced_at, "syncedAt": synced_at, "events": events[-200:],
        }
        if queue:
            app["queue"] = queue
        oa = (assessments or {}).get((company, role))
        if oa:
            app["assessment"] = assessment_of(oa)
        if applied:
            app["appliedAt"] = row_time(applied)
        responded = next((e["at"] for e in events if RANK.get(e["status"], 0) >= 2 or e["status"] == "rejected"), None)
        if responded:
            app["firstResponseAt"] = responded
        if prev not in OPEN:
            app["closedAt"] = events[-1]["at"]
        app["furthest"] = furthest(prev, events)
        apps[app["id"]] = app
    return apps


def load_versions(path):
    """The `list` output's version per document: {doc_id: version}, or a list of
    {doc_id | id, version} entries, or a dict with such a list under "docs"/"documents"/"items"."""
    if not path:
        return {}
    with open(path) as f:
        raw = json.load(f)
    if isinstance(raw, dict):
        for k in ("docs", "documents", "items", "results"):
            if isinstance(raw.get(k), list):
                raw = raw[k]
                break
    if isinstance(raw, dict):
        return {k: v for k, v in raw.items() if isinstance(v, (str, int))}
    out = {}
    for e in raw if isinstance(raw, list) else []:
        doc_id = e.get("doc_id") or e.get("id")
        if doc_id and e.get("version") is not None:
            out[doc_id] = e["version"]
    return out


def load_existing(export_dir, versions=None):
    """ArtifactData out_dir export -> {doc_id: (version, data)}. The export files carry no
    version, so pass `versions` ({doc_id: version} from the list call) to pin writes."""
    out = {}
    if not export_dir or not os.path.isdir(export_dir):
        return out
    for name in os.listdir(export_dir):
        if not name.endswith(".json") or name in ("versions.json",):
            continue
        with open(os.path.join(export_dir, name)) as f:
            doc = json.load(f)
        if not isinstance(doc, dict):
            continue
        data = doc.get("data", doc)
        doc_id = name[:-5]
        version = doc.get("version")
        if version is None and versions:
            version = versions.get(doc_id)
        out[doc_id] = (version, data)
    return out


def plan_writes(apps, existing, out_dir):
    writes, skipped = [], []
    os.makedirs(os.path.join(out_dir, "apps"), exist_ok=True)
    for doc_id, app in sorted(apps.items()):
        entry = {"op": "set", "collection": "apps", "doc_id": doc_id}
        if doc_id in existing:
            version, cur = existing[doc_id]
            if not cur.get("syncedAt") or (cur.get("updatedAt") or 0) > cur["syncedAt"]:
                skipped.append(f"{app['company']} | {app['title']}")
                continue
            if version is not None:
                entry["if_version"] = version
            # Interviews and contacts live only in the Desk; the tracker has no columns for them.
            for key in ("interviews", "contacts"):
                if cur.get(key):
                    app[key] = cur[key]
        path = os.path.join(out_dir, "apps", doc_id + ".json")
        with open(path, "w") as f:
            json.dump(app, f, ensure_ascii=False)
        entry["file_path"] = os.path.abspath(path)
        writes.append(entry)
    for i in range(0, len(writes), BATCH):
        with open(os.path.join(out_dir, f"writes-{i // BATCH + 1}.json"), "w") as f:
            json.dump(writes[i:i + BATCH], f, indent=1)
    return writes, skipped


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("build")
    b.add_argument("--out", required=True)
    b.add_argument("--existing", default=None)
    b.add_argument("--versions", default=None,
                   help="JSON of document versions from the list call ({doc_id: version} or a list)")
    b.add_argument("--tracker", default=TRACKER)
    args = ap.parse_args(argv)

    with open(args.tracker, newline="") as f:
        rows = list(csv.DictReader(f))
    synced_at = int(datetime.datetime.now(datetime.timezone.utc).timestamp() * 1000)
    sys.path.insert(0, os.path.join(ROOT, "scripts"))
    import assessments
    apps = build_apps(rows, load_urls(), synced_at, load_store(), assessments.current())
    writes, skipped = plan_writes(
        apps, load_existing(args.existing, load_versions(args.versions)), args.out)
    counts = {}
    for a in apps.values():
        counts[a["status"]] = counts.get(a["status"], 0) + 1
    ready = sum("ready-to-submit" in a["tags"] for a in apps.values())
    print(f"{len(rows)} rows -> {len(apps)} applications {counts}; ready-to-submit {ready}")
    print(f"{len(writes)} writes in {(len(writes) + BATCH - 1) // BATCH} batch file(s) under {args.out}")
    for s in skipped:
        print(f"SKIPPED (changed in the Desk since the last sync): {s}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
