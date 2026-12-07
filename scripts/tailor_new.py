#!/usr/bin/env python3
"""Scan "0 Pending Customization" for /tailor-new (docs/plans/2026-11-12-tailor-new.md).

Usage:
  python3 scripts/tailor_new.py scan [--root DIR] [--dry-run] [--json]
  python3 scripts/tailor_new.py check-humanized <cited.md> <final.md> [--allow w1,w2]

scan is read-only. For every unit in the pending folder (an .md file, or a folder of .md
files) it prints: the guessed company and role, whether the unit is untailored or already
filed (and where), and the application questions it found. --dry-run adds the steps the
command would run for each unit. --root points at a folder that holds the four stage
folders and applications/tracker.csv (default: the repository), for tests.

check-humanized exits 1 when the humanized answers hold a number or a capitalized name
that the cited draft does not. It guards the humanizer against changing a fact; it does
not replace you reading the answers.
"""
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import candidate  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
PENDING = "0 Pending Customization"
STAGES = ["1 Pending Submission", "2 Submitted", "3 Archived"]
# Group folders inside a stage hold <Company>/<Role> one level deeper.
GROUPS = ("YC Startups",)
QUESTION_FILE = re.compile(r"form|question|application", re.I)
QUESTION_HEADING = re.compile(r"^\W*(application questions?|additional (information|questions)|"
                              r"free[- ]response|screening questions?|custom questions?)\b", re.I)
LIMIT = re.compile(r"\(?\bmax(?:imum)?\.? ?\d+ ?(?:words?|characters?|chars)\)?|\b\d+ ?(?:words?|characters?) (?:max|limit)\b|"
                   r"\b\d+[- ]?(?:word|character) limit\b|\b\d+ ?(?:to|-) ?\d+ (?:words|sentences)\b", re.I)
IMPERATIVE = re.compile(r"^(please )?(share|describe|explain|tell us|tell me|why |what |how |give an example|"
                        r"walk us through|in a few sentences|in 3-5 sentences)", re.I)
ELIGIBILITY = re.compile(
    r"authori[sz]ation|authori[sz]ed to work|sponsor|visa|immigration|citizen|export control|itar|"
    r"relocat|in[- ]person|on-?site|office location|\brto\b|transgender|lgbtq|start date|earliest .*start|available to start|end date|"
    r"\bgender\b|\brace\b|ethnic|veteran|disabilit|pronoun|sexual orientation|hispanic|"
    r"how did you (hear|find)|referr|former employee|currently employed|"
    r"phone|email|linkedin|github|portfolio url|website|address|salary|compensation|"
    r"are you (at least|over) 18|criminal|non-?compete|background check|hours per week|how long can you commit", re.I)


def read(path):
    try:
        return Path(path).read_text(errors="replace")
    except OSError:
        return ""


def frontmatter(text):
    m = re.match(r"---\n(.*?)\n---\n", text, re.S)
    out = {}
    if m:
        for line in m.group(1).splitlines():
            k, _, v = line.partition(":")
            if v.strip():
                out[k.strip().lower()] = v.strip().strip("\"'")
    return out


def guess_company_role(path, text):
    fm = frontmatter(text)
    company = fm.get("company", "")
    role = fm.get("title") or fm.get("role", "")
    if not role:
        m = re.search(r"^#\s+(.+)$", text, re.M)
        role = m.group(1).strip() if m else Path(path).stem
    if not company:
        m = re.search(r"\bat ([A-Z][\w&.' -]{1,40})\s*$", role)
        if m:
            company = m.group(1).strip()
            role = role[: m.start()].strip()
        else:
            m = re.search(r"@ ?(.+)$", role)
            if m:
                company, role = m.group(1).strip(), role[: m.start()].strip()
    return company, role


def clean_line(line):
    line = re.sub(r"^\s*(?:[-*+]|\d+[.)]|#{1,6})\s+", "", line.strip())
    return re.sub(r"[*_`]", "", line).strip()


