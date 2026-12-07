#!/usr/bin/env python3
"""List posting terms that a resume carries only in another form.

Usage:
  python3 scripts/phrase_check.py <resume.tex> --terms "A/B test; REST APIs; CI/CD"
  python3 scripts/phrase_check.py <resume.tex> --terms-file <terms.txt>

The terms are variant-plan Step 1a's list, in the posting's exact form. Terms are
split on newlines, semicolons and commas. For each term the script reads every
bullet, project heading and Skills row of the .tex and prints one line:

  VARIANT  the page says it another way (e.g. "A/B testing" for "A/B test"):
           a candidate for swapping in the posting's form, with where it sits
  ABSENT   no form of the term is on the page
  EXACT    the posting's form is already on the page

It prints lists only: no score, percentage or count (decisions.md, 2026-11-05
and 2026-11-20). A VARIANT is a proposal for variant-plan Step 4, and only when the
posting's form describes the same fact. An ABSENT term is still placed only when a
catalog fact supports it. Matching is by a small suffix stemmer, so synonyms and
acronyms ("Postgres" for "PostgreSQL", "CI/CD" for "continuous integration") are
not found; Step 1a covers those by hand.

Idea from Resume-Tailor-AI's variant-keyword fix (commit f3c2c32, MIT); no code
copied. See docs/third-party/Resume-Tailor-AI-NOTICE.md.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import tex2txt  # noqa: E402

TOKEN = re.compile(r"[a-z0-9][a-z0-9+#]*(?:[./][a-z0-9+#]+)*")
# Longest first; one suffix is removed per token.
SUFFIXES = [
    ("ability", ""), ("ations", ""), ("ation", ""), ("ments", ""), ("ment", ""),
    ("able", ""), ("ings", ""), ("ing", ""), ("ies", "y"), ("ied", "y"),
    ("ers", ""), ("er", ""), ("es", ""), ("ed", ""), ("s", ""),
]
MIN_STEM = 3


def stem(tok):
    if "/" in tok or "." in tok or not tok.isalpha():
        return tok  # a/b, ci/cd, node.js, c++, s3: compare as written
    # Strip until nothing applies, so engineering -> engineer -> engin meets engineer.
    changed = True
    while changed:
        changed = False
        for suf, rep in SUFFIXES:
            if tok.endswith(suf) and not (suf == "s" and tok.endswith("ss")):
                cut = tok[: -len(suf)] + rep
                if len(cut) >= MIN_STEM:
                    tok, changed = cut, True
                    break
    if len(tok) > MIN_STEM and tok.endswith("e"):
        tok = tok[:-1]
    if len(tok) > MIN_STEM and tok[-1] == tok[-2] and tok[-1] not in "aeiouylsz":
        tok = tok[:-1]  # planning -> plann -> plan
    return tok


def tokens(text):
    """[(stem, start, end, parts)] for each token of text, lowercased.

    parts splits a slash pair of real words ("TypeScript/JavaScript", "Linux/Unix")
    so either word can match; short pairs ("A/B", "CI/CD") stay whole.
    """
    out = []
    for m in TOKEN.finditer(text.lower()):
        tok, parts = m.group(), []
        bits = tok.split("/")
        if len(bits) > 1 and all(len(b) >= 3 for b in bits):
            off = m.start()
            for b in bits:
                parts.append((stem(b), off, off + len(b)))
                off += len(b) + 1
        out.append((stem(tok), m.start(), m.end(), parts))
    return out


def match_at(want, toks, i):
    """(start, end) of the page text matching the term's stems at toks[i], or None."""
    spans = []
    for w, (s, a, b, parts) in zip(want, toks[i : i + len(want)]):
        if w == s:
            spans.append((a, b))
            continue
        hit = next(((pa, pb) for ps, pa, pb in parts if ps == w), None)
        if hit is None:
            return None
        spans.append(hit)
    return spans[0][0], spans[-1][1]


def norm(s):
    return re.sub(r"\s+", " ", s.lower()).strip()


def units(tex_src):
    """[(where, text)] for every bullet, project heading and Skills row."""
    src = tex2txt.strip_comments(tex_src)
    body = src.split("\\begin{document}", 1)[1].split("\\end{document}", 1)[0]
    secs = {k.lower(): v for k, v in tex2txt.sections(body).items()}
    out = []
    if "experience" in secs:
        for (title, _d, company, _l), bullets in tex2txt.entries(secs["experience"], "\\resumeSubheading", 4):
            out.append((f"Experience · {company} · title", title))
            out += [(f"Experience · {company} · bullet {i}", b) for i, b in enumerate(bullets, 1)]
    if "projects" in secs:
        for (head, _d), bullets in tex2txt.entries(secs["projects"], "\\resumeProjectHeading", 2):
            name = head.split("|")[0].strip()
            out.append((f"Projects · {name} · heading", head))
            out += [(f"Projects · {name} · bullet {i}", b) for i, b in enumerate(bullets, 1)]
    sk = secs.get("skills") or secs.get("technical skills")
    if sk:
        for m in re.finditer(r"\\textbf\{([^}]*)\}\s*\{:\s*((?:[^{}]|\{[^{}]*\})*)\}", sk):
            out.append((f"Skills · {tex2txt.clean(m.group(1))}", tex2txt.clean(m.group(2))))
    return out


def check(term, page):
    """('EXACT'|'VARIANT'|'ABSENT', [(where, surface form)])."""
    want = [t[0] for t in tokens(term)]
    if not want:
        return "ABSENT", []
    exact, variant = [], []
    for where, text in page:
        toks = tokens(text)
        for i in range(len(toks) - len(want) + 1):
            span = match_at(want, toks, i)
            if span:
                surface = text[span[0] : span[1]]
                (exact if norm(surface) == norm(term) else variant).append((where, surface))
    if exact:
        return "EXACT", exact
    if variant:
        return "VARIANT", variant
    return "ABSENT", []


def split_terms(raw):
    seen, out = set(), []
    for t in re.split(r"[\n;,]", raw):
        t = t.strip()
        if t and norm(t) not in seen:
            seen.add(norm(t))
            out.append(t)
    return out


def report(tex_path, terms):
    page = units(Path(tex_path).read_text(encoding="utf-8"))
    rows = {"VARIANT": [], "ABSENT": [], "EXACT": []}
    for term in terms:
        kind, hits = check(term, page)
        rows[kind].append((term, hits))
    lines = [f"Phrase check: {tex_path}"]
    for term, hits in rows["VARIANT"]:
        forms = sorted({h[1] for h in hits}, key=str.lower)
        lines.append(f'VARIANT  "{term}"  page says: ' + ", ".join(f'"{f}"' for f in forms))
        lines += [f"           {where}" + ("  (title is fixed: leave it)" if where.endswith("· title") else "")
                  for where, _ in hits]
    for term, _ in rows["ABSENT"]:
        lines.append(f'ABSENT   "{term}"')
    for term, hits in rows["EXACT"]:
        lines.append(f'EXACT    "{term}"  ({hits[0][0]})')
    lines.append("Swap a VARIANT only where the posting's form describes the same fact. "
                 "Place an ABSENT term only from a catalog fact.")
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("tex")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--terms")
    g.add_argument("--terms-file")
    a = ap.parse_args()
    raw = a.terms if a.terms is not None else Path(a.terms_file).read_text(encoding="utf-8")
    terms = split_terms(raw)
    if not terms:
        sys.exit("no terms given")
    print(report(a.tex, terms))


if __name__ == "__main__":
    main()
