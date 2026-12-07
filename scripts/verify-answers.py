#!/usr/bin/env python3
"""Verify the free-response drafts in a role folder's packet.json against resumes/catalog.md.

Usage: python3 scripts/verify-answers.py <packet.json> [--accept-words w1,w2] [--max-words N]
       python3 scripts/verify-answers.py --text <file> [--company C] [--role R] [--out clean.md]
           [--accept-words w1,w2] [--max-words N]

Wording is free: answers are written for their reader, not
copied from catalog entries. What still fails is a false or unsourced fact.

For every field with status "free_response" and a draft, every sentence must:
  1. carry a [CATALOG-ID] citation if it states a number; a sentence with no
     number may go uncited (reported as a note, not a failure);
  2. cite only IDs that exist in catalog.md and are eligible under the
     two-source rule (scripts/catalog_ids.py; BENCH needs attestation);
  3. have every number token (with its adjacent "+", "%", "x", "K", "M", ...
     and the unit word right after it) present in the text of one of THAT
     sentence's cited entries. "20+" does not pass on an entry that says "20";
     "two" and "dozen" count as numbers;
  4. if it cites an entry that has bounds in config/candidate.json (by catalog
     section, or by naming the entry), match none of its forbidden patterns
     (a mechanical subset; the answer-draft skill still reads catalog §1d);
  5. content words found in none of the cited entries are listed as new words,
     for information only. They never fail a draft (--accept-words just hides them).

The field's draft must also fit its word limit: a limit written in the label
("max 150 words", "250 characters") or --max-words (default 120).

On PASS for a field: value = the draft with citations and surrounding whitespace
stripped, cited_ids = the IDs it cites in order. A free_response field with no
draft fails when it is required; an optional one is skipped and reported (value
stays null), so an optional "how did you hear about us" box does not block the
required answers. When every drafted free_response field passes (and at least one
does): packet verify = PASS, state = "verified". On FAIL: values are set to null,
verify = FAIL, and a "verified" state drops back to "drafted". Prints a per-field
report, writes it to packet verify.report, and exits 1 on FAIL (2 when the packet
has no free_response field at all).

--text checks a typed answer file or cover letter with the same sentence rules. The
file is a cited draft (Application_Answers.cited.md, Cover_Letter.cited.md). If it
has fenced code blocks, those blocks are the answers; otherwise every paragraph is,
apart from headings. A line with no sentence ending and no digit (a salutation, a
sign-off, a field label) is listed as NOT CHECKED, not skipped silently; one holding
a digit fails, so a bare claim can't pass as a label. It never edits the input.
On PASS, --out writes the file with citations stripped, ready to paste. Exits 0 on
PASS, 1 on FAIL.
"""
import datetime
import json
import re
import sys
from pathlib import Path

S = Path(__file__).resolve().parent
sys.path.insert(0, str(S))
import catalog_ids  # noqa: E402

# A number token: comma-grouped or plain digits, optional decimal, then an adjacent
# suffix (+ % x K M B, with K+ / M+ allowed). Digits glued to letters on the left
# (H2O, AES-256 is fine: "-" is allowed) are not numbers.
NUM = re.compile(r"(?<![A-Za-z0-9])\$?((?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?)(\+|%|x|[kKmMbB]\+?)?(?![0-9])")
SPELLED = re.compile(r"\b(two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|dozens?|hundreds?|thousands?|millions?)\b", re.I)
SPELLED_SKIP = {"two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven",
                "twelve", "dozen", "dozens", "hundred", "hundreds", "thousand", "thousands",
                "million", "millions"}
CITE_GROUP = re.compile(r"\[([^\[\]]+)\]")
ID_PART = re.compile(r"^[A-Z][A-Za-z0-9]*(?:-[A-Za-z0-9]+)+$")
WORD = re.compile(r"[A-Za-z][A-Za-z']*")
LIMIT = re.compile(r"(\d[\d,]*)\s*(words?|characters?|chars?)\b", re.I)

