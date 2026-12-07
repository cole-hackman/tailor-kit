#!/usr/bin/env python3
"""Plain-assert tests for scripts/answers.py. Run: python3 scripts/test_answers.py"""

import ast
import json
import re
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))

import answers  # noqa: E402

# The tests run against a fictional example bank so they pass on a fresh clone.
# Your own answers.md at the repo root is checked for structure at the end.
ANSWERS = HERE / "fixtures" / "answers.md"
REAL_ANSWERS = ROOT / "answers.md"
SCRIPT = HERE / "answers.py"

ENTRY_FIELDS = {"value", "confidence", "aliases", "source", "section", "question"}

REQUIRED_KEYS = {
    "first_name", "last_name", "full_name", "email", "phone", "location", "city", "state",
    "website", "linkedin", "github", "linkedin_url", "github_url", "website_url",
    "school", "school_location", "degree", "major", "concentration", "gpa",
    "education_start", "graduation_date", "graduation_month", "graduation_year",
    "enrollment_status", "currently_enrolled", "coursework",
    "legally_authorized", "require_sponsorship", "us_citizenship_status", "dual_citizenship",
    "willing_to_relocate", "internship_start_date", "internship_end_date", "full_time_12_weeks",
    "open_to_spring_term", "target_title", "desired_compensation", "how_did_you_hear",
    "sat_score", "act_score", "language_experience",
    "over_18", "former_employee", "background_check_consent",
    "street_address", "zip_code", "country", "current_location_now",
    "pronouns", "gender", "race_ethnicity", "hispanic_latino", "transgender",
    "sexual_orientation", "disability_status", "veteran_status",
}


