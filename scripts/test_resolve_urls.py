#!/usr/bin/env python3
"""Tests for scripts/resolve_urls.py. No network. Run: python3 scripts/test_resolve_urls.py"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import resolve_urls as r  # noqa: E402

UUID = "e193c411-f175-480e-a341-72e7131e009a"
LOGO = f"https://app.ashbyhq.com/api/images/org-theme-wordmark/{UUID}/logo.png"
POST = f"https://jobs.ashbyhq.com/acme/{UUID}"
JOBS = [{"company": "Acme", "title": "Product Manager Intern", "url": "https://a/1", "from": "feed"},
        {"company": "Tied", "title": "Software Engineer Intern", "url": "https://a/2", "from": "feed"},
        {"company": "Tied", "title": "Software Engineer Intern", "url": "https://a/3", "from": "feed"}]
CASES = [
    ("line 1 source wins", r.own_url(f"Source: {POST}\n\nBody") == POST),
    ("bare domain on line 1 gets a scheme", r.own_url("Source: acme.com/jobs/1 (site)\n") == "https://acme.com/jobs/1"),
    ("an ATS logo is not a posting", r.own_url(f"# Role\n\n![logo]({LOGO})\n") is None),
    ("a body posting link still counts", r.own_url(f"# Role\n\nApply at {POST}\n") == POST),
    ("feed match needs the company", r.match("Other", "Product Manager Intern", JOBS) is None),
    ("feed match finds the title", r.match("Acme", "Product Manager Intern", JOBS)["url"] == "https://a/1"),
    ("a different title doesn't match", r.match("Acme", "Data Analyst", JOBS) is None),
    ("the employer's link beats a short link for the same job",
     r.match("Dup", "Software Engineer Intern",
             [{"company": "Dup", "title": "Software Engineer Intern", "url": "https://go.vansh.nyc/x", "from": "export"},
              {"company": "Dup", "title": "Software Engineer Intern", "url": "https://jobs.dup.com/1", "from": "export"}])["url"] == "https://jobs.dup.com/1"),
    ("a tie stays unresolved", r.match("Tied", "Software Engineer Intern", JOBS) is None),
]
bad = 0
for name, ok in CASES:
    print(("ok  " if ok else "FAIL") + " " + name)
    bad += not ok
print(f"\n{len(CASES) - bad}/{len(CASES)} cases as expected")
sys.exit(1 if bad else 0)
