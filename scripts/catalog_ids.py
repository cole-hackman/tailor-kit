#!/usr/bin/env python3
"""Index resumes/catalog.md by citable ID, with a two-source eligibility rule.

Used by scripts/verify-answers.py (and answer-draft). Importable:

    sys.path.insert(0, "scripts"); import catalog_ids
    entries = catalog_ids.load()          # {ID: {...}}
    catalog_ids.eligible("CUR-BB-01")     # True / False

CLI: python3 scripts/catalog_ids.py [--json] [--eligible] [--id ID]

Entry shape:
    {"text": "<backticked bullet text, LaTeX as written>" or "<full line>" for ATT,
     "plain": "<text with LaTeX escapes stripped, for comparison; for ATT, first sentence only>",
     "line": <1-based line number in catalog.md>,
     "tags": ["CURRENT MASTER: pm", "BENCH, off PM master since 2026-10-08", ...],
     "section": "3.1 Acme Logistics — ...",
     "eligible": true | false,
     "reason": "<why>"}

ID scheme. Bullets the catalog writes as a backticked item keep their own ID
("CUR-AL-01", "BENCH-AL-01", "CUR-E-01", "CUR-E-01-old", ...). An
attested fact with no ID (a bullet line tagged [attestation: ...] in §2-§5
that is not an ID line) gets a stable ID "ATT-<8 hex>", a hash of the fact's
citable text, so it survives edits elsewhere in the file and changes only when
the fact does. "ATT-L<line>" still resolves as an alias for the fact on that
line today, so older change logs keep reading, but new citations use the stable
ID. §1 (rules) and §6 (open questions) are not fact sections, so neither their
IDs nor their attestation lines are citable.

Eligibility (two-source rule, CLAUDE.md and catalog §1a, 2026-09-24):
  - attestation-tagged entries are eligible;
  - [CURRENT MASTER] bullets are eligible, unless the tag says "until <date>"
    (the bullet left the master; it is eligible only as an attested BENCH);
  - [BENCH] bullets that are not on a current master are eligible ONLY when
    attestation-tagged;
  - legacy bullets ([master: ...], [draft: ...], [website only ...] with no
    attestation) are never eligible;
  - anything stale, superseded, retired, flagged, cut or contradicted is never
    eligible, and neither is anything inside a section headed CUT or RETIRED.
  - a "§6a #N" pointer blocks only while §6a item N is unresolved (its last status
    marker is OPEN, or it has none) AND the entry makes the item's claim: the entry
    holds the item's quoted phrase, or all of its quoted numbers. A resolved item
    never blocks. An item with no quoted claim blocks (conservative).
    Tests: scripts/test_catalog_ids.py.
"""
import hashlib
import json
import re
import sys
from pathlib import Path

R = Path(__file__).resolve().parent.parent
CATALOG = R / "resumes" / "catalog.md"

# An ID-bearing bullet: "- CUR-AL-01 `text` [tags]" or "  - BENCH-AL-01a `text`".
ID_LINE = re.compile(
    r"^\s*-\s+(?:\*\*)?([A-Z][A-Z0-9]*(?:-[A-Z0-9]+)*-\d{2}[a-z]?(?:-old)?)(?:\*\*)?\s+`([^`]+)`(.*)$"
)
SKIP_SECTIONS = ("1.", "6.")  # rules and open questions: not citable facts
NOT_CITABLE_NOTE = re.compile(r"\b(stale|superseded|retired|flagged|contradict\w*)\b", re.I)
# An attested fact that says a thing was cut is a rule about what not to claim.
NOT_CITABLE_FACT = re.compile(r"\b(stale|superseded|retired|flagged|contradict\w*|cut)\b", re.I)
CUT_UPPER = re.compile(r"\b(CUT|RETIRED|FLAGGED)\b")  # case-sensitive: catalog's own labels
UNTIL = re.compile(r"\buntil \d{4}")
SIXA_REF = re.compile(r"§6a(?:\s*#\s*(\d+))?")
STATUS_TOKEN = re.compile(r"\b(OPEN|RESOLVED|FIXED|DELETED)\b")
QUOTED = re.compile(r'"([^"]+)"|\u201c([^\u201d]+)\u201d')

LATEX_ESCAPES = [
    (r"\\\$", "$"), (r"\\%", "%"), (r"\\&", "&"), (r"\\#", "#"), (r"\\_", "_"),
    (r"\\texttt\{([^{}]*)\}", r"\1"), (r"\\textbf\{([^{}]*)\}", r"\1"),
    (r"\\emph\{([^{}]*)\}", r"\1"), (r"\\textasciitilde\{\}", "~"),
    (r"---", " - "), (r"--", "-"), (r"\\ ", " "), (r"\\\\", " "),
]


