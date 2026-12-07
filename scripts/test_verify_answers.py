#!/usr/bin/env python3
"""Tests for scripts/verify-answers.py against the example catalog's IDs.

Run: python3 scripts/test_verify_answers.py   (exit 0 when every case behaves as expected)

Each case writes a temp packet.json, runs verify-answers.py on it, and checks the
exit code and the report. IDs used: CUR-BB-01 (35 classmates), CUR-AL-01 and
CUR-AL-03 (Acme Logistics, bounded in config/candidate.json), BENCH-TM-02 (BENCH
without attestation: not eligible), USERS (attested "35 weekly users" fact, looked
up by its text so catalog edits don't move it).
"""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

R = Path(__file__).resolve().parent.parent
VERIFY = R / "scripts" / "verify-answers.py"
sys.path.insert(0, str(R / "scripts"))
import catalog_ids  # noqa: E402

USERS = next(k for k, v in catalog_ids.load().items()
             if "alias_of" not in v and "35 weekly users" in v["plain"])


def packet(draft, label="Describe a project you led. (max 120 words)", state="drafted"):
    return {
        "company": "Acme", "role": "Product Management Intern", "track": "pm", "state": state,
        "fields": [
            {"id": "q1", "label": label, "type": "textarea", "required": True,
             "status": "free_response", "value": None, "draft": draft, "cited_ids": [], "note": ""},
            {"id": "email", "label": "Email", "type": "email", "required": True,
             "status": "mapped", "value": "avery.quinn@example.com", "draft": None, "cited_ids": [], "note": ""},
        ],
        "verify": None, "fill": None,
    }