# Words that carry no content. Kept explicit so a reviewer can read it.
STOPWORDS = set("""
about above across after again against all also although always among and another any are
around as at away back be because been before being below between both but by can cannot
could did do does doing done down during each either else enough even ever every few for
from further get gets getting give given go goes going got had has have having he her here
hers herself him himself his how however i if in into is it its itself just keep kept know
known last least less like likely make makes making may might more most much must my myself
near need needs neither never next no nor not now of off often on once one only onto or other
others otherwise our ours ourselves out over own per perhaps please quite rather really same
she should since so some such than that the their theirs them themselves then there therefore
these they this those though through thus to too toward towards under until up upon us very
via was we were what whatever when whenever where whether which while who whom whose why will
with within without would yet you your yours yourself
also both each many several well much where while those
""".split())
# Generic application words always allowed (keep this list short and explicit).
AUTO_ALLOW = {"excited", "team", "role", "learned", "company", "opportunity", "internship", "interested"}
CONNECTIVES = set("""of and or to in the a an by for with on at from than is are was were as per that
which who while into across jan feb mar apr jun jul aug sep sept oct nov dec""".split())

# Mechanical subset of the catalog's §1d-style constraints, from config/candidate.json
# "bounds": each bound names an entry, its catalog section and forbidden patterns.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import candidate  # noqa: E402

BOUNDS = [(b["entry"], b["section"], [(pat, label) for pat, label in b["forbidden"]])
          for b in candidate.CFG.get("bounds", [])]


def stem(w):
    w = w.lower()
    for suf in ("ing", "ied", "ies", "ed", "es", "s"):
        if w.endswith(suf) and len(w) - len(suf) >= 4:
            w = w[: -len(suf)] + ("y" if suf in ("ied", "ies") else "")
            break
    if len(w) >= 5 and w[-1] == w[-2] and w[-1] not in "ssl":
        w = w[:-1]
    if w.endswith("e") and len(w) > 4:
        w = w[:-1]
    return w


def number_tokens(text):
    """[(key, raw, unit)] for every number in text. key = (digits, suffix) or ("word", w)."""
    out = []
    for m in NUM.finditer(text):
        digits = m.group(1).replace(",", "")
        suffix = (m.group(2) or "").lower()
        nxt = re.match(r"\s+([A-Za-z][A-Za-z-]*)", text[m.end():])
        out.append(((digits, suffix), m.group(0), nxt.group(1).lower() if nxt else None, m.start()))
    for m in SPELLED.finditer(text):
        nxt = re.match(r"\s+([A-Za-z][A-Za-z-]*)", text[m.end():])
        out.append((("word", m.group(0).lower()), m.group(0), nxt.group(1).lower() if nxt else None, m.start()))
    return out


def citations(sentence):
    """IDs cited in a sentence, in order, and the list of bracket groups that are NOT citations."""
    ids, bad = [], []
    for m in CITE_GROUP.finditer(sentence):
        parts = [p for p in re.split(r"[,;\s]+", m.group(1).strip()) if p]
        if parts and all(ID_PART.match(p) for p in parts):
            ids.extend(parts)
        else:
            bad.append(m.group(0))
    return ids, bad


def strip_cites(text):
    def repl(m):
        parts = [p for p in re.split(r"[,;\s]+", m.group(1).strip()) if p]
        return "" if parts and all(ID_PART.match(p) for p in parts) else m.group(0)
    s = CITE_GROUP.sub(repl, text)
    s = re.sub(r"\s+([.,;:!?])", r"\1", s)
    return re.sub(r"[ \t]{2,}", " ", s).strip()


ABBREV_END = re.compile(r"\b(Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec|e\.g|i\.e|vs|Inc|No|Mr|Ms|Dr)\.$|\b[A-Z]\.$")


def split_sentences(text):
    raw = re.split(r"(?<=[.!?])\s+(?=[\[\"“(A-Z0-9])", text.strip())
    out = []
    for p in raw:
        if out and ABBREV_END.search(out[-1]):
            out[-1] = out[-1] + " " + p
        else:
            out.append(p)
    return [s.strip() for s in out if s.strip()]


def vocab_of(text):
    return {stem(w) for w in re.findall(r"[A-Za-z][A-Za-z']*", text)}


def bound_problems(sentence, cited):
    probs = []
    for entry, section, forbidden in BOUNDS:
        hit = any(c.get("section", "").startswith(section) for c in cited) or re.search(rf"\b{re.escape(entry)}\b", sentence)
        if not hit:
            continue
        for pat, label in forbidden:
            if re.search(pat, sentence, re.I):
                probs.append(f"{entry} bound: {label}")
    return probs


def word_limit(label, default):
    m = LIMIT.search(label or "")
    if not m:
        return ("words", default)
    n = int(m.group(1).replace(",", ""))
    return ("characters" if m.group(2).lower().startswith("char") else "words", n)


