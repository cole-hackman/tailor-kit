#!/usr/bin/env python3
"""Find each pending role's apply URL, sweep for closed postings, record both.

Usage: python3 scripts/resolve_urls.py [--feed DIR] [--export FILE] [--write-sources] [--no-network]

For each <Company>/<Role> under "1 Pending Submission/" with no posting URL yet, look in
order at: URLs in the folder's posting text, jobs in the Desk feed (--feed, an
ArtifactData out_dir holding feed/*.json), and a job export file (--export, the
jobs JSON). A feed or export job counts only when the company matches and the title
scores at or above ats.THRESHOLD in both directions, with no tie. Short links
(go.vansh.nyc) are followed to their target first. An ambiguous match stays unresolved.

Then liveness.check() runs on every role with a URL. apply-urls.json gains `live`,
`live_evidence`, `live_checked` and `resolved_by`. --write-sources adds a `Source:`
first line to a posting that has no URL on line 1. Only public GET requests are made.
"""
import datetime
import glob
import gzip
import json
import re
import sys
import urllib.parse
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ats  # noqa: E402
import liveness  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
STAGE = "1 Pending Submission"
SHORT_HOSTS = {"go.vansh.nyc"}
HOST_ATS = [("greenhouse.io", "greenhouse"), ("ashbyhq.com", "ashby"), ("lever.co", "lever"),
            ("myworkdayjobs.com", "workday"), ("icims.com", "icims"), ("oraclecloud.com", "oracle"),
            ("smartrecruiters.com", "smartrecruiters"), ("successfactors", "successfactors"),
            ("amazon.jobs", "amazon")]


def ats_of(url):
    host = urllib.parse.urlparse(url).netloc.lower()
    return next((name for needle, name in HOST_ATS if needle in host), "other")


GROUPS = ("YC Startups",)  # group folders hold <Company>/<Role> one level deeper


def companies(base):
    for c in sorted(base.iterdir()):
        if c.is_dir() and c.name in GROUPS:
            yield from companies(c)
        elif c.is_dir():
            yield c


def folders(root=ROOT):
    for company in companies(root / STAGE):
        if company.is_dir():
            for role in sorted(company.iterdir()):
                if role.is_dir():
                    yield company.name, role.name, role


def posting_files(folder):
    return [p for p in sorted(folder.glob("*.md")) if p.name not in ("packet.md", "Application_Answers.md")]


def line1_url(text):
    first = text.split("\n", 1)[0]
    m = ats.URL_RE.search(first)
    if m:
        return m.group(0)
    bare = re.search(r"\b([a-z0-9-]+(?:\.[a-z0-9-]+)+/\S+)", first, re.I)
    return "https://" + bare.group(1).rstrip(".,;)") if bare else None


def own_url(text):
    """A URL the posting itself names: line 1, else a known ATS host in the body."""
    u = line1_url(text)
    if u:
        return u
    for found in ats.find_urls(text):
        if job_like(found):
            return found
    return None


def job_like(url):
    """A posting page on a known ATS, not a logo or asset that shares its domain."""
    parsed = urllib.parse.urlparse(url)
    if re.search(r"\.(png|jpe?g|svg|gif|webp|css|js|woff2?)$", parsed.path, re.I) or "/images/" in parsed.path:
        return False
    return liveness.endpoint(url) is not None or (ats_of(url) != "other" and bool(ats.JOB_PATH.search(parsed.path)))


def load_jobs(feed_dir=None, export=None):
    jobs = []
    if feed_dir:
        for f in sorted(glob.glob(str(Path(feed_dir) / "*.json"))):
            d = json.load(open(f))
            d = d.get("data", d)
            jobs += [{"company": j["company"], "title": j["title"], "url": j["url"], "from": "feed"}
                     for j in d.get("picks", []) + d.get("more", [])]
    if export:
        raw = Path(export).read_bytes()
        raw = gzip.decompress(raw) if raw[:2] == b"\x1f\x8b" else raw
        d = json.loads(raw)
        rows = d.get("jobs", d) if isinstance(d, dict) else d
        for j in rows:
            url = j.get("url") or j.get("applyUrl") or j.get("apply_url")
            if url:
                jobs.append({"company": j.get("company", ""), "title": j.get("title", ""), "url": url, "from": "export"})
    return jobs


def match(company, role, jobs):
    co = ats.norm_name(company)
    scored = []
    for j in jobs:
        if ats.norm_name(j["company"]) != co:
            continue
        s = ats.title_score(role, j["title"])
        if s >= ats.THRESHOLD:
            scored.append((s, j))
    if not scored:
        return None
    best = max(s for s, _ in scored)
    top = [j for s, j in scored if s == best]
    # A go.vansh.nyc link and the employer's own link for one job tie on title.
    direct = [j for j in top if urllib.parse.urlparse(j["url"]).netloc.lower() not in SHORT_HOSTS]
    top = direct or top
    return top[0] if len({j["url"] for j in top}) == 1 else None


def expand(url):
    if urllib.parse.urlparse(url).netloc.lower() not in SHORT_HOSTS:
        return url
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": liveness.UA})
    try:
        with urllib.request.urlopen(req, timeout=liveness.TIMEOUT, context=liveness.ctx()) as r:
            return r.geturl()
    except Exception:  # noqa: BLE001
        return url


def main(argv):
    def opt(name):
        return argv[argv.index(name) + 1] if name in argv else None
    network = "--no-network" not in argv
    store = ats.load_store()
    jobs = load_jobs(opt("--feed"), opt("--export"))
    today = datetime.date.today().isoformat()
    counts = {}
    for company, role, folder in folders():
        key = f"{company}/{role}"
        e = store.get(key) or {"company": company, "role": role, "status": "unresolved"}
        url = e.get("posting_url") or e.get("apply_url")
        how = e.get("resolved_by") or ("ats.py" if url else None)
        files = posting_files(folder)
        text = files[0].read_text(errors="ignore") if files else ""
        if not url:
            found = own_url(text)
            if found:
                url, how = found, "posting"
            else:
                hit = match(company, role, jobs)
                if hit:
                    url, how = hit["url"], hit["from"]
        if url:
            if network:
                url = expand(url)
            e["posting_url"] = url
            e.setdefault("apply_url", url)
            e["resolved_by"] = how
            e["ats"] = e.get("ats") or ats_of(url)
            if network:
                e["live"], e["live_evidence"] = liveness.check(url)
                e["live_checked"] = today
            if "--write-sources" in argv and files and not line1_url(text):
                files[0].write_text(f"Source: {url} (resolved by scripts/resolve_urls.py from {how}, {today})\n\n" + text)
        e["checked"] = today
        store[key] = e
        label = "no url" if not url else e.get("live", "unchecked")
        counts[label] = counts.get(label, 0) + 1
        print(f"{label:9} {(e.get('ats') or '-'):15} {how or '-':9} {key}")
    ats.save_store(store)
    print("summary", counts)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
