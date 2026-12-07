"""Fetch and normalise internship listings.

Sources:
  * SimplifyJobs/Summer2027-Internships and vanshb03/Summer2027-Internships:
    community repos publishing `.github/scripts/listings.json`.
  * Company boards on Greenhouse, Ashby and Lever (scripts/jobfeed/boards.json):
    catches postings before the aggregators do and carries the full JD.
  * Optional "job export": your own crawler's output, read from a URL you give
    via the JOBFEED_EXPORT_URL env var (or the secrets/export.json doc, see run.py).
    Contract job-export/1: a JSON document, optionally gzipped, shaped
      {"contract": "job-export/1", "generatedAt": ISO-8601,
       "jobs": [{"company", "title", "url", "locations": [...], "remote": bool,
                 "season", "tracks": ["swe"|"ai_ml"|"pm"], "status": "open"|"closed",
                 "publishedAt", "firstSeenAt", "closedAt", "outcome", "description"}],
       "counts": {"strong_match", "review_needed"}}
    The URL may carry a credential (a signed token), so it never goes into
    stats or logs. The source is skipped (with an error in stats) when
    unreachable or older than EXPORT_MAX_AGE_H.

Every listing becomes a dict with the same keys (see `make_job`). The id is a
hash of the normalised company + title, so it is stable across days and
across sources, which is what lets triage and "new today" work.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import re
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

UA = "Mozilla/5.0 (jobfeed; personal internship ranker)"

AGGREGATORS = [
    {
        "name": "Simplify",
        "url": "https://raw.githubusercontent.com/SimplifyJobs/Summer2027-Internships/dev/.github/scripts/listings.json",
    },
    {
        "name": "vanshb03",
        "url": "https://raw.githubusercontent.com/vanshb03/Summer2027-Internships/dev/.github/scripts/listings.json",
    },
]

EXPORT_SOURCE = "Job export"
EXPORT_CONTRACT = "job-export/1"
EXPORT_MAX_AGE_H = 36
# Export track → the Simplify category classify() falls back on when the title alone is ambiguous.
EXPORT_CATEGORY = {"swe": "Software Engineering", "ai_ml": "Data Science, AI & Machine Learning", "pm": "Product Management"}

INTERN_RE = re.compile(r"\bintern(ship)?s?\b|\bco-?op\b|\bstudent\b|\bsummer 20\d\d\b|\bundergrad", re.I)

_SUFFIXES = re.compile(
    r"\b(inc|incorporated|llc|l\.l\.c|ltd|limited|corp|corporation|co|company|plc|gmbh|"
    r"technologies|technology|labs?|hq|group|holdings|the)\b\.?",
    re.I,
)


def http_get(url: str, timeout: float = 20, accept: str = "application/json") -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def get_json(url: str, timeout: float = 20):
    return json.loads(http_get(url, timeout))


def norm_company(name: str) -> str:
    s = (name or "").lower().replace("&", " and ")
    s = re.sub(r"[’'`]", "", s)
    s = re.sub(r"\(.*?\)", " ", s)
    s = re.sub(r"[^a-z0-9]+", " ", s)
    s = _SUFFIXES.sub(" ", s)
    return re.sub(r"\s+", " ", s).strip()


def norm_title(title: str) -> str:
    s = (title or "").lower()
    s = re.sub(r"\(.*?\)|\[.*?\]", " ", s)
    s = re.sub(r"\b(summer|fall|spring|winter)\b\s*20\d\d|\b20\d\d\b", " ", s)
    s = re.sub(r"\b(internship|intern|co-op|coop)\b", " intern ", s)
    s = re.sub(r"[^a-z0-9+#]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def job_id(company: str, title: str) -> str:
    key = f"{norm_company(company)}|{norm_title(title)}"
    return hashlib.sha1(key.encode()).hexdigest()[:12]


def detect_ats(url: str) -> dict | None:
    """Recognise an ATS from an apply URL and pull out what its API needs."""
    u = url or ""
    m = re.search(r"greenhouse\.io/(?:embed/job_app\?for=)?([\w-]+)/jobs/(\d+)", u)
    if m:
        return {"ats": "greenhouse", "token": m.group(1), "jobId": m.group(2)}
    m = re.search(r"greenhouse\.io/embed/job_app\?for=([\w-]+)&token=(\d+)", u)
    if m:
        return {"ats": "greenhouse", "token": m.group(1), "jobId": m.group(2)}
    m = re.search(r"jobs\.ashbyhq\.com/([^/?#]+)/([0-9a-f-]{36})", u)
    if m:
        return {"ats": "ashby", "token": m.group(1), "jobId": m.group(2)}
    m = re.search(r"jobs\.lever\.co/([^/?#]+)/([0-9a-f-]{36})", u)
    if m:
        return {"ats": "lever", "token": m.group(1), "jobId": m.group(2)}
    m = re.search(r"https?://([\w.-]+\.myworkdayjobs\.com)/(?:[a-z]{2}-[A-Z]{2}/)?([^/?#]+)/(job/[^?#]+)", u)
    if m:
        host, site, path = m.groups()
        tenant = host.split(".")[0]
        return {"ats": "workday", "host": host, "tenant": tenant, "site": site, "path": path}
    for name, pat in (
        ("smartrecruiters", "smartrecruiters"),
        ("icims", "icims"),
        ("oracle", "oraclecloud"),
        ("workable", "workable.com"),
        ("jobvite", "jobvite"),
        ("eightfold", "eightfold"),
        ("successfactors", "successfactors"),
    ):
        if pat in u:
            return {"ats": name}
    return None


def clean_url(url: str) -> str:
    """Drop tracking params and `/application` suffixes so links open the posting."""
    u = re.sub(r"[?&](utm_[^=&]+|ref|source|gh_src)=[^&#]*", "", url or "")
    u = re.sub(r"/application(\?embed=true)?$", "", u)
    u = re.sub(r"/apply$", "", u)
    return u.rstrip("?&")


def make_job(**kw) -> dict:
    job = {
        "id": job_id(kw["company"], kw["title"]),
        "company": kw["company"].strip(),
        "title": re.sub(r"\s+", " ", kw["title"]).strip(),
        "locations": [l for l in (kw.get("locations") or []) if l][:6],
        "url": clean_url(kw.get("url", "")),
        "postedAt": int(kw.get("postedAt") or 0),
        "terms": kw.get("terms") or [],
        "category": kw.get("category") or "",
        "sponsorship": kw.get("sponsorship") or "",
        "degrees": kw.get("degrees") or [],
        "active": kw.get("active", True),
        "sources": [kw["source"]],
        "description": kw.get("description") or "",
        "pay": kw.get("pay") or "",
    }
    job["atsRef"] = detect_ats(job["url"])
    return job


# --------------------------------------------------------------------------
# Aggregators
# --------------------------------------------------------------------------


def fetch_aggregator(src: dict) -> list[dict]:
    data = get_json(src["url"], timeout=60)
    rows = data if isinstance(data, list) else data.get("listings", [])
    out = []
    for r in rows:
        if not r.get("is_visible", True):
            continue
        company = r.get("company_name") or r.get("company") or ""
        title = r.get("title") or ""
        if not company or not title:
            continue
        terms = r.get("terms") or ([r["season"]] if r.get("season") else [])
        out.append(
            make_job(
                source=src["name"],
                company=company,
                title=title,
                locations=r.get("locations") or [],
                url=r.get("url") or "",
                postedAt=r.get("date_posted") or r.get("date_updated") or 0,
                terms=terms,
                category=r.get("category") or "",
                sponsorship=r.get("sponsorship") or "",
                degrees=r.get("degrees") or [],
                active=bool(r.get("active", True)),
            )
        )
    return out


# --------------------------------------------------------------------------
# Company boards
# --------------------------------------------------------------------------


def _iso_to_epoch(s: str | None) -> int:
    if not s:
        return 0
    s = s.replace("Z", "+00:00")
    try:
        from datetime import datetime

        return int(datetime.fromisoformat(s).timestamp())
    except ValueError:
        return 0


def fetch_board(board: dict) -> list[dict]:
    ats, token, company = board["ats"], board["token"], board["company"]
    out = []
    if ats == "greenhouse":
        data = get_json(f"https://boards-api.greenhouse.io/v1/boards/{token}/jobs?content=true", timeout=30)
        for j in data.get("jobs", []):
            if not INTERN_RE.search(j.get("title", "")):
                continue
            loc = (j.get("location") or {}).get("name") or ""
            out.append(
                make_job(
                    source=f"{company} (Greenhouse)",
                    company=company,
                    title=j["title"],
                    locations=[x.strip() for x in re.split(r";|\|", loc) if x.strip()],
                    url=j.get("absolute_url") or "",
                    postedAt=_iso_to_epoch(j.get("first_published") or j.get("updated_at")),
                    description=j.get("content") or "",
                )
            )
    elif ats == "ashby":
        data = get_json(f"https://api.ashbyhq.com/posting-api/job-board/{token}?includeCompensation=true", timeout=30)
        for j in data.get("jobs", []):
            title = j.get("title", "")
            if not (INTERN_RE.search(title) or (j.get("employmentType") or "").lower() == "intern"):
                continue
            if j.get("isListed") is False:
                continue
            locs = [j.get("location") or ""] + [
                (s.get("location") or "") for s in (j.get("secondaryLocations") or []) if isinstance(s, dict)
            ]
            if j.get("isRemote"):
                locs.append("Remote")
            comp = j.get("compensation") or {}
            out.append(
                make_job(
                    source=f"{company} (Ashby)",
                    company=company,
                    title=title,
                    locations=locs,
                    url=j.get("jobUrl") or "",
                    postedAt=_iso_to_epoch(j.get("publishedAt")),
                    description=j.get("descriptionPlain") or j.get("descriptionHtml") or "",
                    pay=comp.get("compensationTierSummary") or comp.get("scrapeableCompensationSalarySummary") or "",
                )
            )
    elif ats == "lever":
        data = get_json(f"https://api.lever.co/v0/postings/{token}?mode=json", timeout=30)
        for j in data if isinstance(data, list) else []:
            title = j.get("text", "")
            cats = j.get("categories") or {}
            if not (INTERN_RE.search(title) or "intern" in (cats.get("commitment") or "").lower()):
                continue
            locs = cats.get("allLocations") or [cats.get("location") or ""]
            sal = j.get("salaryRange") or {}
            pay = ""
            if sal.get("min"):
                pay = f"{sal.get('currency', 'USD')} {sal['min']:,}–{sal.get('max', sal['min']):,} / {sal.get('interval', '')}"
            out.append(
                make_job(
                    source=f"{company} (Lever)",
                    company=company,
                    title=title,
                    locations=locs,
                    url=j.get("hostedUrl") or "",
                    postedAt=int((j.get("createdAt") or 0) / 1000),
                    description=(j.get("descriptionPlain") or "")
                    + "\n"
                    + "\n".join(
                        (l.get("text", "") + "\n" + re.sub(r"<[^>]+>", " ", l.get("content", "")))
                        for l in (j.get("lists") or [])
                    ),
                    pay=pay,
                )
            )
    return out


def load_boards(path: Path) -> list[dict]:
    if not path.exists():
        return []
    data = json.loads(path.read_text())
    return [b for b in data.get("boards", []) if b.get("ats") in ("greenhouse", "ashby", "lever")]


# --------------------------------------------------------------------------
# Job export
# --------------------------------------------------------------------------


def parse_export(doc: dict, now: float) -> tuple[list[dict], dict]:
    """Turn a job-export/1 document into jobs. Raises ValueError on a wrong contract or a stale export."""
    if not str(doc.get("contract", "")).startswith(EXPORT_CONTRACT):
        raise ValueError(f"unexpected export contract {doc.get('contract')!r}")
    generated = _iso_to_epoch(doc.get("generatedAt"))
    age_h = round((now - generated) / 3600, 1) if generated else None
    if age_h is None or age_h > EXPORT_MAX_AGE_H:
        raise ValueError(f"export is stale (generatedAt {doc.get('generatedAt')!r})")
    out = []
    for r in doc.get("jobs") or []:
        if not r.get("company") or not r.get("title"):
            continue
        tracks = r.get("tracks") or []
        locs = list(r.get("locations") or [])
        if r.get("remote") and not any("remote" in l.lower() for l in locs):
            locs.append("Remote")
        j = make_job(
            source=EXPORT_SOURCE,
            company=r["company"],
            title=r["title"],
            locations=locs,
            url=r.get("url") or r.get("applyUrl") or "",
            postedAt=_iso_to_epoch(r.get("publishedAt")) or _iso_to_epoch(r.get("firstSeenAt")),
            terms=[r["season"]] if r.get("season") else [],
            category=next((EXPORT_CATEGORY[t] for t in tracks if t in EXPORT_CATEGORY), ""),
            active=r.get("status") != "closed",
            description=r.get("description") or "",
        )
        j["export"] = {"open": r.get("status") != "closed", "outcome": r.get("outcome"), "closedAt": r.get("closedAt")}
        out.append(j)
    counts = doc.get("counts") or {}
    meta = {"generatedAt": doc.get("generatedAt"), "ageHours": age_h, "jobs": len(out),
            "strong": counts.get("strong_match"), "review": counts.get("review_needed")}
    return out, meta


def fetch_export(url: str, now: float) -> tuple[list[dict], dict]:
    data = http_get(url, timeout=90, accept="application/gzip, application/json")
    if data[:2] == b"\x1f\x8b":
        data = gzip.decompress(data)
    return parse_export(json.loads(data), now)


# --------------------------------------------------------------------------
# Merge
# --------------------------------------------------------------------------


def merge(jobs: list[dict]) -> list[dict]:
    """Collapse the same role seen in several sources into one record.

    Prefers a direct-board record (it has the JD) and an ATS URL over a
    redirect link, keeps the earliest posted date, and unions the rest.
    """
    by_id: dict[str, dict] = {}
    for j in jobs:
        cur = by_id.get(j["id"])
        if cur is None:
            by_id[j["id"]] = j
            continue
        if j["description"] and not cur["description"]:
            cur["description"] = j["description"]
        if j["pay"] and not cur["pay"]:
            cur["pay"] = j["pay"]
        if (j["atsRef"] and not cur["atsRef"]) or ("vansh.nyc" in cur["url"] and "vansh.nyc" not in j["url"]):
            cur["url"], cur["atsRef"] = j["url"], j["atsRef"]
        if j["postedAt"] and (not cur["postedAt"] or j["postedAt"] < cur["postedAt"]):
            cur["postedAt"] = j["postedAt"]
        cur["active"] = cur["active"] or j["active"]
        if j.get("export"):
            prev = cur.get("export") or {"open": False}
            cur["export"] = {**prev, **j["export"], "open": prev["open"] or j["export"]["open"]}
        for k in ("locations", "terms", "degrees", "sources"):
            for v in j[k]:
                if v not in cur[k]:
                    cur[k].append(v)
        for k in ("category", "sponsorship"):
            if not cur[k] and j[k]:
                cur[k] = j[k]
    # An export that reports a posting closed is stronger evidence than an aggregator's
    # "active" flag; it wins when no export copy is open.
    for j in by_id.values():
        if j.get("export") and not j["export"]["open"]:
            j["active"] = False
    return list(by_id.values())


def fetch_all(boards_path: Path, workers: int = 12, log=print, export_url: str | None = None) -> tuple[list[dict], dict]:
    """Fetch every source in parallel. Returns (merged jobs, stats).

    `export_url` is a credential (it carries a SAS token): it never goes into stats or logs.
    """
    stats = {"sources": {}, "errors": []}
    jobs: list[dict] = []
    started = time.time()

    tasks = [("agg", s) for s in AGGREGATORS] + [("board", b) for b in load_boards(boards_path)]
    if export_url:
        tasks.insert(0, ("export", {"name": EXPORT_SOURCE, "url": export_url}))

    def run(task):
        kind, spec = task
        name = spec["company"] if kind == "board" else spec["name"]
        try:
            if kind == "export":
                rows, stats["export"] = fetch_export(spec["url"], time.time())
            else:
                rows = fetch_aggregator(spec) if kind == "agg" else fetch_board(spec)
            return name, kind, rows, None
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError, ValueError, EOFError) as e:
            err = f"{type(e).__name__}: {e}"
            if export_url:
                err = err.replace(export_url, "<export-url>").replace(export_url.split("?")[-1], "<sas>")
            return name, kind, [], err

    with ThreadPoolExecutor(max_workers=workers) as ex:
        for name, kind, rows, err in ex.map(run, tasks):
            if err:
                stats["errors"].append({"source": name, "error": err[:200]})
                log(f"  ! {name}: {err[:120]}")
                continue
            if kind in ("agg", "export"):
                stats["sources"][name] = len(rows)
            else:
                stats["sources"].setdefault("boards", 0)
                stats["sources"]["boards"] += len(rows)
            jobs.extend(rows)

    merged = merge(jobs)
    stats["raw"] = len(jobs)
    stats["merged"] = len(merged)
    if "export" in stats:
        stats["export"]["onlyExport"] = sum(1 for j in merged if j["sources"] == [EXPORT_SOURCE])
        stats["export"]["closedByExport"] = sum(1 for j in merged if j.get("export") and not j["export"]["open"])
    stats["fetchSeconds"] = round(time.time() - started, 1)
    return merged, stats