def plain(text):
    """Strip LaTeX escapes so catalog text compares with prose."""
    s = text
    for pat, rep in LATEX_ESCAPES:
        s = re.sub(pat, rep, s)
    s = re.sub(r"[{}`*]", "", s)
    return re.sub(r"\s+", " ", s).strip()


_ABBREV_TAIL = re.compile(r"(Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec|e\.g|i\.e|vs|Inc|No)$")


def fact_part(body):
    """The citable part of an attested fact line. Drop a leading bold label
    ("**Handoff deliverables** "), drop bracketed tags ("[attestation: ...]"), then
    keep the first sentence. The lines carry guidance after the fact ("Resume
    form: ...", "Scope: ...", "Stale: ..."); a number quoted only in that guidance
    is not a figure the fact states."""
    s = re.sub(r"^\*\*[^*]+\*\*\s*", "", body)
    while re.search(r"\[[^\[\]]*\]", s):
        s = re.sub(r"\[[^\[\]]*\]", "", s)
    s = re.sub(r"^[\s:.;—–-]+", "", s)
    for m in re.finditer(r"\.\s+(?=[A-Z*\"“(`])", s):
        if _ABBREV_TAIL.search(s[:m.start()]):
            continue
        return s[: m.start() + 1]
    return s


def _tags(rest):
    """Bracketed tags in the note after the backticked text. Nested brackets are
    kept whole: "[website only → [attestation: Avery Quinn, 2026-09-24]]"."""
    tags = []
    depth, cur = 0, ""
    for ch in rest:
        if ch == "[":
            if depth:
                cur += ch
            depth += 1
            continue
        if ch == "]":
            depth -= 1
            if depth == 0:
                tags.append(cur.strip())
                cur = ""
            else:
                cur += ch
            continue
        if depth:
            cur += ch
    return tags


def open_items_6a(lines):
    """Parse catalog §6a into {n: {"resolved": bool, "quotes": [str], "text": str}}.

    An item is resolved when its last status marker (OPEN / RESOLVED / FIXED /
    DELETED) is a closing one: #45 reads "OPEN ... RESOLVED 2026-10-08".
    "quotes" are the quoted phrases in the item's bold headline: the claim the
    conflict is about (#15: "20 minutes to 3 minutes").
    """
    items, cur, start = {}, None, False
    for line in lines:
        if line.startswith("### 6a"):
            start = True
            continue
        if start and (line.startswith("### ") or line.startswith("## ")):
            break
        if not start:
            continue
        m = re.match(r"^(\d+)\.\s", line)
        if m:
            cur = m.group(1)
            items[cur] = [line]
        elif cur and line.strip():
            items[cur].append(line)
        elif not line.strip():
            cur = None
    out = {}
    for n, parts in items.items():
        text = " ".join(parts)
        marks = STATUS_TOKEN.findall(text)
        bold = re.search(r"\*\*(.+?)\*\*", text)
        quotes = []
        if bold:
            quotes = [a or b for a, b in QUOTED.findall(bold.group(1))]
        out[n] = {"resolved": bool(marks) and marks[-1] in ("RESOLVED", "FIXED", "DELETED"),
                  "quotes": [q.lower() for q in quotes], "text": text}
    return out


def _blocked_by_6a(note, text, items):
    """True when a §6a pointer in the note blocks this entry.

    A pointer blocks when its item is unresolved and the entry makes the item's
    claim: the entry text contains one of the item's quoted phrases, or the item
    has no quoted phrase to test (then it blocks, as before). A resolved item never
    blocks. "§6a" with no number blocks.
    """
    refs = SIXA_REF.findall(note)
    if not refs:
        return False
    if not any(refs):
        return True  # a bare "§6a" pointer
    body = plain(text).lower()
    for n in refs:
        if not n:
            return True
        item = items.get(n)
        if item is None:
            return True
        if item["resolved"]:
            continue
        if not item["quotes"] or any(_claims(q, body) for q in item["quotes"]):
            return True
    return False


def _claims(quote, body):
    """Does the entry (lowercased plain text) make the quoted claim? Its numbers must
    all appear as tokens ("20 minutes to 3 minutes" is made by "from 20 minutes to 3"),
    or, with no numbers, the phrase must appear whole."""
    nums = re.findall(r"\d+(?:[.,]\d+)*", quote)
    if nums:
        return all(re.search(r"(?<![\w.,])" + re.escape(x) + r"(?![\w]|[.,]\d)", body) for x in nums)
    return quote in body


