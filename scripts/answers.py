#!/usr/bin/env python3
"""Load answers.md, the application answers bank, and match form labels to its keys.

Stdlib only. The file format and tag rules are in docs/automation-contract.md
("answers.md tags (step 2)").

API (import with sys.path pointing at scripts/):

    load_answers(path="answers.md") -> dict[str, dict]
    match_label(label, answers) -> str | None

CLI (run from anywhere; the default file is the repo's answers.md):

    python3 scripts/answers.py           table of every key
    python3 scripts/answers.py --json    the whole dict as JSON
    python3 scripts/answers.py --asks    every key with confidence ask
"""

from __future__ import annotations

import argparse
import ast
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT_PATH = "answers.md"
PRIVATE_PATH = ROOT / "applications" / "private" / "answers.local.md"

# A form label longer than this is a free-response question, never a bank key.
MAX_LABEL_WORDS = 12

# Dropped when counting how many meaningful words a label or alias has. Word
# order and contiguity still use every word, so "authorized to work" still matches.
STOPWORDS = frozenset(
    """
    a about an and any are as at be by can could describe do does enter for from
    have has how i if in is it may me my no now of on optional or our please
    provide select should tell the this to us we what when where which who will
    with would you your yes currently future choose
    """.split()
)

_FENCE = re.compile(r"^```python[ \t]*\n(.*?)^```[ \t]*$", re.M | re.S)
_HEADING = re.compile(r"^## (.+?)\s*$", re.M)
_TAG = re.compile(r"^(confidence|aliases)\s*:\s*(.*)$")
_WORD = re.compile(r"[a-z0-9]+")


def _tokens(text: str) -> list[str]:
    """Lowercase words. Punctuation, '*' and '(optional)' are dropped."""
    return _WORD.findall(text.lower().replace("(optional)", " "))


def _norm(text: str) -> str:
    return " ".join(_tokens(text))


def _content(tokens: list[str]) -> list[str]:
    return [t for t in tokens if t not in STOPWORDS]


def _split_comment(comment: str) -> tuple[str, dict[str, str]]:
    """Split a trailing comment into its source text and its tags."""
    source_parts: list[str] = []
    tags: dict[str, str] = {}
    for part in comment.split("·"):
        part = part.strip()
        m = _TAG.match(part)
        if m:
            tags[m.group(1)] = m.group(2).strip()
        elif part:
            source_parts.append(part)
    return " · ".join(source_parts), tags


def _question_above(lines: list[str], index: int) -> str:
    """The question comment for lines[index].

    That is the contiguous '#' block directly above it. When the key has no
    comment of its own (last_name under first_name's comment), the nearest
    comment block above it in the same fence is used instead.
    """
    i = index - 1
    while i >= 0 and not lines[i].lstrip().startswith("#"):
        i -= 1
    out: list[str] = []
    while i >= 0 and lines[i].lstrip().startswith("#"):
        out.append(lines[i].lstrip()[1:].strip())
        i -= 1
    return " ".join(reversed(out))


def _confidence(tag: str, source: str, value: str) -> str:
    """exact or ask. A tag can only downgrade what the source supports."""
    lowered = source.lower()
    if not value or "candidate fills in" in lowered:
        return "ask"
    if tag:
        return tag
    if "master" in lowered or "catalog" in lowered:
        return "exact"
    return "ask"


def load_answers(path: str | Path = DEFAULT_PATH, private: bool = True) -> dict[str, dict]:
    """Load the answers bank, with the candidate's git-ignored values laid over the repo's.

    The overlay applies only to the repo's answers.md, and only to keys that
    file already defines. Without the private file those keys stay blank asks,
    so a checkout elsewhere never fills them.
    """
    answers = _parse(path)
    p = Path(path)
    if not p.is_absolute() and not p.exists():
        p = ROOT / p
    if private and p.resolve() == (ROOT / DEFAULT_PATH).resolve() and PRIVATE_PATH.exists():
        for key, entry in _parse(PRIVATE_PATH).items():
            if key not in answers:
                raise ValueError(f"{PRIVATE_PATH}: {key} is not in answers.md")
            answers[key].update(value=entry["value"], confidence=entry["confidence"], source=entry["source"])
    return answers


