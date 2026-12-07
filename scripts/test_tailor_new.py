#!/usr/bin/env python3
"""Tests for scripts/tailor_new.py. Run: python3 scripts/test_tailor_new.py
Builds a fixture tree in a temp folder; touches nothing in the repository."""
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tailor_new as t  # noqa: E402

POSTING = """---
title: Product Management Intern at Acme
---
Source: acme.com careers (saved 2026-11-12)

**About the role**

Ready to build with us? Apply today.

## Application questions

Why do you want to work at Acme? (max 120 words)

Describe a project you led and what you personally owned.

Will you now or in the future require sponsorship for employment visa status?
"""
PLAIN = "Source: beta.com\n\n# Software Engineer Intern @ Beta\n\nWhat will you do? Build things.\n"
FORM = ("Name\n\nEmail\n\nShare one project where you broke down a complex problem. What did you define?\n\n"
        "Please share 3-5 sentences explaining your interest in the industry.\n\nWhat is your gender?\n")
CSV_HEAD = ("company,role,track,posting_path,date_posted,applied_date,applied_at,resume_variant,status,"
            "last_update,source,referral,notes\n")


def build(tmp):
    root = Path(tmp)
    pend = root / t.PENDING
    pend.mkdir()
    (pend / ".DS_Store").write_text("x")
    (pend / "notes.txt").write_text("not a posting")
    (pend / "Acme PM.md").write_text(POSTING)
    (pend / "Beta SWE.md").write_text(PLAIN)
    (pend / "Dup Gamma.md").write_text("Source: gamma.com\n\n# Data Intern at Gamma\n\nbody\n")
    (pend / "Delta").mkdir()
    (pend / "Delta" / "Delta Role posting.md").write_text("Source: delta.com\n\n# Platform Intern at Delta\n\n" + "x " * 200)
    (pend / "Delta" / "Application Form.md").write_text(FORM)
    (pend / "Empty").mkdir()
    filed = root / "1 Pending Submission" / "Gamma" / "Data Intern"
    filed.mkdir(parents=True)
    (filed / "Dup Gamma.md").write_text("Source: gamma.com\n\n# Data Intern at Gamma\n\nbody\n")
    (filed / "Application_Answers.md").write_text("answers are not postings")
    (root / "applications").mkdir()
    (root / "applications" / "tracker.csv").write_text(
        CSV_HEAD + "Beta,SWE Intern,swe,2 Submitted/Beta/SWE Intern/Beta SWE.md,,,,resumes/tailored/swe-beta.tex,"
        "applied,2026-11-01,,,\n")
    return root


def run():
    with tempfile.TemporaryDirectory() as tmp:
        root = build(tmp)
        items = {i["unit"]: i for i in t.scan(root)}
        acme = items["Acme PM.md"]
        qs = acme["questions"]
        return {
            "units": sorted(items),
            "acme": acme, "beta": items["Beta SWE.md"], "gamma": items["Dup Gamma.md"], "delta": items["Delta/"],
            "qs": qs,
        }


R = run()
acme_q = {q["text"]: q for q in R["qs"]}
delta_q = {q["text"]: q for q in R["delta"]["questions"]}
CASES = [
    ("dotfiles, non-md files and empty folders are ignored",
     R["units"] == ["Acme PM.md", "Beta SWE.md", "Delta/", "Dup Gamma.md"]),
    ("untailored posting is found", R["acme"]["state"] == "untailored"),
    ("company and role come from 'Role at Company'",
     (R["acme"]["company_guess"], R["acme"]["role_guess"]) == ("Acme", "Product Management Intern")),
    ("company and role come from 'Role @ Company'",
     (R["beta"]["company_guess"], R["beta"]["role_guess"]) == ("Beta", "Software Engineer Intern")),
    ("same posting already in a stage folder is 'already filed'",
     R["gamma"]["state"].startswith("already filed at 1 Pending Submission/Gamma/Data Intern")),
    ("tracker row with a variant marks it filed", R["beta"]["state"].startswith("already filed")),
    ("questions under an 'Application questions' heading are found", len(R["qs"]) == 3),
    ("a limit is captured", acme_q["Why do you want to work at Acme? (max 120 words)"]["limit"] == "max 120 words"),
    ("a sponsorship question is marked skip", acme_q[[k for k in acme_q if "sponsorship" in k][0]]["skip"] == "answers.md"),
    ("a '?' in posting prose is not a form question", R["beta"]["questions"] == []),
    ("the largest md is the posting, the form file holds the questions",
     R["delta"]["posting"].endswith("Delta Role posting.md") and R["delta"]["question_files"]),
    ("question-file lines without '?' are found (imperative)",
     any(k.startswith("Please share 3-5 sentences") for k in delta_q)),
    ("demographic question in a form is marked skip", delta_q["What is your gender?"]["skip"] == "answers.md"),
    ("plan skips drafting for a duplicate", t.plan_lines(R["gamma"])[0].startswith("leave in place")),
    ("plan drafts only the non-skipped questions", "draft 2 answer(s)" in t.plan_lines(R["acme"])[1]),
    ("empty pending folder reports nothing to tailor", t.find_units(Path(tempfile.mkdtemp())) == []),
    ("humanized text with the same facts passes",
     t.check_humanized("Grew a product to 35 users [CUR-BB-01]. Built it on Azure.",
                       "I grew a product to 35 users. I built it on Azure.") == []),
    ("humanized text with a new number fails",
     any("numbers" in p for p in t.check_humanized("Grew it to 35 users [CUR-BB-01].", "I grew it to 5,000 users."))),
    ("humanized text with a new tool name fails",
     any("names" in p for p in t.check_humanized("Built a toolkit on Azure [CUR-BB-01].",
                                                 "I built a toolkit on Azure and Kubernetes."))),
]
bad = 0
for name, ok in CASES:
    print(("ok  " if ok else "FAIL") + " " + name)
    bad += not ok
print(f"\n{len(CASES) - bad}/{len(CASES)} cases as expected")
sys.exit(1 if bad else 0)
