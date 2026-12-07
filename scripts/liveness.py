#!/usr/bin/env python3
"""Per-URL liveness for a filed posting, from public ATS endpoints.

Importable: check(url) -> ("active" | "expired" | "unknown", evidence).
CLI: python3 scripts/liveness.py <url>

The rung logic follows career-ops liveness-api.mjs (commit ff56c249; see
docs/third-party/career-ops-NOTICE.md). Conservative by design: "expired" needs a
definite answer, a 404/410 from a per-job endpoint or an Ashby board that no longer
lists the job. Anything else is "unknown", because a false "expired" costs a real role.
"""
import json
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request

UA = "Mozilla/5.0 (compatible; resume-pipeline-liveness/1.0; personal job-application tooling)"
TIMEOUT = 15


def ctx():
    for path in ("/etc/ssl/cert.pem",):
        try:
            return ssl.create_default_context(cafile=path)
        except OSError:
            continue
    return ssl.create_default_context()


def get(url, accept="application/json"):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": accept})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT, context=ctx()) as r:
            return r.status, r.read()
    except urllib.error.HTTPError as e:
        return e.code, b""
    except (urllib.error.URLError, TimeoutError, OSError):
        return None, b""


def endpoint(url):
    """(ats, api url, job id) for a posting URL this module can check, else None."""
    u = urllib.parse.urlparse(url)
    host, path = u.netloc.lower(), u.path
    q = urllib.parse.parse_qs(u.query)
    if "greenhouse.io" in host:
        m = re.search(r"^/([^/]+)/jobs/(\d+)", path)
        if m:
            return "greenhouse", f"https://boards-api.greenhouse.io/v1/boards/{m[1]}/jobs/{m[2]}", m[2]
        if q.get("gh_jid") and q.get("for"):
            return "greenhouse", f"https://boards-api.greenhouse.io/v1/boards/{q['for'][0]}/jobs/{q['gh_jid'][0]}", q["gh_jid"][0]
    if host in ("jobs.lever.co", "jobs.eu.lever.co"):
        m = re.search(r"^/([^/]+)/([0-9a-f-]{36})", path)
        if m:
            base = "api.eu.lever.co" if ".eu." in host else "api.lever.co"
            return "lever", f"https://{base}/v0/postings/{m[1]}/{m[2]}", m[2]
    if host == "jobs.ashbyhq.com":
        m = re.search(r"^/([^/]+)/([0-9a-f-]{36})", path)
        if m:
            return "ashby", f"https://api.ashbyhq.com/posting-api/job-board/{m[1]}", m[2]
    m = re.match(r"^([a-z0-9-]+)\.wd(\d+)\.myworkdayjobs\.com$", host)
    if m:
        parts = [p for p in path.split("/") if p]
        if parts and re.fullmatch(r"[a-z]{2}-[A-Z]{2}", parts[0]):
            parts = parts[1:]
        if len(parts) >= 3 and parts[1] == "job":
            site, rest = parts[0], "/".join(parts[2:])
            return "workday", f"https://{host}/wday/cxs/{m[1]}/{site}/job/{rest}", rest
    return None


def check(url):
    ep = endpoint(url or "")
    if not ep:
        return "unknown", "no public endpoint for this host"
    ats, api, job = ep
    status, body = get(api)
    if status is None:
        return "unknown", f"{ats}: network error"
    if ats == "ashby":
        if status != 200:
            return "unknown", f"ashby board HTTP {status}"
        try:
            jobs = json.loads(body).get("jobs")
        except ValueError:
            return "unknown", "ashby board unreadable"
        if not isinstance(jobs, list):
            return "unknown", "ashby board shape changed"
        hit = next((j for j in jobs if job in (j.get("id"), (j.get("jobUrl") or "").rstrip("/").split("/")[-1])), None)
        return ("active", "listed on the Ashby board") if hit else ("expired", "not on the Ashby board")
    if status == 200:
        return "active", f"{ats} job endpoint 200"
    if status in (404, 410):
        return "expired", f"{ats} job endpoint {status}"
    return "unknown", f"{ats} HTTP {status}"


if __name__ == "__main__":
    print(check(sys.argv[1]))