def _eligibility(tags, note, section, raw, fact=False, text="", items=None):
    if section and re.search(r"\b(CUT|RETIRED)\b", section):
        return False, "section is marked CUT or RETIRED"
    bad_note = NOT_CITABLE_FACT if fact else NOT_CITABLE_NOTE
    if bad_note.search(note) or CUT_UPPER.search(note) or _blocked_by_6a(note, text, items or {}):
        return False, "note says stale/superseded/retired/flagged/cut or cites an open §6a question"
    has_att = any("attestation" in t.lower() for t in tags)
    # A tag that mentions BENCH, or says "commented out", marks a bullet off the master.
    is_bench = any("BENCH" in t.upper() or "commented out" in t.lower() for t in tags)
    current_tags = [t for t in tags if t.upper().startswith("CURRENT MASTER")]
    current = any(not is_bench_tag and not UNTIL.search(t)
                  for t in current_tags for is_bench_tag in [("BENCH" in t.upper() or "commented out" in t.lower())])
    if current:
        return True, "CURRENT MASTER"
    if has_att:
        return True, ("BENCH with attestation" if is_bench else "attestation-tagged")
    if is_bench:
        return False, "BENCH without attestation"
    if current_tags:
        return False, "CURRENT MASTER left the master (until <date>), not bench"
    return False, "legacy or unattested bullet"


def stable_id(fact, entries):
    """ATT-<8 hex> from the fact's citable text. A repeated fact gets the next digest."""
    seed = re.sub(r"\s+", " ", fact).strip().lower()
    while True:
        cid = "ATT-" + hashlib.sha1(seed.encode()).hexdigest()[:8]
        if cid not in entries:
            return cid
        seed += "+"


def load(path=CATALOG):
    """Parse catalog.md into {ID: entry}. Keys are the catalog's own IDs, the stable
    ATT-<hash> IDs, and their ATT-L<line> aliases (same entry, "alias_of" set)."""
    entries = {}
    section = ""
    skipping = False
    lines = Path(path).read_text().splitlines()
    items = open_items_6a(lines)
    for n, line in enumerate(lines, start=1):
        if line.startswith("## ") or line.startswith("### "):
            heading = line.lstrip("#").strip()
            if line.startswith("## "):
                skipping = heading.startswith(SKIP_SECTIONS)
            section = heading
            continue
        if skipping:
            continue
        m = ID_LINE.match(line)
        if m:
            cid, text, rest = m.group(1), m.group(2), m.group(3)
            tags = _tags(rest)
            note = rest
            ok, why = _eligibility(tags, note, section, line, text=text, items=items)
            entries[cid] = {"text": text, "plain": plain(text), "line": n, "tags": tags,
                            "section": section, "eligible": ok, "reason": why}
            continue
        # Attested fact with no ID: a bullet line carrying [attestation: ...] in sections 2-5.
        if re.match(r"^\s*-\s", line) and "attestation" in line.lower() and "[" in line:
            body = re.sub(r"^\s*-\s+", "", line).strip()
            tags = _tags(line)
            ok, why = _eligibility(tags, line, section, line, fact=True, text=body, items=items)
            fact = plain(fact_part(body))
            cid = stable_id(fact, entries)
            entries[cid] = {"text": body, "plain": fact, "line": n, "tags": tags,
                            "section": section, "eligible": ok, "reason": why}
            entries[f"ATT-L{n}"] = {**entries[cid], "alias_of": cid}
    return entries


_CACHE = {}


def _entries():
    if "e" not in _CACHE:
        _CACHE["e"] = load()
    return _CACHE["e"]


def eligible(cid, entries=None):
    e = (entries or _entries()).get(cid)
    return bool(e and e["eligible"])


def main(argv):
    entries = load()
    if "--id" in argv:
        cid = argv[argv.index("--id") + 1]
        print(json.dumps(entries.get(cid, {"error": "not found"}), indent=2, ensure_ascii=False))
        return 0
    if "--json" in argv:
        print(json.dumps(entries, indent=2, ensure_ascii=False))
        return 0
    rows = [(k, v) for k, v in entries.items()
            if "alias_of" not in v and not ("--eligible" in argv and not v["eligible"])]
    for k, v in rows:
        mark = "ELIGIBLE" if v["eligible"] else "no"
        print(f"{k:14} {mark:8} L{v['line']:<5} {v['reason']:<45} {v['plain'][:70]}")
    print(f"{len(rows)} entries, {sum(v['eligible'] for _, v in rows)} eligible")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
