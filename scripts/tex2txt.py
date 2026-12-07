#!/usr/bin/env python3
"""Build the copy-paste .txt from a tailored resume .tex, and verify it against the PDF.

Usage: python3 scripts/tex2txt.py <resume.tex> <out.txt> <compiled.pdf>

Every bullet, heading field and skills line is taken from the .tex only.
Then each emitted line is checked (whitespace-insensitive) against the PDF's
extracted text; the script exits non-zero if any line is not found in the PDF.

Reading-order check (the "paste it into plain text" test): within each
section, entries must appear in the PDF text in .tex order, each entry's
heading fields (title, dates, company, location) must sit within HEAD_WINDOW
lines of each other, and its bullets must follow the heading in order. A line
that is present but out of place fails the run.
"""
import bisect
import re
import sys

from pypdf import PdfReader

HEAD_WINDOW = 4  # max PDF lines from an entry's title to its last heading field


def strip_comments(src):
    out = []
    for line in src.splitlines():
        # drop from first unescaped % to end of line
        m = re.search(r"(?<!\\)%", line)
        out.append(line[: m.start()] if m else line)
    return "\n".join(out)


def read_group(s, i):
    """s[i] must be '{'; return (content, index after closing brace)."""
    assert s[i] == "{", s[i : i + 30]
    depth, j = 0, i
    while j < len(s):
        c = s[j]
        if c == "\\":
            j += 2
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return s[i + 1 : j], j + 1
        j += 1
    raise ValueError("unbalanced braces")


def read_args(s, i, n):
    args = []
    for _ in range(n):
        while s[i].isspace():
            i += 1
        a, i = read_group(s, i)
        args.append(a)
    return args, i


def clean(t):
    t = re.sub(r"\\href\{[^{}]*\}\{((?:[^{}]|\{[^{}]*\})*)\}", r"\1", t)
    for _ in range(3):
        t = re.sub(r"\\(?:textbf|emph|textit|underline|small|large|Huge|scshape|texttt)\s*\{((?:[^{}]|\{[^{}]*\})*)\}", r"\1", t)
    t = re.sub(r"\\(?:small|large|Huge|scshape|normalsize|footnotesize)\b\s*", "", t)
    t = re.sub(r"\\vspace\{[^}]*\}", "", t)
    t = t.replace("$|$", "|")
    t = t.replace("\\\\", " ")
    t = t.replace("\\%", "%").replace("\\&", "&").replace("\\$", "$").replace("\\#", "#").replace("\\_", "_")
    t = t.replace("---", "\u2014").replace("--", "\u2013")
    t = t.replace("``", "\u201c").replace("''", "\u201d")
    t = t.replace("~", " ")
    t = t.replace("{", "").replace("}", "")
    t = re.sub(r"\s+", " ", t).strip()
    return t


def sections(body):
    parts = re.split(r"\\section\{([^}]*)\}", body)
    out = {}
    for k in range(1, len(parts), 2):
        out[parts[k].strip()] = parts[k + 1]
    return out


def items(block):
    res, i = [], 0
    while True:
        j = block.find("\\resumeItem{", i)
        if j < 0:
            return res
        (a,), i = read_args(block, j + len("\\resumeItem"), 1)
        res.append(clean(a))


def entries(block, macro, nargs):
    """Split a section into entries headed by `macro`, each with its bullets."""
    res = []
    starts = [m.start() for m in re.finditer(re.escape(macro) + r"(?![A-Za-z])", block)]
    for n, st in enumerate(starts):
        args, after = read_args(block, st + len(macro), nargs)
        end = starts[n + 1] if n + 1 < len(starts) else len(block)
        res.append(([clean(a) for a in args], items(block[after:end])))
    return res


