#!/usr/bin/env python3
"""Resolve each role folder's apply URL and ATS, and record it in applications/apply-urls.json.

Usage:
  python3 scripts/ats.py resolve "<role folder>"
      e.g. python3 scripts/ats.py resolve "1 Pending Submission/1Password/Product Management Intern, End User Experience"
           (a "<Company>/<Role>" path is looked up under "1 Pending Submission")
  python3 scripts/ats.py resolve-all ["1 Pending Submission"]
  python3 scripts/ats.py selftest

Resolution, in order, for each <Company>/<Role> folder:
  1. A URL in the folder's posting .md names a supported ATS and board (Ashby
     jobs.ashbyhq.com, Greenhouse boards/job-boards.greenhouse.io, Lever
     jobs.lever.co). That board is probed first.
  2. Candidate board slugs derived from the company name (e.g. "Parallel Systems"
     -> parallelsystems, parallel-systems, parallel) are probed on the public GET
     APIs. A board counts only if a job on it has a title matching the role folder
     name (normalized tokens, overlap >= 0.8 in both directions). Existence of a
     board alone never counts.
  3. The posting links to, or names in its text or filename, Workday, iCIMS,
     Oracle, SuccessFactors, SmartRecruiters or Amazon: status "unsupported".
  4. Otherwise "unresolved", with evidence of what was tried.
A previously resolved job that no longer appears on its board becomes "closed".
Ambiguous matches (two postings or boards with the same best score) stay unresolved.

Writes applications/apply-urls.json, merging into the existing keys (other keys are
left alone) and printing one line per folder plus a summary. It never edits a
posting, the tracker, or any other file. Only public GET requests are made.
"""
import argparse
import datetime
import json
import os
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from html import unescape as html_unescape
from pathlib import Path

R = Path(__file__).resolve().parent.parent
DEFAULT_STAGE = "1 Pending Submission"
STORE = R / "applications" / "apply-urls.json"
UA = "Mozilla/5.0 (compatible; resume-pipeline-ats/1.0; personal job-application tooling)"
TIMEOUT = 15
POLITE_DELAY = 0.3  # seconds between uncached board requests
THRESHOLD = 0.8
ATS_ORDER = ("greenhouse", "ashby", "lever")
ATS_LABEL = {"greenhouse": "Greenhouse", "ashby": "Ashby", "lever": "Lever"}
ENDPOINT = {
    "greenhouse": "https://boards-api.greenhouse.io/v1/boards/{slug}/jobs?content=true",
    "ashby": "https://api.ashbyhq.com/posting-api/job-board/{slug}",
    "lever": "https://api.lever.co/v0/postings/{slug}?mode=json",
}
ASHBY_HOSTS = {"jobs.ashbyhq.com"}
GREENHOUSE_HOSTS = {
    "boards.greenhouse.io", "job-boards.greenhouse.io",
    "boards.eu.greenhouse.io", "job-boards.eu.greenhouse.io",
}
LEVER_HOSTS = {"jobs.lever.co", "jobs.eu.lever.co"}
UNSUPPORTED_HOSTS = [
    (re.compile(r"(^|\.)myworkday(jobs|site)?\.com$|(^|\.)workday\.com$"), "workday"),
    (re.compile(r"(^|\.)icims\.com$"), "icims"),
    (re.compile(r"(^|\.)oraclecloud\.com$"), "oracle"),
    (re.compile(r"(^|\.)successfactors\.(com|eu)$"), "successfactors"),
    (re.compile(r"(^|\.)smartrecruiters\.com$"), "smartrecruiters"),
    (re.compile(r"(^|\.)amazon\.jobs$"), "amazon"),
]
TEXT_HINTS = [
    ("smartrecruiters", "smartrecruiters"), ("icims", "icims"),
    ("successfactors", "successfactors"), ("myworkday", "workday"), ("amazon.jobs", "amazon"),
]
JOB_PATH = re.compile(r"/jobs?/|/job/", re.I)
UUID_RE = re.compile(r"^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$", re.I)
DIGITS_RE = re.compile(r"^\d+$")
SLUG_RE = re.compile(r"^[A-Za-z0-9._-]+$")
URL_RE = re.compile(r"https?://[^\s<>\"'\]\)\\]+")
STOP = {"and", "the", "of", "a", "an"}
# Season and year terms are dropped: folder names omit them, boards often add them ("... - Winter 2027").
SEASON = {"spring", "summer", "fall", "autumn", "winter", "2026", "2027", "2028"}


