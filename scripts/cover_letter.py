#!/usr/bin/env python3
"""Typeset a cover letter with the cover-letter template and file it in a role folder.

Usage:
  python3 scripts/cover_letter.py <body.txt> "<role folder>" --address "Line 1|Line 2|Line 3"
      [--greeting "Dear ... team,"] [--date "November 24, 2026"]

body.txt holds the letter's paragraphs only, separated by blank lines: no greeting,
no sign-off, no [CATALOG-ID] citations (run verify-answers.py on the cited draft first).
Writes <prefix>_Cover_Letter.tex and .pdf (prefix from config/candidate.json) into the role folder and fails unless the
PDF is exactly one page. Template: resumes/cover-letter/template.tex.
"""
import argparse, datetime, os, re, shutil, subprocess, sys, tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = os.path.join(ROOT, "resumes", "cover-letter", "template.tex")
sys.path.insert(0, os.path.join(ROOT, "scripts"))
import candidate  # noqa: E402

NAME = f"{candidate.PREFIX}_Cover_Letter"
_c = candidate.CFG["contact"]
HEADER = {"<<NAME>>": candidate.NAME,
          "<<CONTACT1>>": " $|$ ".join(_c[k] for k in ("location", "phone", "email", "website") if _c.get(k)),
          "<<CONTACT2>>": " $|$ ".join(_c[k] for k in ("linkedin", "github") if _c.get(k))}


def tex_escape(s):
    for a, b in (("\\", r"\textbackslash{}"), ("&", r"\&"), ("%", r"\%"), ("$", r"\$"),
                 ("#", r"\#"), ("_", r"\_"), ("{", r"\{"), ("}", r"\}"),
                 ("~", r"\textasciitilde{}"), ("^", r"\textasciicircum{}")):
        s = s.replace(a, b)
    return s


def build(body, address, greeting, date):
    if re.search(r"\[[A-Z]+-[A-Za-z0-9-]+\]", body):
        sys.exit("body still carries [CATALOG-ID] citations; strip them first")
    paras = [" ".join(p.split()) for p in re.split(r"\n\s*\n", body.strip()) if p.strip()]
    tex = open(TEMPLATE).read()
    fill = {**HEADER, "<<DATE>>": tex_escape(date),
            "<<ADDRESS>>": " \\\\\n".join(tex_escape(l.strip()) for l in address.split("|")),
            "<<GREETING>>": tex_escape(greeting),
            "<<BODY>>": "\n\n".join(tex_escape(p) for p in paras)}
    for k, v in fill.items():
        tex = tex.replace(k, v)
    return tex


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("body"); ap.add_argument("folder")
    ap.add_argument("--address", required=True)
    ap.add_argument("--greeting", default="Dear Hiring Team,")
    d = datetime.date.today()
    ap.add_argument("--date", default=f"{d.strftime('%B')} {d.day}, {d.year}")
    a = ap.parse_args()
    if not os.path.isdir(a.folder):
        sys.exit(f"no such folder: {a.folder}")
    tex = build(open(a.body).read(), a.address, a.greeting, a.date)
    with tempfile.TemporaryDirectory() as tmp:
        src = os.path.join(tmp, NAME + ".tex")
        open(src, "w").write(tex)
        r = subprocess.run(["tectonic", "-o", tmp, src], capture_output=True, text=True)
        pdf = os.path.join(tmp, NAME + ".pdf")
        if r.returncode or not os.path.exists(pdf):
            sys.exit("tectonic failed:\n" + r.stderr[-800:])
        info = subprocess.run(["pdfinfo", pdf], capture_output=True, text=True).stdout
        pages = int(re.search(r"Pages:\s+(\d+)", info).group(1))
        if pages != 1:
            sys.exit(f"FAIL: {pages} pages (must be 1); shorten the letter")
        for ext in (".tex", ".pdf"):
            shutil.copy(os.path.join(tmp, NAME + ext), os.path.join(a.folder, NAME + ext))
    print(f"OK: wrote {os.path.join(a.folder, NAME + '.pdf')} (1 page)")


if __name__ == "__main__":
    main()
