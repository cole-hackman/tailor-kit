"""Fetch job descriptions for shortlisted listings and extract what matters.

Covers Greenhouse, Ashby, Lever and Workday (about two thirds of recent
listings). Everything extracted is a plain regex over the description, so a
card can always show the sentence a flag came from.
"""

from __future__ import annotations

import html
import json
import re
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from sources import UA, get_json, detect_ats, clean_url

_ashby_cache: dict[str, dict] = {}


def strip_html(s: str) -> str:
    s = html.unescape(s or "")
    s = re.sub(r"(?i)<\s*(br|/p|/li|/h\d|/div)\s*/?>", "\n", s)
    s = re.sub(r"(?i)<li[^>]*>", "\n• ", s)
    s = re.sub(r"<[^>]+>", " ", s)
    s = html.unescape(s)
    s = re.sub(r"[ \t\xa0]+", " ", s)
    s = re.sub(r"\n\s*\n+", "\n", s)
    return s.strip()


def resolve_redirect(url: str, timeout: float = 10) -> str:
    """vanshb03 links are short redirects; follow them to the ATS URL."""
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.geturl()
    except Exception:
        return url


def fetch_description(job: dict) -> tuple[str, str]:
    """Return (plain-text description, pay string) or ("", "")."""
    ref = job.get("atsRef")
    if not ref and "vansh.nyc" in job.get("url", ""):
        real = clean_url(resolve_redirect(job["url"]))
        if real != job["url"]:
            job["url"] = real
            job["atsRef"] = ref = detect_ats(real)
    if not ref:
        return "", ""
    ats = ref["ats"]
    if ats == "greenhouse":
        d = get_json(f"https://boards-api.greenhouse.io/v1/boards/{ref['token']}/jobs/{ref['jobId']}", timeout=15)
        return strip_html(d.get("content", "")), ""
    if ats == "lever":
        d = get_json(f"https://api.lever.co/v0/postings/{ref['token']}/{ref['jobId']}", timeout=15)
        lists = "\n".join(l.get("text", "") + "\n" + strip_html(l.get("content", "")) for l in d.get("lists") or [])
        sal = d.get("salaryRange") or {}
        pay = f"${sal['min']:,}–${sal.get('max', sal['min']):,} / {sal.get('interval', '')}" if sal.get("min") else ""
        return (d.get("descriptionPlain") or "") + "\n" + lists + "\n" + (d.get("additionalPlain") or ""), pay
    if ats == "ashby":
        org = ref["token"]
        if org not in _ashby_cache:
            data = get_json(f"https://api.ashbyhq.com/posting-api/job-board/{org}?includeCompensation=true", timeout=20)
            _ashby_cache[org] = {j.get("id"): j for j in data.get("jobs", [])}
        j = _ashby_cache[org].get(ref["jobId"])
        if not j:
            return "", ""
        comp = j.get("compensation") or {}
        return j.get("descriptionPlain") or strip_html(j.get("descriptionHtml", "")), comp.get("compensationTierSummary") or ""
    if ats == "workday":
        url = f"https://{ref['host']}/wday/cxs/{ref['tenant']}/{ref['site']}/{ref['path']}"
        d = get_json(url, timeout=15)
        info = d.get("jobPostingInfo") or {}
        return strip_html(info.get("jobDescription", "")), ""
    return "", ""


# --------------------------------------------------------------------------
# Extraction
# --------------------------------------------------------------------------

_PAY_RE = re.compile(
    r"\$\s?\d{2,3}(?:\.\d{2})?\s?(?:-|–|to)\s?\$?\s?\d{2,3}(?:\.\d{2})?\s?(?:/|per|an?)\s?(?:hr|hour)"
    r"|\$\s?\d{2,3}(?:\.\d{2})?\s?(?:/|per|an?)\s?(?:hr|hour)"
    r"|\$\s?\d{1,3},\d{3}(?:\.\d{2})?\s?(?:-|–|to)\s?\$?\s?\d{1,3},\d{3}(?:\.\d{2})?(?:\s?(?:/|per|a)\s?(?:month|mo|year|yr|annually))?"
    r"|\$\s?\d{2,3}k\s?(?:-|–|to)\s?\$?\d{2,3}k",
    re.I,
)

_GRAD_CTX = re.compile(
    r"[^.\n]{0,140}\b(graduat\w*|class of|expected (?:to )?(?:complete|finish)|completion)\b[^.\n]{0,160}",
    re.I,
)
_YEAR = re.compile(r"\b(20(?:2[5-9]|3[0-1]))\b")


def hourly_from_pay(pay: str) -> float | None:
    """Best-effort hourly rate from a pay string, for sorting and the pay bonus."""
    if not pay:
        return None
    s = pay.lower().replace(",", "")
    nums = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", s)]
    if not nums:
        return None
    if re.search(r"\d\s?k\b", s):
        nums = [n * 1000 for n in nums]
    top = max(nums)
    if "hour" in s or "/hr" in s or " hr" in s:
        return top
    if "month" in s or "/mo" in s:
        return round(top * 12 / 2080, 1)
    if top > 1000:
        return round(top / 2080, 1)
    if 10 <= top <= 250:
        return top
    return None