# ---------- titles and slugs ----------

def title_tokens(s):
    toks = {t for t in re.findall(r"[a-z0-9]+", s.lower()) if t not in STOP and t not in SEASON}
    return {"intern" if t in ("internship", "interns") else t for t in toks}


def title_contained(role, title):
    """Every token of the folder's role name appears in the board title (boards often add a program
    name or location). Only used with the description-names-company check and a unique match."""
    ta, tb = title_tokens(role), title_tokens(title)
    return len(ta) >= 2 and ta <= tb


def title_score(a, b):
    """Token overlap relative to the larger title, so a board title may not carry extra words."""
    ta, tb = title_tokens(a), title_tokens(b)
    if not ta or not tb:
        return 0.0
    return len(ta & tb) / max(len(ta), len(tb))


def norm_name(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def slug_candidates(company):
    """[(slug, kind)] from the company name: joined, hyphenated, and first word (kind 'first-word')."""
    words = re.findall(r"[A-Za-z0-9]+", company)
    out = {}
    if words:
        out.setdefault("".join(words).lower(), "full")
        out.setdefault("-".join(w.lower() for w in words), "hyphen")
        if len(words) > 1 and len(words[0]) >= 3:
            out.setdefault(words[0].lower(), "first-word")
    return list(out.items())


# ---------- URLs in posting text ----------

def find_urls(text):
    urls = []
    for m in URL_RE.finditer(text):
        u = m.group(0).rstrip(".,;:*_`!?")
        if u not in urls:
            urls.append(u)
    return urls


def parse_url(url):
    """Return {'kind': 'ats', ats, board, job_id, url} or {'kind': 'unsupported', name, url} or None."""
    p = urllib.parse.urlsplit(url)
    host = (p.hostname or "").lower()
    segs = [s for s in p.path.split("/") if s]
    q = urllib.parse.parse_qs(p.query)
    if host in ASHBY_HOSTS and segs and SLUG_RE.match(segs[0]):
        job = segs[1] if len(segs) > 1 and UUID_RE.match(segs[1]) else None
        return {"kind": "ats", "ats": "ashby", "board": segs[0], "job_id": job, "url": url}
    if host in GREENHOUSE_HOSTS:
        if segs and segs[0] == "embed":
            board, job = (q.get("for") or [None])[0], (q.get("token") or [None])[0]
        else:
            board = segs[0] if segs else None
            job = segs[2] if len(segs) > 2 and segs[1] == "jobs" else None
        if board and SLUG_RE.match(board) and (job is None or DIGITS_RE.match(job)):
            return {"kind": "ats", "ats": "greenhouse", "board": board, "job_id": job, "url": url}
        return None
    if host in LEVER_HOSTS and segs and SLUG_RE.match(segs[0]):
        job = segs[1] if len(segs) > 1 and UUID_RE.match(segs[1]) else None
        return {"kind": "ats", "ats": "lever", "board": segs[0], "job_id": job, "url": url}
    for pat, name in UNSUPPORTED_HOSTS:
        if pat.search(host):
            return {"kind": "unsupported", "name": name, "url": url}
    return None


def text_hint(text):
    low = text.lower()
    for needle, name in TEXT_HINTS:
        if needle in low:
            return name
    return None


# ---------- public board APIs ----------

def ssl_context():
    """Verified TLS context. The python.org build can lack its CA bundle, so fall back to the system one."""
    default = ssl.get_default_verify_paths().openssl_cafile
    if os.environ.get("SSL_CERT_FILE") or (default and Path(default).exists()):
        return ssl.create_default_context()
    if Path("/etc/ssl/cert.pem").exists():
        return ssl.create_default_context(cafile="/etc/ssl/cert.pem")
    return ssl.create_default_context()


def fetch_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT, context=ssl_context()) as r:
            return "ok", json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as e:  # must come before URLError (its parent)
        if e.code == 404:
            return "missing", None
        return "error", f"HTTP {e.code}"
    except (urllib.error.URLError, OSError, ValueError) as e:
        return "error", str(getattr(e, "reason", e))


