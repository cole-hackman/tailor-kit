#!/usr/bin/env python3
"""Daily internship feed: fetch → filter → enrich → score → select.

Usage:
  python3 scripts/jobfeed/run.py --state state/ --out out/ [--date 2026-10-31]

--state is a directory exported from the tracker's database (all optional);
ArtifactData's `out_dir` layout works as-is:
  config/prefs.json   (or prefs.json)
  state/seen.json     (or seen.json)
  state/index.json    (or index.json)
  apps/*.json         every document in the `apps` collection
  triage/*.json       every document in the `triage` collection
  secrets/export.json  {"jobExport": {"url": ...}}: the optional job export's
                      URL, see sources.py (owner-only document; JOBFEED_EXPORT_URL overrides)

--out receives one JSON file per database document to write:
  feed.json   → feed/<date>
  seen.json   → state/seen
  index.json  → state/index
  run.json    → runs/<date>

Nothing here talks to the database; the daily routine does the reads and
writes, which keeps this script testable offline (see test_jobfeed.py).
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from collections import Counter
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import config  # noqa: E402
from enrich import enrich_many  # noqa: E402
from score import Learned, classify, merged_prefs, prefilter, score_job, select  # noqa: E402
from sources import EXPORT_SOURCE, fetch_all  # noqa: E402

TZ = ZoneInfo("America/Los_Angeles")
ENRICH_LIMIT = 160


def _unwrap(obj):
    """Accept either a bare document or an export wrapper {id, version, data}."""
    if isinstance(obj, dict) and isinstance(obj.get("data"), dict) and ({"version", "id", "doc_id"} & obj.keys()):
        return obj["data"]
    return obj


def load_doc(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        return _unwrap(json.loads(path.read_text())) or {}
    except json.JSONDecodeError:
        return {}


def load_collection(path: Path) -> dict[str, dict]:
    out = {}
    if path.is_dir():
        for f in sorted(path.rglob("*.json")):
            doc = load_doc(f)
            if isinstance(doc, dict):
                out[f.stem] = doc
    elif path.with_suffix(".json").exists():  # a single file holding {id: doc}
        data = load_doc(path.with_suffix(".json"))
        out = {k: v for k, v in data.items() if isinstance(v, dict)}
    return out


def compact(job: dict, s: dict, full: bool, is_new: bool) -> dict:
    item = {
        "id": job["id"],
        "company": job["company"],
        "title": job["title"],
        "locations": job["locations"][:4],
        "url": job["url"],
        "postedAt": job["postedAt"],
        "score": s["score"],
        "family": s["family"],
        "familyLabel": s["familyLabel"],
        "resume": s["resume"],
        "ats": s["ats"],
        "autofill": s["autofill"],
        "reasons": s["reasons"][: 5 if full else 2],
        "flags": s["flags"][: 5 if full else 2],
        "isNew": is_new,
        "tier": s["tier"],
    }
    if job.get("pay") or (job.get("jd") or {}).get("pay"):
        item["pay"] = (job.get("pay") or job["jd"]["pay"])[:60]
    if full:
        jd = job.get("jd") or {}
        item.update(
            {
                "breakdown": s["breakdown"],
                "adjustments": s["adjustments"],
                "skillsMatched": s["skillsMatched"],
                "skillsGap": s["skillsGap"],
                "warm": s["warm"],
                "terms": job["terms"][:3],
                "sources": job["sources"][:3],
                "jdRead": bool(jd),
                "snippet": jd.get("snippet", "")[:420],
                "gradYears": jd.get("gradYears", []),
                "evidence": {k: v[:240] for k, v in (jd.get("evidence") or {}).items()},
            }
        )
    return item


def market_pulse(jobs: list[dict], now: float) -> dict:
    day = [j for j in jobs if j["active"] and j["postedAt"] and now - j["postedAt"] < 86400]
    week = [j for j in jobs if j["active"] and j["postedAt"] and now - j["postedAt"] < 7 * 86400]
    fam_day = Counter(classify(j)["key"] for j in day)
    fam_week = Counter(classify(j)["key"] for j in week)
    from score import company_tier

    tech = [j for j in week if classify(j)["key"] in ("swe", "swe_ai", "data_eng", "pm", "product_eng", "research")]
    top_cos = Counter(j["company"] for j in tech if company_tier(j["company"])[0] in ("S", "A", "B"))
    return {
        "new24h": len(day),
        "new7d": len(week),
        "byFamily24h": dict(fam_day.most_common()),
        "byFamily7d": dict(fam_week.most_common()),
        "topHiring7d": [{"company": c, "count": n} for c, n in top_cos.most_common(8)],
    }


def alerts_for_apps(apps: dict[str, dict], jobs: list[dict], now: float) -> list[dict]:
    from sources import norm_company, norm_title

    by_key = {}
    by_url = {}
    for j in jobs:
        by_key[f"{norm_company(j['company'])}|{norm_title(j['title'])}"] = j
        by_url[j["url"].split("?")[0].rstrip("/")] = j
    out = []
    for aid, a in apps.items():
        if a.get("status") not in ("saved", None, ""):
            continue
        j = by_url.get((a.get("url") or "").split("?")[0].rstrip("/")) or by_key.get(
            f"{norm_company(a.get('company', ''))}|{norm_title(a.get('title', ''))}"
        )
        if not j:
            continue
        if not j["active"]:
            out.append({"appId": aid, "kind": "closed", "text": f"{a.get('company')} — the posting is marked closed."})
        elif j["postedAt"] and now - j["postedAt"] > 14 * 86400:
            days = int((now - j["postedAt"]) / 86400)
            out.append({"appId": aid, "kind": "aging", "text": f"{a.get('company')} — posted {days} days ago and still unapplied."})
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--state", type=Path, default=None)
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--date", default=None, help="Feed date (default: today in Pacific time)")
    ap.add_argument("--boards", type=Path, default=HERE / "boards.json")
    ap.add_argument("--no-enrich", action="store_true", help="Skip fetching job descriptions")
    ap.add_argument("--no-export", action="store_true", help="Skip the job export")
    args = ap.parse_args(argv)

    t0 = time.time()
    now = time.time()
    date = args.date or datetime.now(TZ).strftime("%Y-%m-%d")
    state = args.state or Path("/nonexistent")
    # Accept both a flat layout (prefs.json, seen.json, index.json) and the
    # layout ArtifactData's out_dir export writes (config/prefs.json, state/*.json).
    pick = lambda *names: next((state / n for n in names if (state / n).exists()), state / names[0])
    saved_prefs = load_doc(pick("prefs.json", "config/prefs.json"))
    seen_doc = load_doc(pick("seen.json", "state/seen.json"))
    index_doc = load_doc(pick("index.json", "state/index.json"))
    apps = load_collection(state / "apps")
    triage = load_collection(state / "triage")
    export_url = None if args.no_export else (os.environ.get("JOBFEED_EXPORT_URL") or (load_doc(state / "secrets/export.json").get("jobExport") or {}).get("url"))
    prefs = merged_prefs(saved_prefs)
    learned = Learned(triage, list(apps.values()))

    print(f"[jobfeed] {date}: {len(apps)} tracked apps, {len(triage)} triage decisions", file=sys.stderr)
    jobs, stats = fetch_all(args.boards, log=lambda m: print(m, file=sys.stderr), export_url=export_url)
    if not export_url:
        print("[jobfeed] no job export URL; using aggregators and boards only", file=sys.stderr)
    print(f"[jobfeed] fetched {stats['raw']} rows → {stats['merged']} unique roles", file=sys.stderr)

    drops = Counter()
    keep = []
    for j in jobs:
        why = prefilter(j, prefs, learned, now)
        if why:
            drops[why] += 1
        else:
            keep.append(j)
    print(f"[jobfeed] {len(keep)} candidates after filters; dropped {dict(drops)}", file=sys.stderr)

    # Pass 1: score without descriptions, shortlist the best for enrichment.
    for j in keep:
        j["jd"] = None
    pre = sorted(keep, key=lambda j: -score_job(j, prefs, learned, now)["score"])
    shortlist = pre[:ENRICH_LIMIT]
    enrich_counts = {"tried": 0, "ok": 0, "failed": 0, "noAts": 0}
    if not args.no_enrich:
        enrich_counts = enrich_many(shortlist, config.PROFILE["grad_year"], log=lambda m: print(m, file=sys.stderr))
        print(f"[jobfeed] enriched {enrich_counts}", file=sys.stderr)

    # Pass 2: final scores (shortlist has JDs now; the rest keep pass-1 scores).
    scored = []
    for j in keep:
        s = score_job(j, prefs, learned, now)
        scored.append({**j, "_s": s, "score": s["score"]})
    picks, more = select(scored, prefs)
    ir = stats.get("export")
    if ir:
        only = lambda rows: sum(1 for j in rows if j["sources"] == [EXPORT_SOURCE])
        ir.update({"candidatesOnlyExport": only(keep), "picksOnlyExport": only(picks), "picksWithExport": sum(1 for j in picks if EXPORT_SOURCE in j["sources"])})
        print(f"[jobfeed] job export {ir['ageHours']}h old: {ir}", file=sys.stderr)

    seen = dict((seen_doc or {}).get("ids") or {})
    cutoff = (datetime.strptime(date, "%Y-%m-%d") - timedelta(days=45)).strftime("%Y-%m-%d")
    seen = {k: v for k, v in seen.items() if v >= cutoff}

    feed_items = [compact(j, j["_s"], True, j["id"] not in seen) for j in picks]
    more_items = [compact(j, j["_s"], False, j["id"] not in seen) for j in more]
    for it in feed_items:
        seen.setdefault(it["id"], date)

    for i, it in enumerate(feed_items, 1):
        it["rank"] = i
        if it["id"] in learned.starred_ids:
            it["starred"] = True

    feed = {
        "date": date,
        "generatedAt": int(now * 1000),
        "picks": feed_items,
        "more": more_items,
        "pulse": market_pulse(jobs, now),
        "alerts": alerts_for_apps(apps, jobs, now),
        "stats": {
            "sources": stats["sources"],
            "unique": stats["merged"],
            "candidates": len(keep),
            "dropped": dict(drops),
            "enriched": enrich_counts,
            "newPicks": sum(1 for x in feed_items if x["isNew"]),
            "errors": stats["errors"][:10],
            "export": ir or None,
        },
        "weights": config.WEIGHTS,
    }

    dates = [d for d in (index_doc.get("dates") or []) if d != date]
    dates = sorted(dates + [date], reverse=True)[:60]
    index = {"dates": dates, "latest": dates[0], "updatedAt": int(now * 1000)}
    run = {
        "date": date,
        "ok": True,
        "seconds": round(time.time() - t0, 1),
        "picks": len(feed_items),
        "more": len(more_items),
        "candidates": len(keep),
        "sources": stats["sources"],
        "errors": len(stats["errors"]),
        "export": ir or None,
    }

    args.out.mkdir(parents=True, exist_ok=True)
    for name, doc in (("feed", feed), ("seen", {"ids": seen, "updatedAt": int(now * 1000)}), ("index", index), ("run", run)):
        (args.out / f"{name}.json").write_text(json.dumps(doc, ensure_ascii=False, separators=(",", ":")))
    size = (args.out / "feed.json").stat().st_size
    print(f"[jobfeed] wrote {len(feed_items)} picks + {len(more_items)} more ({size/1024:.0f} KiB) in {run['seconds']}s", file=sys.stderr)
    if size > 240 * 1024:
        print("[jobfeed] WARNING: feed.json is close to the 256 KiB document limit", file=sys.stderr)
    for it in feed_items[:10]:
        print(f"  {it['rank']:>2}. {it['score']:5.1f}  {it['company']} — {it['title']}  [{', '.join(it['reasons'][:2])}]", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