def extract(desc: str, job: dict, grad_year: int) -> dict:
    """Pull structured signals from a description."""
    text = desc or ""
    low = text.lower()
    out: dict = {"flags": [], "positives": [], "evidence": {}}

    pay = job.get("pay") or ""
    if not pay:
        m = _PAY_RE.search(text)
        if m:
            pay = m.group(0).strip()
    out["pay"] = pay
    out["hourly"] = hourly_from_pay(pay)

    # Grad window: look for years in sentences about graduation.
    years = set()
    snippet = ""
    for m in _GRAD_CTX.finditer(text):
        ys = {int(y) for y in _YEAR.findall(m.group(0))}
        if ys:
            years |= ys
            snippet = snippet or m.group(0).strip()
    if years:
        out["gradYears"] = sorted(years)
        out["evidence"]["grad"] = snippet[:240]
        lo, hi = min(years), max(years)
        if lo <= grad_year <= hi or grad_year in years:
            out["gradMatch"] = True
            out["positives"].append(f"Grad window includes {grad_year}")
        elif hi < grad_year:
            out["gradMatch"] = False
            out["flags"].append(f"Wants grads by {hi}")
        elif lo > grad_year:
            out["gradMatch"] = False
            out["flags"].append(f"Wants grads from {lo}")

    if re.search(r"\b(top secret|ts/sci|secret clearance|security clearance|clearance required|active clearance|dod clearance)\b", low):
        if not re.search(r"clearance required for start:\s*no", low) or re.search(r"clearance type:\s*(top secret|secret)", low):
            out["clearance"] = True
            out["flags"].append("Security clearance")
    if re.search(r"\b(u\.?s\.? citizen(ship)?|united states citizen(ship)?)\b[^.]{0,60}\b(required|must|only)\b|\bmust be a u\.?s\.? citizen\b|\bus person\b|\bitar\b", low):
        out["citizenship"] = True
        out["flags"].append("US citizenship / export control")
    if re.search(r"\b(phd|ph\.d\.?|doctoral)\b[^.]{0,40}\b(required|candidates?|students?|program)\b", low) and not re.search(
        r"\b(bachelor|bs|b\.s\.|undergraduate)\b", low
    ):
        out["phdOnly"] = True
        out["flags"].append("PhD-level")
    elif re.search(r"\b(master'?s|ms|m\.s\.)\b[^.]{0,40}\b(required|students? only|candidates)\b", low) and not re.search(
        r"\b(bachelor|bs|b\.s\.|undergraduate)\b", low
    ):
        out["mastersOnly"] = True
        out["flags"].append("Master's-level")
    m = re.search(r"\bgpa\b[^.\n]{0,40}?(\d\.\d{1,2})", low)
    if m:
        out["gpaMin"] = float(m.group(1))
        if out["gpaMin"] > 3.88:
            out["flags"].append(f"GPA {out['gpaMin']}+")
    if re.search(r"\b(return offer|full[- ]time conversion|convert to full[- ]time)\b", low):
        out["positives"].append("Mentions return offers")
    if re.search(r"\b(housing|relocation|stipend)\b", low):
        out["positives"].append("Housing / relocation support")
    if re.search(r"\bremote\b", low) and not re.search(r"\bnot remote\b|\bno remote\b", low):
        out["remoteMention"] = True

    # Short summary: first substantive lines after the boilerplate.
    lines = [l.strip(" •-\t") for l in text.splitlines() if len(l.strip()) > 60]
    skip = re.compile(r"relocation assistance|clearance|travel:|equal opportunity|e-verify|about us|^at \w+,? we", re.I)
    summary = " ".join(l for l in lines if not skip.search(l))[:420]
    out["snippet"] = summary
    return out


def enrich_many(jobs: list[dict], grad_year: int, workers: int = 16, log=print) -> dict:
    """Fetch + extract for each job (in place). Returns counts."""
    counts = {"tried": 0, "ok": 0, "failed": 0, "noAts": 0}

    def one(job):
        if job.get("description"):
            return job, strip_html(job["description"]), job.get("pay", ""), None
        try:
            d, pay = fetch_description(job)
            return job, d, pay, None
        except Exception as e:  # network errors, odd payloads: keep the listing, skip the JD
            return job, "", "", f"{type(e).__name__}: {e}"

    with ThreadPoolExecutor(max_workers=workers) as ex:
        for job, desc, pay, err in ex.map(one, jobs):
            counts["tried"] += 1
            if pay and not job.get("pay"):
                job["pay"] = pay
            if err:
                counts["failed"] += 1
            if not desc:
                if not job.get("atsRef"):
                    counts["noAts"] += 1
                job["jd"] = None
                continue
            counts["ok"] += 1
            job["description"] = desc
            job["jd"] = extract(desc, job, grad_year)
    return counts


if __name__ == "__main__":  # quick manual probe: python3 enrich.py <url>
    import sys

    j = {"url": sys.argv[1], "atsRef": detect_ats(sys.argv[1]), "pay": ""}
    d, p = fetch_description(j)
    print(json.dumps(extract(d, {"pay": p}, 2028), indent=2))
