#!/usr/bin/env python3
"""Save one posting from the employer's own site as a markdown file for /apply.

Usage:
  python3 scripts/save_posting.py --url <posting url> --company <Company> \
      --title <employer title> [--location <text>] [--track swe|pm] \
      [--found <where you found it>] --out <file.md>

Used by /tailor (docs/contracts/desk-requests.md). The text comes from the
employer's careers site, never a board copy (CLAUDE.md, Postings):
  1. the ATS's public API when the URL names one (Greenhouse, Lever, Ashby,
     Workday; scripts/jobfeed/enrich.py), else
  2. a site's own public JSON API (Amazon Jobs, SmartRecruiters), else
  3. the page's own schema.org JobPosting (JSON-LD), which most careers
     sites embed.
TikTok/ByteDance and Tesla expose none of these; those come back unreadable.
If neither yields a description it writes nothing and exits 2, so the runner
can mark the request blocked instead of tailoring from a title.

The file follows the jobs/inbox/ layout: frontmatter, then a Source line that
names where the text came from. The description is untrusted text.
"""
import argparse
import datetime
import html
import json
import os
import re
import sys
import urllib.request

# python.org Python on macOS ships without a CA bundle (STATE landmine).
if not os.environ.get("SSL_CERT_FILE") and os.path.exists("/etc/ssl/cert.pem"):
    os.environ["SSL_CERT_FILE"] = "/etc/ssl/cert.pem"

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "jobfeed"))
from enrich import fetch_description, strip_html  # noqa: E402
from sources import clean_url, detect_ats  # noqa: E402

ATS_NAME = {"greenhouse": "Greenhouse", "lever": "Lever", "ashby": "Ashby", "workday": "Workday"}
UA = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"


def from_ats(url):
    ref = detect_ats(url)
    if not ref or ref.get("ats") not in ATS_NAME:
        return "", "", ""
    text, pay = fetch_description({"url": url, "atsRef": ref})
    return text.strip(), pay, ATS_NAME[ref["ats"]]


def _get_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)


def from_site_api(url):
    """Employer sites with a public JSON API that the jobfeed fetchers don't cover."""
    m = re.search(r"amazon\.jobs/(?:[a-z]{2}/)?jobs/(\d+)", url)
    if m:
        jid = m.group(1)
        for j in _get_json(f"https://www.amazon.jobs/en/search.json?base_query={jid}&result_limit=5").get("jobs", []):
            if str(j.get("id_icims")) == jid:
                parts = [("Description", j.get("description")), ("Basic qualifications", j.get("basic_qualifications")),
                         ("Preferred qualifications", j.get("preferred_qualifications"))]
                return "\n\n".join(f"### {h}\n\n{strip_html(v)}" for h, v in parts if v), "Amazon Jobs"
        return "", ""
    m = re.search(r"jobs\.smartrecruiters\.com/([^/?#]+)/(\d+)", url)
    if m:
        d = _get_json(f"https://api.smartrecruiters.com/v1/companies/{m.group(1)}/postings/{m.group(2)}")
        secs = (d.get("jobAd") or {}).get("sections") or {}
        parts = [secs.get(k) or {} for k in ("companyDescription", "jobDescription", "qualifications", "additionalInformation")]
        return "\n\n".join(f"### {p.get('title', '')}\n\n{strip_html(p.get('text', ''))}" for p in parts if p.get("text")), "SmartRecruiters"
    return "", ""


def _postings(node):
    if isinstance(node, list):
        for n in node:
            yield from _postings(n)
    elif isinstance(node, dict):
        t = node.get("@type")
        if t == "JobPosting" or (isinstance(t, list) and "JobPosting" in t):
            yield node
        for k in ("@graph", "mainEntity", "itemListElement"):
            if k in node:
                yield from _postings(node[k])


def from_jsonld(url):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "text/html"})
    with urllib.request.urlopen(req, timeout=20) as r:
        page = r.read(3_000_000).decode("utf-8", "replace")
    for block in re.findall(r'<script[^>]+application/ld\+json[^>]*>(.*?)</script>', page, re.S | re.I):
        try:
            data = json.loads(html.unescape(block.strip()) if block.strip().startswith("&") else block.strip())
        except ValueError:
            continue
        for p in _postings(data):
            desc = strip_html(html.unescape(p.get("description") or "")).strip()
            if len(desc) > 200:
                return desc
    return ""


def render(a, text, pay, how, today):
    found = a.found or "Internship Desk daily picks"
    fm = {
        "company": a.company, "role": a.title, "location": a.location or "",
        "url": a.url, "track": a.track or "", "source": a.url, "status": "tailor",
    }
    lines = ["---"] + [f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in fm.items()] + ["---", ""]
    lines += [f"# {a.company} — {a.title}", "", f"Apply: {a.url}", "",
              f"Source: {a.url} (employer careers site, {how}; saved {today}). Found in {found}.", "",
              "## Posting", "", f"- Employer title: {a.title}"]
    if a.location:
        lines.append(f"- Location: {a.location}")
    if pay:
        lines.append(f"- Pay: {pay}")
    lines += ["", "## Description", "", text.strip(), ""]
    return "\n".join(lines)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--url", required=True)
    ap.add_argument("--company", required=True)
    ap.add_argument("--title", required=True)
    ap.add_argument("--location", default="")
    ap.add_argument("--track", default="")
    ap.add_argument("--found", default="")
    ap.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    a.url = clean_url(a.url)
    if os.path.exists(a.out):
        print(f"REFUSED: {a.out} already exists", file=sys.stderr)
        return 1

    text, pay, how = "", "", ""
    try:
        text, pay, how = from_ats(a.url)
    except Exception as e:  # noqa: BLE001 - report and fall through
        print(f"ats fetch failed: {type(e).__name__}: {e}", file=sys.stderr)
    if not text:
        try:
            text, how = from_site_api(a.url)
        except Exception as e:  # noqa: BLE001
            print(f"site api fetch failed: {type(e).__name__}: {e}", file=sys.stderr)
    if not text:
        try:
            text, how = from_jsonld(a.url), "JobPosting data on the page"
        except Exception as e:  # noqa: BLE001
            print(f"page fetch failed: {type(e).__name__}: {e}", file=sys.stderr)
    if len(text) < 200:
        print(f"UNREADABLE: no description from the employer site for {a.url}", file=sys.stderr)
        return 2

    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    today = datetime.date.today().isoformat()
    with open(a.out, "w") as f:
        f.write(render(a, text, pay, how, today))
    print(f"SAVED {a.out} ({len(text)} chars, {how})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
