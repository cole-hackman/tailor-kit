#!/usr/bin/env python3
"""Compile a resume .tex and verify its layout.

Passes only if the PDF is exactly one page and every two-line bullet's second
line falls between MIN and MAX characters (no orphan tails, no overflow).

Usage:  python3 scripts/check-resume.py resumes/master/resume_swe.tex
Needs:  tectonic (or pdflatex) on PATH, and pypdf.
"""
import pathlib
import shutil
import subprocess
import sys
import tempfile

from pypdf import PdfReader

MIN, MAX = 59, 105
HEADERS = {"Education", "Experience", "Projects", "Technical Skills", "Skills"}

if len(sys.argv) != 2:
    sys.exit(__doc__)

tex = pathlib.Path(sys.argv[1]).resolve()
out = pathlib.Path(tempfile.mkdtemp())

if shutil.which("tectonic"):
    cmd = ["tectonic", "-o", str(out), str(tex)]
elif shutil.which("pdflatex"):
    cmd = ["pdflatex", "-interaction=nonstopmode", f"-output-directory={out}", str(tex)]
else:
    sys.exit("FAIL: neither tectonic nor pdflatex found on PATH")

run = subprocess.run(cmd, capture_output=True, text=True, cwd=tex.parent)
pdf = out / tex.with_suffix(".pdf").name
if not pdf.exists():
    sys.exit(f"FAIL: compile error\n{run.stdout[-1500:]}\n{run.stderr[-500:]}")

reader = PdfReader(str(pdf))
pages = len(reader.pages)
lines = [
    ln.strip()
    for page in reader.pages
    for ln in page.extract_text().splitlines()
    if ln.strip()
]

print(f"pages: {pages}")
print(f"second-line lengths (target {MIN}-{MAX}):")
problems = 0
for i, line in enumerate(lines):
    if not line.startswith("•") or i + 1 >= len(lines):
        continue
    nxt = lines[i + 1]
    # A continuation line never starts a new bullet or a section.
    if nxt.startswith("•") or nxt in HEADERS:
        continue
    if not nxt.endswith("."):
        # Either a heading after the entry's last bullet, or a bullet that
        # spilled onto a third line. A heading is never followed by a line
        # that ends the sentence, so the third-line case is detectable.
        after = lines[i + 2] if i + 2 < len(lines) else ""
        if after and not after.startswith("•") and after.endswith("."):
            problems += 1
            print(f"   - | {line[:72]}  <-- 3+ LINES")
        continue
    n = len(nxt)
    flag = "  <-- SHORT" if n < MIN else "  <-- LONG" if n > MAX else ""
    problems += bool(flag)
    print(f"{n:4d} | {nxt[:72]}{flag}")

if pages != 1:
    sys.exit(f"FAIL: {pages} pages (must be 1)")
if problems:
    sys.exit(f"FAIL: {problems} second line(s) out of range")
print("OK")