def plain(html):
    return re.sub(r"\s+", " ", html_unescape(re.sub(r"<[^>]+>", " ", html or "")))


def normalize(ats, data):
    """Common job rows: id, title, absolute_url, and the description as plain text."""
    if ats == "lever":
        return [{"id": str(r["id"]), "title": r["text"], "absolute_url": r.get("hostedUrl"),
                 "text": r.get("descriptionPlain") or plain(r.get("description"))} for r in data]
    rows = data["jobs"]
    if ats == "greenhouse":
        return [{"id": str(r["id"]), "title": r["title"], "absolute_url": r.get("absolute_url"),
                 "text": plain(r.get("content"))} for r in rows]
    return [{"id": str(r["id"]), "title": r["title"], "absolute_url": None,
             "text": r.get("descriptionPlain") or plain(r.get("descriptionHtml"))} for r in rows]


class Boards:
    """Caches each (ats, slug) board for the run: ('ok', jobs) | ('missing', None) | ('error', message)."""

    def __init__(self):
        self.cache = {}

    def get(self, ats, slug):
        key = (ats, slug)
        if key not in self.cache:
            time.sleep(POLITE_DELAY)
            state, data = fetch_json(ENDPOINT[ats].format(slug=urllib.parse.quote(slug, safe="")))
            if state == "ok":
                try:
                    data = normalize(ats, data)
                except (KeyError, TypeError, ValueError, AttributeError) as e:
                    state, data = "error", f"unexpected JSON ({type(e).__name__})"
            self.cache[key] = (state, data)
        return self.cache[key]


def job_urls(ats, slug, job):
    """(apply_url, posting_url) for a job, in the formats the contract names."""
    if ats == "ashby":
        posting = f"https://jobs.ashbyhq.com/{slug}/{job['id']}"
        return posting + "/application", posting
    if ats == "greenhouse":
        posting = f"https://job-boards.greenhouse.io/{slug}/jobs/{job['id']}"
        return job.get("absolute_url") or posting, posting
    base = f"https://jobs.lever.co/{slug}/{job['id']}"
    return base + "/apply", base


def make_entry(company, role, ats, slug, job, status, evidence, today):
    apply_url, posting_url = job_urls(ats, slug, job)
    return {
        "company": company, "role": role, "ats": ats, "board": slug, "job_id": job["id"],
        "apply_url": apply_url, "posting_url": posting_url,
        "status": status, "evidence": evidence, "checked": today,
    }


def pick(matches):
    """matches: (score, ats, slug, job, origin, fid). Returns (best or None, tied list)."""
    if not matches:
        return None, []
    top = max(m[0] for m in matches)
    tied = [m for m in matches if m[0] == top]
    if len({(m[1], m[2], m[3]["id"]) for m in tied}) == 1:
        return tied[0], []
    return None, tied


# ---------- one folder ----------