def _norm_alias(text: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", text.lower()))


def test_loader_parses_every_key():
    data = answers.load_answers(ANSWERS, private=False)
    # Independent count: every top-level assignment in every fenced python block.
    text = ANSWERS.read_text(encoding="utf-8")
    raw_keys = []
    for block in re.findall(r"^```python[ \t]*\n(.*?)^```[ \t]*$", text, re.M | re.S):
        for node in ast.parse(block).body:
            if isinstance(node, ast.Assign):
                raw_keys.append(node.targets[0].id)
    assert len(raw_keys) == len(set(raw_keys)), "duplicate keys in answers.md"
    assert set(data) == set(raw_keys), f"loader keys differ: {set(raw_keys) ^ set(data)}"
    missing = REQUIRED_KEYS - set(data)
    assert not missing, f"missing keys: {sorted(missing)}"
    for key, entry in data.items():
        assert set(entry) == ENTRY_FIELDS, f"{key}: fields {set(entry)}"
        assert entry["confidence"] in ("exact", "ask"), f"{key}: confidence {entry['confidence']!r}"
        assert isinstance(entry["aliases"], list) and all(a == a.lower() for a in entry["aliases"]), key
        assert entry["section"], f"{key}: no ## section"
        assert entry["question"], f"{key}: no question comment"
    print(f"ok loader parses {len(data)} keys")


def test_candidate_fills_in_is_ask():
    data = answers.load_answers(ANSWERS, private=False)
    for key, entry in data.items():
        if "candidate fills in" in entry["source"].lower():
            assert entry["confidence"] == "ask", f"{key} says the candidate fills in but is {entry['confidence']}"
    for key, entry in data.items():
        if entry["value"] == "":
            assert entry["confidence"] == "ask", f"{key} is blank but {entry['confidence']}"
    print("ok every 'candidate fills in' and every blank value is ask")


def test_exact_values_are_sourced():
    data = answers.load_answers(ANSWERS, private=False)
    for key, entry in data.items():
        if entry["confidence"] == "exact":
            src = entry["source"].lower()
            assert "master" in src or "catalog" in src or "candidate" in src, f"{key} is exact without a master, catalog or candidate source"


def test_aliases_are_unambiguous():
    data = answers.load_answers(ANSWERS, private=False)
    owner = {}
    for key, entry in data.items():
        for name in [key.replace("_", " ")] + entry["aliases"]:
            norm = _norm_alias(name)
            assert owner.get(norm, key) == key, f"alias {norm!r} on both {owner[norm]} and {key}"
            owner[norm] = key
    print("ok no alias or key name is shared by two keys")


def test_specific_values():
    data = answers.load_answers(ANSWERS, private=False)
    assert data["coursework"]["value"] == (
        "Data Structures, Databases, Operating Systems, Software Engineering"
    )
    assert "Computer Organization" not in data["coursework"]["value"]
    assert "masters, Education" in data["coursework"]["source"]
    assert data["graduation_month"]["value"] == "Jun"
    assert data["graduation_year"]["value"] == "2027"
    assert data["graduation_month"]["confidence"] == data["graduation_year"]["confidence"] == "exact"
    assert data["linkedin_url"]["value"] == "https://linkedin.com/in/example-avery-quinn"
    assert data["github_url"]["value"] == "https://github.com/example-avery-quinn"
    assert data["website_url"]["value"] == "https://example.com/avery"
    for url_key, base in (("linkedin_url", "linkedin"), ("github_url", "github"), ("website_url", "website")):
        assert data[url_key]["confidence"] == "exact"
        assert f"derived from {base}" in data[url_key]["source"], url_key
    assert data["legally_authorized"]["confidence"] == "exact"
    assert data["require_sponsorship"]["confidence"] == "exact"
    assert data["first_name"]["confidence"] == "exact"
    assert data["email"]["value"] == "avery.quinn@example.com"
    print("ok specific values, graduation split and URL forms")


def test_match_label_real_labels():
    data = answers.load_answers(ANSWERS, private=False)
    cases = {
        "First Name": "first_name",
        "Last Name": "last_name",
        "Email": "email",
        "Phone": "phone",
        "LinkedIn Profile": "linkedin",
        "School": "school",
        "Degree": "degree",
        "Discipline": "major",
        "Website": "website",
        "GitHub URL": "github_url",
        "Location (City)": "city",
        "Are you legally authorized to work in the United States?": "legally_authorized",
        "Will you now or in the future require sponsorship?": "require_sponsorship",
    }
    for label, want in cases.items():
        got = answers.match_label(label, data)
        assert got == want, f"{label!r} -> {got!r}, want {want!r}"
    print(f"ok {len(cases)} real labels map to their keys")


def test_match_label_returns_none():
    data = answers.load_answers(ANSWERS, private=False)
    nones = [
        "Tell us about a project you led and what you learned",
        "Company",
        "Capacity",
        "Please describe in detail a time you led a team through an ambiguous problem and what you learned from it",
    ]
    for label in nones:
        got = answers.match_label(label, data)
        assert got is None, f"{label!r} -> {got!r}, want None"
    print(f"ok {len(nones)} labels that must not match return None")


def test_match_label_extra_forms():
    data = answers.load_answers(ANSWERS, private=False)
    cases = {
        "Email address *": "email",
        "Phone number (optional)": "phone",
        "City": "city",
        "City, State": "location",
        "Expected graduation date": "graduation_date",
        "Expected graduation month": "graduation_month",
        "Expected graduation year": "graduation_year",
        "Degree start date": "education_start",
        "Start date": "internship_start_date",
        "Where do you currently live?": "current_location_now",
        "Pronouns": "pronouns",
        "Veteran status": "veteran_status",
        "LinkedIn URL": "linkedin_url",
        "Personal website": "website",
        "Are you 18 or older?": "over_18",
    }
    for label, want in cases.items():
        got = answers.match_label(label, data)
        assert got == want, f"{label!r} -> {got!r}, want {want!r}"
    print(f"ok {len(cases)} more labels map correctly")


def test_cli():
    out = subprocess.run([sys.executable, str(SCRIPT), str(ANSWERS), "--json"], capture_output=True, text=True, check=True)
    assert set(json.loads(out.stdout)) == set(answers.load_answers(ANSWERS))
    asks = subprocess.run([sys.executable, str(SCRIPT), str(ANSWERS), "--asks"], capture_output=True, text=True, check=True)
    ask_keys = {e for e, v in answers.load_answers(ANSWERS).items() if v["confidence"] == "ask"}
    listed = {line.split()[0] for line in asks.stdout.splitlines() if line.strip()}
    assert listed == ask_keys, ask_keys ^ listed
    subprocess.run([sys.executable, str(SCRIPT), str(ANSWERS)], capture_output=True, text=True, check=True)
    print(f"ok CLI --json and --asks ({len(ask_keys)} asks)")


def test_own_answers_file_parses_if_present():
    if not REAL_ANSWERS.exists():
        print("skip no answers.md at the repo root")
        return
    data = answers.load_answers(REAL_ANSWERS, private=False)
    core = {"first_name", "last_name", "full_name", "email", "phone", "location"}
    missing = core - set(data)
    assert not missing, f"answers.md is missing keys: {sorted(missing)}"
    for key, entry in data.items():
        assert entry["confidence"] in ("exact", "ask"), f"{key}: confidence {entry['confidence']!r}"
    print(f"ok answers.md at the repo root parses ({len(data)} keys, core identity keys present)")


if __name__ == "__main__":
    tests = [v for k, v in sorted(globals().items()) if k.startswith("test_") and callable(v)]
    for t in tests:
        t()
    print(f"all {len(tests)} test groups passed")