def verify_field(field, catalog, packet, accept, max_words):
    lines = []
    ok = True
    draft = (field.get("draft") or "").strip()
    label = field.get("label", "")
    head = f"[{label}] ({field.get('id', '?')})"
    if not draft:
        if field.get("required"):
            return False, [head, "  FAIL: required free-response field has no draft"], []
        return None, [head, "  SKIPPED: optional and not drafted (the candidate's answer; value stays null)"], []
    cited_all = []
    company_role = set(
        stem(w) for w in re.findall(r"[A-Za-z][A-Za-z']*", f"{packet.get('company', '')} {packet.get('role', '')}")
    )
    allowed_stems = {stem(w) for w in AUTO_ALLOW} | company_role | {stem(w) for w in accept}
    new_words = set()
    sentences = split_sentences(draft)
    lines.append(head)
    for i, s in enumerate(sentences, 1):
        probs = []
        ids, bad = citations(s)
        for b in bad:
            probs.append(f"unresolved bracket {b} (placeholders must be resolved)")
        notes = []
        if not ids:
            if number_tokens(strip_cites(s)):
                probs.append("uncited sentence states a number (a number needs a [CATALOG-ID])")
            else:
                notes.append("uncited: wording is free, the fact must still be true")
        cited = []
        for cid in ids:
            e = catalog.get(cid)
            if e is None:
                probs.append(f"unknown ID [{cid}]")
            elif not e["eligible"]:
                probs.append(f"ineligible ID [{cid}] ({e['reason']})")
            else:
                cited.append((cid, e))
            if cid not in cited_all and e is not None and e["eligible"]:
                cited_all.append(cid)
        clean = strip_cites(s)
        cited_entries = [e for _, e in cited]
        cited_plain = " ".join(e["plain"] for e in cited_entries)
        cited_keys = set()
        for e in cited_entries:
            cited_keys |= {k for k, *_ in number_tokens(e["plain"])}
        cited_stems = vocab_of(cited_plain)
        # 3. numbers and their adjacent units
        for key, raw, unit, _pos in number_tokens(clean):
            if not cited_entries:
                break
            if key not in cited_keys:
                probs.append(f"number '{raw}' is not in the text of its cited entries ({', '.join(c for c, _ in cited) or 'none'})")
            elif unit and unit not in CONNECTIVES and len(unit) >= 3 and stem(unit) not in cited_stems and unit not in SPELLED_SKIP:
                probs.append(f"unit '{raw} {unit}' is not in the cited entries")
        # 4. Entry bounds (config/candidate.json)
        probs += bound_problems(clean, cited_entries)
        # 5. content words
        if cited_entries:
            for w in re.findall(r"[A-Za-z][A-Za-z']*", clean):
                wl = w.lower()
                if len(wl) < 4 or wl in STOPWORDS or wl in SPELLED_SKIP:
                    continue
                st = stem(wl)
                if st in cited_stems or st in allowed_stems:
                    continue
                new_words.add(wl)
                notes.append(f"new word '{wl}' (info only)")
        status = "OK" if not probs else "FAIL"
        lines.append(f"  s{i} {status}: {s}")
        for p in probs:
            lines.append(f"      - {p}")
        for n in notes:
            lines.append(f"      . {n}")
        if probs:
            ok = False
    # word or character limit
    lim_kind, lim = word_limit(label, max_words)
    stripped = " ".join(strip_cites(x) for x in sentences)
    measured = len(stripped) if lim_kind == "characters" else len(stripped.split())
    if measured > lim:
        ok = False
        lines.append(f"  FAIL: {measured} {lim_kind} over the limit of {lim}")
    else:
        lines.append(f"  length {measured} {lim_kind} (limit {lim})")
    if new_words:
        lines.append(f"  new words (info only, not a failure): {', '.join(sorted(new_words))}")
    lines.append(f"  field: {'PASS' if ok else 'FAIL'}")
    return ok, lines, cited_all


FENCE = re.compile(r"^```[^\n]*\n(.*?)^```[ \t]*$", re.S | re.M)


def text_blocks(text):
    """The answer blocks in a typed file: fenced blocks if any, else paragraphs."""
    fenced = FENCE.findall(text)
    source = fenced or [text]
    out = []
    for chunk in source:
        for para in re.split(r"\n\s*\n", chunk):
            para = " ".join(ln.strip() for ln in para.splitlines() if not ln.lstrip().startswith("#"))
            if para.strip():
                out.append(para.strip())
    return out