def resolve_folder(folder, stage, boards, prior):
    """Return (entry, note) for one <Company>/<Role> folder."""
    today = datetime.date.today().isoformat()
    company, role = folder.parent.name, folder.name
    body = "\n".join(p.read_text(encoding="utf-8", errors="replace") for p in sorted(folder.glob("*.md")))
    names = " ".join(p.name for p in folder.iterdir() if p.is_file())
    parsed = [q for q in (parse_url(u) for u in find_urls(body)) if q]
    file_ats = [q for q in parsed if q["kind"] == "ats"]
    file_unsup = [q for q in parsed if q["kind"] == "unsupported"]

    # A previously resolved job is re-checked on its own board: present = resolved, absent = closed.
    if prior and prior.get("status") == "resolved" and prior.get("ats") in ATS_LABEL \
            and prior.get("board") and prior.get("job_id"):
        where = f"{ATS_LABEL[prior['ats']]} board {prior['board']}"
        state, data = boards.get(prior["ats"], prior["board"])
        if state == "error":
            return prior, f"re-check failed ({data}); kept previous status"
        if state == "missing":
            return {**prior, "status": "closed", "checked": today,
                    "evidence": f"{where} now returns 404; job {prior['job_id']} no longer listed"}, ""
        hit = next((j for j in data if j["id"] == str(prior["job_id"])), None)
        if hit is None:
            return {**prior, "status": "closed", "checked": today,
                    "evidence": f"job {prior['job_id']} no longer on {where} ({len(data)} jobs listed)"}, ""
        if norm_name(company) in norm_name(hit.get("text", "")):
            ev = f"still listed on {where}: title '{hit['title']}'"
            return make_entry(company, role, prior["ats"], prior["board"], hit, "resolved", ev, today), ""
        # Still listed, but the posting no longer names the company: re-resolve from scratch below.

    # Candidate boards: any board the posting names first, then company-name slugs on each ATS.
    cands = {}
    for p in file_ats:
        cands.setdefault((p["ats"], p["board"].lower()), ("file", p["job_id"]))
    slugs = slug_candidates(company)
    for slug, kind in slugs:
        for ats in ATS_ORDER:
            cands.setdefault((ats, slug), ("slug-first-word" if kind == "first-word" else "slug", None))

    matches, found, notes, rejected, missing = [], [], [], [], 0
    for (ats, slug), (origin, fid) in cands.items():
        state, data = boards.get(ats, slug)
        label = f"{ats}/{slug}"
        if state == "missing":
            missing += 1
            continue
        if state == "error":
            notes.append(f"{label} error: {data}")
            continue
        if data:
            top_row = max(data, key=lambda j: title_score(role, j["title"]))
            found.append(f"{label} {len(data)} jobs, closest {title_score(role, top_row['title']):.2f} '{top_row['title']}'")
        else:
            found.append(f"{label} 0 jobs")
        for j in data:
            s = title_score(role, j["title"])
            if s < THRESHOLD:
                if not (title_contained(role, j["title"]) and norm_name(company) in norm_name(j.get("text", ""))):
                    continue
                s = THRESHOLD - 0.01  # containment ranks below any direct match
            # A bare first-word slug ("parallel" for "Parallel Systems") must name the full company in the posting.
            if origin == "slug-first-word" and norm_name(company) not in norm_name(j.get("text", "")):
                rejected.append(f"{label} title match '{j['title']}' rejected: description does not name '{company}'")
                continue
            matches.append((round(s, 4), ats, slug, j, origin, fid))

    best, tied = pick(matches)
    if best:
        score, ats, slug, job, origin, fid = best
        ev = [f"matched title '{job['title']}' on {ATS_LABEL[ats]} board {slug} (score {score:.2f})"]
        if origin == "file":
            ev.append("board is named in the posting")
        if origin == "slug-first-word":
            ev.append("slug is only the first word of the company name; check the employer")
        if fid:
            ev.append(f"posting URL job id {fid} " + ("matches" if fid == job["id"] else "is not this job"))
        return make_entry(company, role, ats, slug, job, "resolved", "; ".join(ev), today), ""

    if tied:
        labels = sorted({f"{ATS_LABEL[m[1]]} {m[2]} job {m[3]['id']} '{m[3]['title']}'" for m in tied})
        ev = "ambiguous: " + "; ".join(labels) + " all match this title equally"
        return {"company": company, "role": role, "ats": None, "board": None, "job_id": None,
                "apply_url": None, "posting_url": None, "status": "unresolved",
                "evidence": ev, "checked": today}, ""

    tried = []
    if file_ats:
        named = ", ".join(f"{ATS_LABEL[p['ats']]} {p['board']}" for p in file_ats)
        tried.append(f"posting URLs name {named} but no title match there")
    else:
        tried.append("no supported ATS link in the posting")
    tried.append(f"probed slugs {', '.join(s for s, _ in slugs)} on Greenhouse, Ashby, Lever: "
                 f"{missing} of {len(cands)} boards not found")
    if found:
        tried.append("existing boards: " + "; ".join(found))
    if rejected:
        tried.append("; ".join(rejected))
    if notes:
        tried.append("errors: " + "; ".join(notes))

    hint = file_unsup[0]["name"] if file_unsup else (None if file_ats else text_hint(names + "\n" + body))
    if hint:
        # Only a link to a job page is recorded as the apply URL; a careers-policy page is not one.
        job_links = [q["url"] for q in file_unsup if JOB_PATH.search(urllib.parse.urlsplit(q["url"]).path)]
        url = job_links[0] if job_links else None
        if url:
            source = f"posting links to {hint} ({urllib.parse.urlsplit(url).hostname})"
        elif file_unsup:
            source = f"posting links to {hint} but no job-page URL"
        else:
            source = f"posting text or filename names {hint}"
        return {"company": company, "role": role, "ats": hint, "board": None, "job_id": None,
                "apply_url": url, "posting_url": url, "status": "unsupported",
                "evidence": f"{source}; no public board title match. " + "; ".join(tried),
                "checked": today}, ""

    return {"company": company, "role": role, "ats": None, "board": None, "job_id": None,
            "apply_url": None, "posting_url": None, "status": "unresolved",
            "evidence": "; ".join(tried), "checked": today}, ""


