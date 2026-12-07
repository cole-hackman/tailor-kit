#!/usr/bin/env python3
"""Referral finder: people you already know at companies in your funnel. Offline.

Usage: python3 scripts/warm_paths.py [--csv FILE] [--out FILE] [--include-weak]

Reads LinkedIn's Connections.csv, which you export yourself into the git-ignored
applications/private/, and joins it to open tracker rows and a company watchlist
(config/watchlist.txt, if present). Writes applications/private/warm_paths.json. To
show it in the Desk, ArtifactData set secrets/warm with that file: only the owner can
read secrets/. It opens no browser, makes no network request, drafts nothing and
contacts no one.

Matching follows career-ops linkedin-join.mjs (commit ff56c249; see
docs/third-party/career-ops-NOTICE.md). Company names are folded into tokens, generic
filler is dropped, and tiers are exact, strong (distinctive tokens equal) and weak
(they overlap). A name made only of generic words never matches. Substring matching is
not used, so "Loop" doesn't match "Loopio". Weak matches stay out unless asked for.
"""
import csv
import json
import re
import sys
import unicodedata
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tracker_append  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PRIVATE = ROOT / "applications" / "private"
WATCH = ROOT / "config" / "watchlist.txt"
OPEN = {"pending", "applied", "oa", "oa_submitted", "interview", "offer"}
GENERIC = set("""
a an and the of for in at by co company companies corp corporation inc incorporated llc ltd limited lp llp plc gmbh
group holding holdings global international worldwide national america american usa us north
technology technologies tech software systems system solutions services service consulting consultants partners
industries industry enterprises
labs lab studio studios digital data health healthcare financial finance capital bank insurance ai
stealth startup self employed freelance university college school
""".split())


def tokens(name):
    s = unicodedata.normalize("NFKD", name or "")
    s = "".join(c for c in s if not unicodedata.combining(c)).lower().replace("&", " and ")
    return re.findall(r"[a-z0-9]+", s)


def tier(a, b):
    """exact, strong, weak or None for two company names."""
    ta, tb = tokens(a), tokens(b)
    if not ta or not tb:
        return None
    da, db = {t for t in ta if t not in GENERIC}, {t for t in tb if t not in GENERIC}
    if not da or not db:
        return "exact" if ta == tb and (da or db) else None
    shared = da & db
    if not shared:
        return None
    if all(len(t) < 3 for t in shared):
        return "weak"
    if ta == tb:
        return "exact"
    return "strong" if da == db else "weak"


def read_connections(path):
    """LinkedIn puts notes above the header, so find the First Name row."""
    lines = Path(path).read_text(encoding="utf-8-sig", errors="ignore").splitlines()
    start = next((i for i, ln in enumerate(lines) if ln.startswith("First Name,")), None)
    if start is None:
        raise SystemExit(f"{path}: no 'First Name,' header row")
    return list(csv.DictReader(lines[start:]))


def targets():
    out = {}
    for r in tracker_append.last_rows().values():
        if r["status"] in OPEN:
            out.setdefault(r["company"], []).append(r["role"])
    if WATCH.exists():
        for ln in WATCH.read_text().splitlines():
            if ln.strip() and not ln.startswith("#"):
                out.setdefault(ln.strip(), [])
    return out


def join(people, goals, include_weak=False):
    allowed = {"exact", "strong"} | ({"weak"} if include_weak else set())
    found = {}
    for company, roles in goals.items():
        hits = []
        for p in people:
            t = tier(company, p.get("Company", ""))
            if t in allowed:
                hits.append({"name": f"{p.get('First Name', '')} {p.get('Last Name', '')}".strip(),
                             "position": p.get("Position", ""), "at": p.get("Company", ""),
                             "url": p.get("URL", ""), "tier": t})
        if hits:
            found[company] = {"roles": roles, "people": hits}
    return found


def main(argv):
    def opt(name, default):
        return Path(argv[argv.index(name) + 1]) if name in argv else default
    src = opt("--csv", PRIVATE / "Connections.csv")
    if not src.exists():
        print(f"{src} not found. Export Connections.csv from LinkedIn into applications/private/.")
        return 2
    found = join(read_connections(src), targets(), "--include-weak" in argv)
    out = opt("--out", PRIVATE / "warm_paths.json")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(found, indent=1, ensure_ascii=False))
    print(f"{sum(len(v['people']) for v in found.values())} people at {len(found)} funnel companies -> {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