def run_text(path, company, role, accept, max_words, out_path):
    catalog = catalog_ids.load()
    packet = {"company": company, "role": role}
    report, passed, checked = [f"verify-answers --text: {path}", ""], 0, 0
    source = Path(path).read_text()
    for i, block in enumerate(text_blocks(source), 1):
        has_end = re.search(r"[.!?][\"”)\]]*\s*(\[[^\[\]]+\])?[.!?]?\s*$", block)
        if not has_end and not citations(block)[0]:
            if re.search(r"\d", block):
                report += [f"[block {i}] FAIL: holds a digit with no citation: {block}", ""]
                checked += 1
            else:
                report += [f"[block {i}] NOT CHECKED (no sentence): {block}", ""]
            continue
        field = {"id": f"block{i}", "label": f"block {i}", "draft": block, "required": True}
        ok, lines, _ = verify_field(field, catalog, packet, accept, max_words)
        report += lines + [""]
        checked += 1
        passed += bool(ok)
    overall = checked > 0 and passed == checked
    report.append(f"OVERALL: {'PASS' if overall else 'FAIL'} ({passed}/{checked} blocks pass)")
    print("\n".join(report))
    if overall and out_path:
        Path(out_path).write_text(strip_file_cites(source))
        print(f"wrote {out_path}")
    return 0 if overall else 1


def strip_file_cites(text):
    """Drop citation groups only, keeping the file's line structure and fences."""
    def repl(m):
        parts = [p for p in re.split(r"[,;\s]+", m.group(1).strip()) if p]
        return "" if parts and all(ID_PART.match(p) for p in parts) else m.group(0)
    s = CITE_GROUP.sub(repl, text)
    s = re.sub(r"[ \t]+([.,;:!?])", r"\1", s)
    return re.sub(r"[ \t]+$", "", s, flags=re.M)


def main(argv):
    if not argv:
        print(__doc__)
        return 2
    if argv[0] == "--text":
        if len(argv) < 2:
            print(__doc__)
            return 2
        def opt(name, default=""):
            return argv[argv.index(name) + 1] if name in argv else default
        words = [w.strip().lower() for w in opt("--accept-words").split(",") if w.strip()]
        return run_text(argv[1], opt("--company"), opt("--role"), words,
                        int(opt("--max-words", "2000")), opt("--out") or None)
    if argv[0].startswith("-"):
        print(__doc__)
        return 2
    path = Path(argv[0])
    accept = []
    max_words = 120
    if "--accept-words" in argv:
        accept = [w.strip().lower() for w in argv[argv.index("--accept-words") + 1].split(",") if w.strip()]
    if "--max-words" in argv:
        max_words = int(argv[argv.index("--max-words") + 1])
    packet = json.loads(path.read_text())
    catalog = catalog_ids.load()
    targets = [f for f in packet.get("fields", []) if f.get("status") == "free_response"]
    if not targets:
        print(f"{path}: no free_response fields; nothing to verify")
        return 2
    out, passed, drafts, skipped = [f"verify-answers: {path}", ""], 0, {}, 0
    for f in targets:
        ok, lines, cited = verify_field(f, catalog, packet, accept, max_words)
        out += lines + [""]
        if ok is None:
            skipped += 1
        else:
            passed += ok
        drafts[f.get("id")] = (ok, cited)
    checked = len(targets) - skipped
    overall = passed == checked and checked > 0
    note = f", {skipped} optional skipped" if skipped else ""
    out.append(f"OVERALL: {'PASS' if overall else 'FAIL'} ({passed}/{checked} drafted free-response fields pass{note})")
    report = "\n".join(out)
    print(report)

    now = datetime.datetime.now().astimezone().isoformat(timespec="seconds")
    for f in targets:
        ok, cited = drafts[f.get("id")]
        if ok:
            f["value"] = strip_cites(f["draft"].strip())
            f["cited_ids"] = cited
        else:
            f["value"] = None  # FAIL, or skipped optional field: nothing is filled
    packet["verify"] = {"result": "PASS" if overall else "FAIL", "at": now, "report": report}
    if overall:
        packet["state"] = "verified"
    elif packet.get("state") == "verified":
        packet["state"] = "drafted"
    path.write_text(json.dumps(packet, indent=2, ensure_ascii=False) + "\n")
    return 0 if overall else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