def run(p, extra_args=()):
    d = Path(tempfile.mkdtemp())
    f = d / "packet.json"
    f.write_text(json.dumps(p))
    r = subprocess.run([sys.executable, str(VERIFY), str(f), *extra_args], capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr, json.loads(f.read_text())


# (name, draft, extra CLI args, wanted exit code, report must contain, report must not contain, label)
CASES = [
    ("correct cited sentence PASSES",
     "Built a budgeting web app used weekly by 35 classmates to track shared bills [CUR-BB-01].",
     (), 0, ["field: PASS", "OVERALL: PASS"], ["NEW WORD", "FAIL"], None),
    ("planted 20+ FAILS (entry does not say 20+)",
     "Built a budgeting web app used weekly by 20+ classmates [CUR-BB-01].",
     (), 1, ["number '20+' is not in the text of its cited entries"], [], None),
    ("planted 30+ FAILS on an entry that says 35 (attested fact)",
     f"The app has 30+ weekly users [{USERS}].",
     (), 1, ["number '30+' is not in the text of its cited entries"], [], None),
    ("uncited sentence with a number FAILS",
     "Built a budgeting web app [CUR-BB-01]. It reached 35 classmates.",
     (), 1, ["uncited sentence states a number"], [], None),
    ("uncited sentence with no number PASSES with a note (wording is free)",
     "Built a budgeting web app used weekly by 35 classmates [CUR-BB-01]. People found it on their own.",
     (), 0, ["uncited: wording is free", "OVERALL: PASS"], [], None),
    ("citing an ineligible BENCH ID FAILS",
     "Added offline map tiles for remote trailheads [BENCH-TM-02].",
     (), 1, ["ineligible ID [BENCH-TM-02] (BENCH without attestation)"], [], None),
    ("number that exists in another ID but not the cited one FAILS",
     "Built a budgeting web app used weekly by 140 classmates [CUR-BB-01].",
     (), 1, ["number '140' is not in the text of its cited entries"], [], None),
    ("bounded entry's production claim FAILS (catalog §1d, config bounds)",
     "Built the carrier email parser and put it into production [CUR-AL-01].",
     (), 1, ["Acme Logistics bound: Acme work stayed in staging"], [], None),
    ("unknown ID FAILS",
     "Built a budgeting web app used weekly by 35 classmates [CUR-BB-99].",
     (), 1, ["unknown ID [CUR-BB-99]"], [], None),
    ("content word absent from the cited entries is a new-word note, not a failure",
     "Built a budgeting web app through partnerships [CUR-BB-01].",
     (), 0, ["new word 'partnerships' (info only)", "OVERALL: PASS"], [], None),
    ("--accept-words lets an accepted NEW WORD through",
     "Built a budgeting web app through partnerships [CUR-BB-01].",
     ("--accept-words", "partnerships"), 0, ["OVERALL: PASS"], [], None),
    ("word limit from the label is enforced",
     "Built a budgeting web app used weekly by 35 classmates to track shared bills [CUR-BB-01].",
     (), 1, ["over the limit of 5"], [], "Question (max 5 words)"),
    ("unresolved placeholder bracket FAILS",
     "Built a budgeting web app used weekly by 35 classmates [STAT NEEDED].",
     (), 1, ["unresolved bracket [STAT NEEDED]"], [], None),
    ("attested fact (ATT-...) PASSES on its own numbers",
     f"The app has 35 weekly users [{USERS}].",
     (), 0, ["OVERALL: PASS"], [], None),
]


def check_packet_writeback():
    """A passing packet gets value (citations stripped), cited_ids, verify PASS and state verified."""
    code, out, p = run(packet("Built a budgeting web app used weekly by 35 classmates [CUR-BB-01]."))
    f = p["fields"][0]
    errs = []
    if code != 0:
        errs.append(f"exit {code}")
    if f["value"] != "Built a budgeting web app used weekly by 35 classmates.":
        errs.append(f"value not stripped: {f['value']!r}")
    if f["cited_ids"] != ["CUR-BB-01"]:
        errs.append(f"cited_ids {f['cited_ids']}")
    if not p.get("verify") or p["verify"]["result"] != "PASS":
        errs.append("verify not PASS")
    if p["state"] != "verified":
        errs.append(f"state {p['state']}")
    if p["fields"][1]["value"] != "avery.quinn@example.com":
        errs.append("mapped field touched")
    return errs


def check_fail_nulls():
    """A failing packet nulls value, sets verify FAIL, and drops a verified state back to drafted."""
    code, out, p = run(packet("Built a budgeting web app used weekly by 20+ classmates [CUR-BB-01].",
                              state="verified"))
    errs = []
    if code != 1:
        errs.append(f"exit {code}")
    if p["fields"][0]["value"] is not None:
        errs.append("value not null on FAIL")
    if p["verify"]["result"] != "FAIL":
        errs.append("verify not FAIL")
    if p["state"] != "drafted":
        errs.append(f"state {p['state']} after FAIL")
    return errs


def check_optional_and_required_missing():
    """An optional free_response field with no draft is skipped; a required one fails."""
    errs = []
    p = packet("Built a budgeting web app used weekly by 35 classmates [CUR-BB-01].")
    p["fields"].append({"id": "opt", "label": "Additional Information", "type": "textarea", "required": False,
                        "status": "free_response", "value": None, "draft": None, "cited_ids": [], "note": ""})
    code, out, q = run(p)
    if code != 0 or q["verify"]["result"] != "PASS" or q["fields"][2]["value"] is not None:
        errs.append(f"optional skip: exit {code}, result {q['verify']['result']}")
    if "SKIPPED" not in out:
        errs.append("optional skip not reported")
    p2 = packet(None)
    p2["fields"][0]["draft"] = None
    code, out, q = run(p2)
    if code != 1 or "required free-response field has no draft" not in out:
        errs.append(f"required without draft: exit {code}")
    return errs


def run_text(body, *args):
    d = Path(tempfile.mkdtemp())
    f = d / "Cover_Letter.cited.md"
    f.write_text(body)
    out = d / "clean.md"
    r = subprocess.run([sys.executable, str(VERIFY), "--text", str(f), "--out", str(out), *args],
                       capture_output=True, text=True)
    return r.returncode, r.stdout + r.stderr, out


GOOD = "Built a budgeting web app used weekly by 35 classmates to track shared bills [CUR-BB-01]."
TEXT_CASES = [
    ("--text true letter PASSES and writes a clean copy",
     f"# Letter\n\nDear Hiring Team,\n\n{GOOD}\n\nBest,\n", 0, ["NOT CHECKED", "OVERALL: PASS"]),
    ("--text uncited sentence with no number PASSES", "Grew a product very fast and everyone loved it.\n", 0, ["uncited: wording is free"]),
    ("--text uncited number FAILS", "Grew a product to 9,000 users.\n", 1, ["uncited sentence states a number"]),
    ("--text moved metric FAILS", "Cut manual entry for 35 carriers [CUR-AL-01].\n", 1, ["number '35'"]),
    ("--text repo citation FAILS", "Built evals on the repo [STATE.md].\n", 1, ["FAIL"]),
    ("--text digit with no sentence FAILS", "35 users\n", 1, ["holds a digit"]),
    ("--text checks only fenced blocks when present",
     f"Notes to self with 99 numbers.\n\n```\n{GOOD}\n```\n", 0, ["OVERALL: PASS"]),
]


def text_cases():
    bad = 0
    for name, body, want, must in TEXT_CASES:
        code, out, clean = run_text(body)
        problems = [] if code == want else [f"exit {code}, wanted {want}"]
        problems += [f"missing {m!r}" for m in must if m not in out]
        if want == 0 and (not clean.exists() or "[CUR-" in clean.read_text()):
            problems.append("clean copy missing or still cited")
        print(("ok  " if not problems else "FAIL") + " " + name)
        for p in problems:
            print("    ", p)
        bad += bool(problems)
    return bad


def main():
    failures, total = 0, 0
    for name, draft, extra, want, must, must_not, label in CASES:
        total += 1
        code, out, _ = run(packet(draft, **({"label": label} if label else {})), extra)
        errs = []
        if code != want:
            errs.append(f"exit {code}, wanted {want}")
        errs += [f"missing {s!r}" for s in must if s not in out]
        errs += [f"unexpected {s!r}" for s in must_not if s in out]
        print(f"{'ok  ' if not errs else 'FAIL'} {name}")
        if errs:
            failures += 1
            print("     " + "; ".join(errs))
            print("     " + out.replace("\n", "\n     "))
    for name, fn in [("packet write-back on PASS", check_packet_writeback),
                     ("packet FAIL nulls values and drops verified", check_fail_nulls),
                     ("optional free-response may be skipped, required may not", check_optional_and_required_missing)]:
        total += 1
        errs = fn()
        print(f"{'ok  ' if not errs else 'FAIL'} {name}")
        if errs:
            failures += 1
            print("     " + "; ".join(errs))
    total += len(TEXT_CASES)
    failures += text_cases()
    print(f"\n{total - failures}/{total} cases as expected")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