def _parse(path: str | Path) -> dict[str, dict]:
    """Parse every `key = value` assignment in the fenced python blocks of an answers file.

    Returns {key: {"value", "confidence", "aliases", "source", "section", "question"}}.
    A relative path that does not exist from the working directory is tried
    against the repo root.
    """
    p = Path(path)
    if not p.is_absolute() and not p.exists():
        p = ROOT / p
    text = p.read_text(encoding="utf-8")
    headings = [(m.start(), m.group(1)) for m in _HEADING.finditer(text)]

    answers: dict[str, dict] = {}
    for fence in _FENCE.finditer(text):
        body = fence.group(1)
        body_lines = body.splitlines()
        first_line = text.count("\n", 0, fence.start(1)) + 1
        section = ""
        for pos, title in headings:
            if pos < fence.start():
                section = title

        for node in ast.parse(body, filename=str(p)).body:
            if not (
                isinstance(node, ast.Assign)
                and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
            ):
                continue
            key = node.targets[0].id
            where = f"{p}:{first_line + node.lineno - 1}"
            if not (
                isinstance(node.value, ast.Constant) and isinstance(node.value.value, str)
            ):
                raise ValueError(f"{where}: {key} must be a string literal")
            if key in answers:
                raise ValueError(f"{where}: duplicate key {key}")

            value = node.value.value
            raw = body_lines[node.lineno - 1]
            # end_col_offset counts UTF-8 bytes, so slice the encoded line.
            rest = raw.encode("utf-8")[node.value.end_col_offset :].decode("utf-8").strip()
            comment = rest[1:].strip() if rest.startswith("#") else ""
            source, tags = _split_comment(comment)

            tag = tags.get("confidence", "").lower()
            if tag not in ("", "exact", "ask"):
                raise ValueError(f"{where}: confidence must be exact or ask, got {tag!r}")
            aliases = [a.strip().lower() for a in tags.get("aliases", "").split(",") if a.strip()]

            answers[key] = {
                "value": value,
                "confidence": _confidence(tag, source, value),
                "aliases": aliases,
                "source": source,
                "section": section,
                "question": _question_above(body_lines, node.lineno - 1),
            }
    return answers


def match_label(label: str, answers: dict) -> str | None:
    """Return the answers key a form label asks for, or None when no match is clearly safe.

    1. Exact: the label, normalized, equals the key name or one of its aliases.
    2. Phrase: an alias appears as a run of consecutive words in the label. An
       alias of one meaningful word counts only when the label has at most two,
       so "city" never matches "capacity" and "school" never matches a sentence.
       The strongest alias wins; a tie between different keys returns None.
    Labels longer than MAX_LABEL_WORDS are free-response questions and return None.
    """
    toks = _tokens(label)
    if not toks or len(toks) > MAX_LABEL_WORDS:
        return None
    norm = " ".join(toks)

    exact = [
        key
        for key, entry in answers.items()
        if norm == _norm(key) or any(norm == _norm(a) for a in entry.get("aliases", []))
    ]
    if len(exact) == 1:
        return exact[0]
    if len(exact) > 1:
        return None

    label_content = _content(toks)
    scored: list[tuple[int, str]] = []
    for key, entry in answers.items():
        best = 0
        for alias in entry.get("aliases", []):
            atoks = _tokens(alias)
            acontent = _content(atoks)
            if not acontent or not _contains(toks, atoks):
                continue
            if len(acontent) < 2 and len(label_content) > 2:
                continue
            best = max(best, len(acontent))
        if best:
            scored.append((best, key))
    if not scored:
        return None
    scored.sort(reverse=True)
    if len(scored) > 1 and scored[1][0] == scored[0][0]:
        return None
    return scored[0][1]


def _contains(haystack: list[str], needle: list[str]) -> bool:
    n = len(needle)
    return any(haystack[i : i + n] == needle for i in range(len(haystack) - n + 1))


def _print_table(answers: dict[str, dict]) -> None:
    print(f"{'key':<26} {'conf':<5} {'value':<34} section")
    for key, e in answers.items():
        value = e["value"] if len(e["value"]) <= 32 else e["value"][:29] + "..."
        print(f"{key:<26} {e['confidence']:<5} {value!r:<34} {e['section']}")
    total = len(answers)
    asks = sum(1 for e in answers.values() if e["confidence"] == "ask")
    print(f"\n{total} keys, {asks} ask, {total - asks} exact")


def _print_asks(answers: dict[str, dict]) -> None:
    for key, e in answers.items():
        if e["confidence"] != "ask":
            continue
        question = e["question"] or e["source"]
        if len(question) > 100:
            question = question[:97] + "..."
        print(f"{key:<26} {question}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("path", nargs="?", default=str(ROOT / DEFAULT_PATH), help="answers file (default: repo answers.md)")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--json", action="store_true", help="dump the whole dict as JSON")
    group.add_argument("--asks", action="store_true", help="list every key with confidence ask")
    args = parser.parse_args(argv)

    answers = load_answers(args.path)
    if args.json:
        json.dump(answers, sys.stdout, indent=2, ensure_ascii=False)
        print()
    elif args.asks:
        _print_asks(answers)
    else:
        _print_table(answers)
    return 0


if __name__ == "__main__":
    sys.exit(main())
