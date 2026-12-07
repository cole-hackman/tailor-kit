#!/usr/bin/env python3
"""Print apply/adapters/common.js + <ats>.js + interlock.js as one injectable string.

Usage: python3 scripts/build-adapter.py ashby|greenhouse|lever > adapter.js

Safety gate (exits 1, prints nothing to stdout):
  * the word "submit" (case-insensitive) anywhere in the code, comments stripped;
  * keypress, Enter or Return, and form submit calls (typeChars sends printable characters only);
  * more than one ".click(" call in the concatenated source. The only one is
    inside U.safeClick, which is the sole click path and refuses submit-type controls.

interlock.js names the submit methods to replace them, so it skips the first gate and
gets its own: no clicks, focus or Enter, and no call to a submit method, directly or
through the saved originals. The original methods may only be stored and restored.
"""
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ADAPTERS = ROOT / "apply" / "adapters"
ATS = {"ashby", "greenhouse", "lever"}

FORBIDDEN = [
    (re.compile(r"submit", re.I), "the word 'submit'"),
    (re.compile(r"requestSubmit|\.form\.|\bform\s*\.\s*submit"), "a form submit call"),
    (re.compile(r"\bkeypress\b|\bEnter\b|\bReturn\b"), "a keypress, Enter or Return"),
    (re.compile(r"\.focus\s*\("), "a focus call"),
]
INTERLOCK_FORBIDDEN = [
    (re.compile(r"\.click\s*\("), "a click"),
    (re.compile(r"\.focus\s*\("), "a focus call"),
    (re.compile(r"\bkeypress\b|\bEnter\b|\bReturn\b"), "a keypress, Enter or Return"),
    (re.compile(r"\b(?:submit|requestSubmit)\s*\("), "a submit call"),
    (re.compile(r"\b(?:realSubmit|realRequest)\s*(?:\(|\.)"), "a call through a saved submit method"),
    (re.compile(r"\[\s*['\"`]"), "a computed property"),
    (re.compile(r"\beval\b|\bFunction\s*\("), "dynamic code"),
]


def strip_comments(src: str) -> str:
    """Remove /* */ and // comments, leaving string and template literals intact."""
    out = []
    i, n = 0, len(src)
    quote = None
    while i < n:
        c = src[i]
        if quote:
            out.append(c)
            if c == "\\" and i + 1 < n:
                out.append(src[i + 1])
                i += 2
                continue
            if c == quote:
                quote = None
            i += 1
            continue
        if c in "'\"`":
            quote = c
            out.append(c)
            i += 1
            continue
        if c == "/" and i + 1 < n and src[i + 1] == "*":
            end = src.find("*/", i + 2)
            i = n if end < 0 else end + 2
            out.append(" ")
            continue
        if c == "/" and i + 1 < n and src[i + 1] == "/":
            end = src.find("\n", i)
            i = n if end < 0 else end
            continue
        out.append(c)
        i += 1
    return "".join(out)


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] not in ATS:
        print("usage: build-adapter.py ashby|greenhouse|lever", file=sys.stderr)
        return 2
    ats = sys.argv[1]
    common = (ADAPTERS / "common.js").read_text(encoding="utf-8")
    adapter = (ADAPTERS / f"{ats}.js").read_text(encoding="utf-8")
    combined = common + "\n" + adapter
    interlock = (ADAPTERS / "interlock.js").read_text(encoding="utf-8")

    code = strip_comments(combined)
    problems = []
    for pattern, label in FORBIDDEN:
        for m in pattern.finditer(code):
            line = code.count("\n", 0, m.start()) + 1
            problems.append(f"line {line}: {label}: {m.group(0)!r}")
    clicks = len(re.findall(r"\.click\s*\(", code))
    if clicks != 1:
        problems.append(f"expected exactly one .click( call (inside U.safeClick), found {clicks}")

    guard = strip_comments(interlock)
    for pattern, label in INTERLOCK_FORBIDDEN:
        for m in pattern.finditer(guard):
            line = guard.count("\n", 0, m.start()) + 1
            problems.append(f"interlock.js line {line}: {label}: {m.group(0)!r}")

    if problems:
        print(f"build-adapter: {ats} refused:", file=sys.stderr)
        for p in problems:
            print("  " + p, file=sys.stderr)
        return 1

    sys.stdout.write(combined + "\n" + interlock)
    return 0


if __name__ == "__main__":
    sys.exit(main())