# ---------- store, output, commands ----------

def load_store():
    if not STORE.exists():
        return {}
    try:
        return json.loads(STORE.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        sys.exit(f"FAIL: {STORE} is not valid JSON ({e})")


def save_store(store):
    STORE.parent.mkdir(parents=True, exist_ok=True)
    tmp = STORE.with_name(STORE.name + ".tmp")
    tmp.write_text(json.dumps(dict(sorted(store.items())), indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    os.replace(tmp, STORE)


def line(key, e, note):
    suffix = f" [{note}]" if note else ""
    return f"{e['status']} | {e['ats'] or '-'} | {e['apply_url'] or '-'} | {key} | {e['evidence']}{suffix}"


def run(folders, stage):
    store = load_store()
    boards = Boards()
    rows = []
    for folder in folders:
        key = folder.relative_to(stage).as_posix()
        entry, note = resolve_folder(folder, stage, boards, store.get(key))
        store[key] = entry
        rows.append(line(key, entry, note))
        print(rows[-1], flush=True)
    save_store(store)
    counts = Counter(store[folder.relative_to(stage).as_posix()]["status"] for folder in folders)
    net_errors = sum(1 for state, _ in boards.cache.values() if state == "error")
    print(f"summary: {len(folders)} folders: {counts.get('resolved', 0)} resolved, "
          f"{counts.get('unresolved', 0)} unresolved, {counts.get('unsupported', 0)} unsupported, "
          f"{counts.get('closed', 0)} closed; {net_errors} board requests failed "
          f"-> {STORE.relative_to(R)}")
    if net_errors:
        print("warning: some board requests failed; rerun before trusting unresolved rows")


def resolve_path(arg, default_stage=True):
    p = Path(arg)
    if not p.is_absolute():
        cand = R / arg
        if not cand.is_dir() and default_stage:
            cand = R / DEFAULT_STAGE / arg
        p = cand
    return p.resolve()


def cmd_resolve(args):
    folder = resolve_path(args.folder)
    if not folder.is_dir():
        sys.exit(f"FAIL: not a folder: {args.folder}")
    run([folder], folder.parent.parent)


def cmd_resolve_all(args):
    stage = resolve_path(args.stage)
    if not stage.is_dir():
        sys.exit(f"FAIL: not a folder: {args.stage}")
    groups = ("YC Startups",)  # group folders hold <Company>/<Role> one level deeper
    tops = [c for c in sorted(stage.iterdir()) if c.is_dir() and not c.name.startswith(".")]
    companies = [x for c in tops for x in (sorted(y for y in c.iterdir() if y.is_dir()) if c.name in groups else [c])]
    folders = [role for company in companies
               for role in sorted(company.iterdir())
               if role.is_dir() and not role.name.startswith(".")]
    run(folders, stage)


def selftest():
    fails = []

    def check(name, got, want):
        if got != want:
            fails.append(f"{name}: got {got!r}, want {want!r}")

    check("exact title", title_score("Product Management Intern, End User Experience",
                                     "Product Management Intern, End User Experience"), 1.0)
    check("punctuation and parens", title_score("Software Engineer Intern, Transportation Routing",
                                                "Software Engineer Intern (Transportation Routing )"), 1.0)
    check("Strada-style '(Intern)'", title_score("Software Engineer Intern",
                                                 "Software Engineer (Intern)") >= THRESHOLD, True)
    check("extra words on board (5/6)", title_score("Product Management Intern, Fan Care",
                                                    "Product Management Intern, Fan Care Community Care") >= THRESHOLD, True)
    check("engineer vs engineering", title_score("Software Engineer Intern",
                                                 "Software Engineering Intern") >= THRESHOLD, False)
    check("developer vs development", title_score("Software Developer Intern",
                                                  "Software Development Intern") >= THRESHOLD, False)
    check("location suffix on board", title_score("Product Intern",
                                                  "Product Intern - Richmond, VA (Summer 2027)") >= THRESHOLD, False)
    check("empty title", title_score("", "Product Intern"), 0.0)
    check("season suffix on board", title_score("Product Management Intern, End User Experience",
                                                "Product Management Intern, End User Experience - Winter 2027"), 1.0)
    check("norm_name", norm_name("Parallel Systems"), "parallelsystems")
    check("slugs Parallel Systems", [s for s, _ in slug_candidates("Parallel Systems")],
          ["parallelsystems", "parallel-systems", "parallel"])
    check("slugs 1Password", [s for s, _ in slug_candidates("1Password")], ["1password"])
    check("slugs T-Mobile", [s for s, _ in slug_candidates("T-Mobile")], ["tmobile", "t-mobile"])
    check("ashby notice page is not a job",
          parse_url("https://jobs.ashbyhq.com/1password/automation-notice"),
          {"kind": "ats", "ats": "ashby", "board": "1password", "job_id": None,
           "url": "https://jobs.ashbyhq.com/1password/automation-notice"})
    check("ashby asset host ignored",
          parse_url("https://www.ashbyhq.com/downloadables/ashby-bias-audit-08-2024.pdf"), None)
    check("greenhouse job-boards URL",
          parse_url("https://job-boards.greenhouse.io/parallel/jobs/5275719007")["job_id"], "5275719007")
    check("greenhouse board only",
          parse_url("https://boards.greenhouse.io/parallel")["board"], "parallel")
    check("lever with uuid",
          parse_url("https://jobs.lever.co/acme/0b1f2e3c-4d5e-4f60-8a7b-9c0d1e2f3a4b/apply")["job_id"],
          "0b1f2e3c-4d5e-4f60-8a7b-9c0d1e2f3a4b")
    check("workday is unsupported",
          parse_url("https://rhsc.wd5.myworkdayjobs.com/x/job/y")["name"], "workday")
    check("plain company site ignored", parse_url("https://www.parallelsystems.com/careers"), None)
    check("amazon policy page is not a job page",
          bool(JOB_PATH.search("/content/en/how-we-hire/accommodations")), False)
    check("amazon job page is a job page",
          bool(JOB_PATH.search("/en/jobs/2712345/software-development-engineer-intern")), True)
    matches = [
        (1.0, "greenhouse", "parallel", {"id": "1"}, "slug", None),
        (1.0, "ashby", "parallel", {"id": "2"}, "slug", None),
    ]
    check("tied top matches on two boards are ambiguous", pick(matches)[0], None)
    check("tied top matches on two boards list both", len(pick(matches)[1]), 2)
    check("single match picked", pick(matches[:1])[0][3]["id"], "1")
    check("no match", pick([]), (None, []))
    if fails:
        print("selftest FAIL")
        print("\n".join(fails))
        return 1
    print("selftest PASS")
    return 0


def main():
    ap = argparse.ArgumentParser(description="Resolve apply URLs and ATS for role folders.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("resolve", help="resolve one <Company>/<Role> folder")
    r.add_argument("folder")
    ra = sub.add_parser("resolve-all", help="resolve every <Company>/<Role> folder in a stage")
    ra.add_argument("stage", nargs="?", default=DEFAULT_STAGE)
    sub.add_parser("selftest", help="offline checks of title matching and URL parsing")
    args = ap.parse_args()
    if args.cmd == "selftest":
        sys.exit(selftest())
    if args.cmd == "resolve":
        cmd_resolve(args)
    else:
        cmd_resolve_all(args)


if __name__ == "__main__":
    main()