def find_questions(text, is_question_file):
    """Candidate application questions: [{"text", "limit", "skip"}]. A heuristic over untrusted
    text; the agent reads the file and decides."""
    found, in_block = [], False
    for raw in text.splitlines():
        line = clean_line(raw)
        if not line:
            continue
        if raw.lstrip().startswith("#") or (raw.startswith("**") and raw.rstrip().endswith("**")):
            in_block = bool(QUESTION_HEADING.match(line))
            continue
        limit = LIMIT.search(line)
        looks = (line.endswith("?") and 12 <= len(line) <= 600) or (
            len(line) >= 30 and IMPERATIVE.match(line) and len(line) <= 600) or bool(limit and len(line) >= 20)
        if not looks:
            continue
        if not (is_question_file or in_block or limit):
            continue  # a "?" in a posting's own prose is not a form question
        skip = "answers.md" if ELIGIBILITY.search(line) else ""
        found.append({"text": line, "limit": limit.group(0).strip("() ") if limit else "", "skip": skip})
    seen, out = set(), []
    for q in found:
        if q["text"] not in seen:
            seen.add(q["text"])
            out.append(q)
    return out


def find_units(pending):
    pending = Path(pending)
    units = []
    if not pending.is_dir():
        return units
    for p in sorted(pending.iterdir(), key=lambda x: x.name.lower()):
        if p.name.startswith("."):
            continue
        if p.is_file() and p.suffix.lower() == ".md":
            units.append({"unit": p.name, "kind": "file", "posting": p, "question_files": []})
        elif p.is_dir():
            mds = sorted(x for x in p.rglob("*.md") if not any(part.startswith(".") for part in x.parts))
            if not mds:
                continue
            qfiles = [x for x in mds if QUESTION_FILE.search(x.stem)]
            rest = [x for x in mds if x not in qfiles] or mds
            posting = max(rest, key=lambda x: x.stat().st_size)
            units.append({"unit": p.name + "/", "kind": "folder", "posting": posting,
                          "question_files": [x for x in qfiles if x != posting]})
    return units


def digest(path):
    return hashlib.sha1(read(path).strip().encode()).hexdigest()


def filed_index(root):
    """{file name lower: [folder]}, {content hash: folder} for postings in the stage folders."""
    by_name, by_hash = {}, {}
    for stage in STAGES:
        base = Path(root) / stage
        if not base.is_dir():
            continue
        mds = list(base.glob("*/*/*.md")) + [m for g in GROUPS for m in base.glob(f"{g}/*/*/*.md")]
        for md in mds:
            if md.name.startswith(("Application", "packet", candidate.PREFIX)) or md.name.startswith("."):
                continue
            folder = str(md.parent.relative_to(root))
            by_name.setdefault(md.name.lower(), []).append(folder)
            by_hash.setdefault(digest(md), folder)
    return by_name, by_hash


def tracker_filed(root):
    """{posting file name lower: posting_path} for rows that carry a resume variant."""
    path = Path(root) / "applications" / "tracker.csv"
    out = {}
    if path.exists():
        with open(path, newline="") as f:
            for row in csv.DictReader(f):
                pp = (row.get("posting_path") or "").strip()
                if pp and (row.get("resume_variant") or "").strip():
                    out[Path(pp).name.lower()] = pp
    return out


def scan(root=ROOT):
    root = Path(root)
    by_name, by_hash = filed_index(root)
    rows = tracker_filed(root)
    result = []
    for u in find_units(root / PENDING):
        posting = u["posting"]
        text = read(posting)
        company, role = guess_company_role(posting, text)
        filed = by_hash.get(digest(posting))
        if not filed and posting.name.lower() in by_name:
            filed = by_name[posting.name.lower()][0]
        if not filed and posting.name.lower() in rows:
            filed = str(Path(rows[posting.name.lower()]).parent)
        questions = find_questions(text, False)
        for qf in u["question_files"]:
            questions += find_questions(read(qf), True)
        result.append({"unit": u["unit"], "kind": u["kind"], "posting": str(posting.relative_to(root)),
                       "question_files": [str(x.relative_to(root)) for x in u["question_files"]],
                       "company_guess": company, "role_guess": role,
                       "state": f"already filed at {filed}" if filed else "untailored",
                       "questions": questions})
    return result