def main():
    tex_path, out_path, pdf_path = sys.argv[1:4]
    src = strip_comments(open(tex_path, encoding="utf-8").read())
    body = src.split("\\begin{document}", 1)[1].split("\\end{document}", 1)[0]
    secs = sections(body)
    lines = []
    # Structure for the reading-order check: section -> [(heading fields, bullets)].
    plan = []

    def find(name):
        for k, v in secs.items():
            if k.lower() == name.lower():
                return v
        return None

    exp = find("Experience")
    if exp:
        lines += ["EXPERIENCE", ""]
        plan.append(("Experience", []))
        for (title, dates, company, location), bullets in entries(exp, "\\resumeSubheading", 4):
            lines += [f"Title: {title}", f"Company: {company}", f"Location: {location}", f"Dates: {dates}", "Description:"]
            lines += [f"\u2022 {b}" for b in bullets]
            lines.append("")
            plan[-1][1].append(([title, dates, company, location], bullets))

    proj = find("Projects")
    if proj:
        lines += ["PROJECTS", ""]
        plan.append(("Projects", []))
        for (head, dates), bullets in entries(proj, "\\resumeProjectHeading", 2):
            fields = [f.strip() for f in head.split("|")]
            lines.append(f"Title: {fields[0]}")
            if len(fields) > 1:
                lines.append(f"Technologies: {fields[1]}")
            for extra in fields[2:]:
                lines.append(f"Link: {extra}")
            lines += [f"Dates: {dates}", "Description:"]
            lines += [f"\u2022 {b}" for b in bullets]
            lines.append("")
            plan[-1][1].append((fields + [dates], bullets))

    edu = find("Education")
    if edu:
        lines += ["EDUCATION", ""]
        plan.append(("Education", []))
        for (school, loc, degree, dates), bullets in entries(edu, "\\resumeSubheading", 4):
            lines += [school, loc, degree, dates]
            lines += bullets
            plan[-1][1].append(([school, loc, degree, dates], bullets))
        lines.append("")

    sk = find("Skills") or find("Technical Skills")
    if sk:
        lines += ["SKILLS", ""]
        skills = []
        for m in re.finditer(r"\\textbf\{([^}]*)\}\s*\{:\s*((?:[^{}]|\{[^{}]*\})*)\}", sk):
            skills.append(f"{clean(m.group(1))}: {clean(m.group(2))}")
        lines += skills
        lines.append("")
        plan.append(("Skills", [([], skills)]))

    text = "\n".join(lines).rstrip() + "\n"
    for bad in ("\\", "{", "}"):
        if bad in text:
            sys.exit(f"FAIL: leftover LaTeX character {bad!r} in output")
    open(out_path, "w", encoding="utf-8").write(text)

    # Verify every emitted content line against the PDF text.
    pdf_lines = [ln for p in PdfReader(pdf_path).pages for ln in p.extract_text().splitlines()]

    def norm(s):
        s = s.replace("\u2019", "'").replace("\u2018", "'").replace("\ufb00", "ff").replace("\ufb01", "fi")
        s = s.replace("\ufb02", "fl").replace("\ufb03", "ffi").replace("\ufb04", "ffl").replace("\u2022", "")
        return re.sub(r"\s+", "", s)

    # The PDF as one whitespace-free stream, plus the offset where each PDF line starts,
    # so a match's character offset maps back to a line number.
    nlines = [norm(ln) for ln in pdf_lines]
    starts, off = [], 0
    for nl in nlines:
        starts.append(off)
        off += len(nl)
    npdf = "".join(nlines)

    def line_of(offset):
        return bisect.bisect_right(starts, offset) - 1

    missing = []
    for ln in text.splitlines():
        if not ln or ln in ("EXPERIENCE", "PROJECTS", "EDUCATION", "SKILLS", "Description:"):
            continue
        val = ln.split(": ", 1)[1] if re.match(r"^(Title|Company|Location|Dates|Technologies|Link): ", ln) else ln
        if norm(val) not in npdf:
            missing.append(ln)
    n_bullets = sum(1 for ln in text.splitlines() if ln.startswith("\u2022"))
    if missing:
        print("FAIL: lines not found verbatim in PDF text:")
        for m in missing:
            print("  ", m)
        sys.exit(1)

    # Reading-order check. Within a section, each entry's title must come after the
    # previous entry's last bullet; its other heading fields must sit within
    # HEAD_WINDOW PDF lines of the title; its bullets must follow the heading in order.
    order = []
    for section, ents in plan:
        cursor = 0
        for head, bullets in ents:
            if head:
                title, rest = head[0], head[1:]
                t = npdf.find(norm(title), cursor)
                if t < 0:
                    order.append(f"{section}: entry '{title}' appears before the previous entry's bullets")
                    continue
                t_line, last = line_of(t), t
                for field in rest:
                    f = npdf.find(norm(field), t)
                    if f < 0 or line_of(f) - t_line > HEAD_WINDOW:
                        where = "not after the title" if f < 0 else f"{line_of(f) - t_line} lines below the title"
                        order.append(f"{section}: '{field}' for entry '{title}' is {where}")
                    else:
                        last = max(last, f)
                cursor = last + 1
            for b in bullets:
                p = npdf.find(norm(b), cursor)
                if p < 0:
                    order.append(f"{section}: out of order: {b[:70]}")
                    continue
                cursor = p + len(norm(b))
    if order:
        print("FAIL: PDF reading order differs from the .tex:")
        for o in order:
            print("  ", o)
        sys.exit(1)
    print(f"OK: wrote {out_path} ({n_bullets} bullets); every line matches the PDF text, in reading order")


if __name__ == "__main__":
    main()