def plan_lines(item):
    if item["state"] != "untailored":
        return ["leave in place; you decide on the duplicate"]
    steps = ["/apply steps 1-6 (variant-plan, check-resume, file, tex2txt, tracker row, audit.py)"]
    todo = [q for q in item["questions"] if not q["skip"]]
    if todo:
        steps.append(f"draft {len(todo)} answer(s) with catalog IDs, verify-answers --text, humanizer, "
                     "write Application_Answers.md")
    elif item["questions"]:
        steps.append("only eligibility-type questions found: nothing to draft (answers.md covers them)")
    return steps


def numbers(text):
    return set(re.findall(r"\d[\d,]*(?:\.\d+)?(?:\+|%|[kKmMxX])?", text))


def names(text):
    out = set()
    for sentence in re.split(r"(?<=[.!?])\s+|\n+", text):
        words = re.findall(r"[A-Za-z][\w.+#&'-]*", sentence)
        for w in words[1:]:
            if w[0].isupper() and w != "I" and not w.startswith("I'"):
                out.add(w.strip(".,;:'"))
    return out


def check_humanized(cited, final, allow=()):
    cited = re.sub(r"\[[A-Za-z0-9, _-]+\]", "", cited)
    problems = []
    new_numbers = sorted(numbers(final) - numbers(cited))
    if new_numbers:
        problems.append("numbers not in the cited draft: " + ", ".join(new_numbers))
    ok_names = names(cited) | {a for a in allow if a}
    new_names = sorted(n for n in names(final) if n not in ok_names and n.lower() not in {x.lower() for x in ok_names})
    if new_names:
        problems.append("names not in the cited draft: " + ", ".join(new_names))
    return problems


def main(argv):
    if not argv or argv[0] not in ("scan", "check-humanized"):
        print(__doc__)
        return 2
    if argv[0] == "check-humanized":
        args = [a for a in argv[1:] if not a.startswith("--")]
        allow = []
        if "--allow" in argv:
            allow = argv[argv.index("--allow") + 1].split(",")
            args = [a for a in args if a != argv[argv.index("--allow") + 1]]
        if len(args) != 2:
            print(__doc__)
            return 2
        problems = check_humanized(read(args[0]), read(args[1]), allow)
        for p in problems:
            print("FAIL " + p)
        print("HUMANIZED CHECK " + ("FAIL" if problems else "PASS"))
        return 1 if problems else 0
    root = Path(argv[argv.index("--root") + 1]) if "--root" in argv else ROOT
    items = scan(root)
    todo = [i for i in items if i["state"] == "untailored"]
    if "--json" in argv:
        print(json.dumps(items, indent=1, ensure_ascii=False))
        return 0
    if not items:
        print(f'nothing to tailor: "{PENDING}" holds no postings')
        return 0
    print(f"{len(items)} unit(s) in {PENDING}: {len(todo)} untailored, {len(items) - len(todo)} already filed")
    for i in items:
        print(f"- {i['unit']}: {i['company_guess'] or '?'} / {i['role_guess'] or '?'} [{i['state']}]")
        for q in i["questions"]:
            tag = f" (skip: {q['skip']})" if q["skip"] else ""
            lim = f" [{q['limit']}]" if q["limit"] else ""
            print(f"    ? {q['text'][:110]}{lim}{tag}")
        if "--dry-run" in argv:
            for s in plan_lines(i):
                print(f"    would: {s}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
