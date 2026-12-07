#!/usr/bin/env python3
"""Independent audit of one tailored variant and its filed copies.

Usage: python3 scripts/audit.py <slug> "<role folder>" "<Company>" "<Role>"
  e.g. python3 scripts/audit.py swe-example-co-software-engineer-intern \
         "1 Pending Submission/Example Co/Software Engineer Intern" "Example Co" "Software Engineer Intern"

Checks: check-resume.py passes; the GPA matches the master's; the role folder holds the PDF, .tex, .txt and
posting .md; its .tex is identical to resumes/tailored/<slug>.tex; the filed
PDF is 1 page, identical to resumes/tailored/<slug>.pdf, and matches a fresh compile of the .tex; the .txt
matches a fresh tex2txt.py conversion; every number and Skills item exists in a
master or in catalog.md; every heading date reads "Mon. YYYY -- Mon. YYYY" or
"Mon. YYYY -- Present"; the preamble and macros match the variant's own master
(pm-* slugs: the PM master; anything else: the SWE master; paths in
config/candidate.json); every employer keeps its master's title. Prints
NEW WORDS for changed bullets whose vocabulary appears in neither master nor the
catalog, for a human to review. Prints "AUDIT PASS" (exit 0) or "AUDIT FAIL" (exit 1).
"""
import filecmp
import re
import subprocess
import sys
import tempfile
from pathlib import Path

from pypdf import PdfReader

R = Path(__file__).resolve().parent.parent
S = Path(__file__).resolve().parent
sys.path.insert(0, str(S))
import candidate  # noqa: E402

slug, folder, company, role = sys.argv[1:5]
folder = Path(folder)
tex = R / "resumes/tailored" / f"{slug}.tex"
pdf_local = R / "resumes/tailored" / f"{slug}.pdf"
pdf = folder / candidate.sent_name("Resume", "pdf")  # the file that gets sent
txt = folder / candidate.sent_name("Resume", "txt")
tex_copy = folder / candidate.sent_name("Resume", "tex")
own = candidate.master(candidate.track(slug))
fails = []

for p in (tex, pdf_local, pdf, txt, tex_copy):
    if not p.exists():
        fails.append(f"missing: {p}")
if fails:
    print("\n".join(fails))
    sys.exit(1)

chk = subprocess.run(["python3", "scripts/check-resume.py", str(tex)], cwd=R, capture_output=True, text=True)
print(chk.stdout.strip())
if chk.returncode:
    fails.append("check-resume FAIL: " + chk.stderr.strip())

pages = len(PdfReader(str(pdf)).pages)
print(f"shipped PDF pages: {pages}")
if pages != 1:
    fails.append(f"shipped PDF has {pages} pages")
if not filecmp.cmp(pdf, pdf_local, shallow=False):
    fails.append("shipped PDF differs from resumes/tailored PDF")
if not filecmp.cmp(tex_copy, tex, shallow=False):
    fails.append("role-folder .tex differs from resumes/tailored .tex (edit the canonical one, then recopy)")
if not list(folder.glob("*.md")):
    fails.append("no posting .md in the role folder")

# Shipped PDF text must equal a fresh compile of the .tex (catches a stale PDF).
out = Path(tempfile.mkdtemp())
subprocess.run(["tectonic", "-o", str(out), str(tex)], cwd=tex.parent, capture_output=True)
fresh = "".join(p.extract_text() for p in PdfReader(str(out / f"{slug}.pdf")).pages)
shipped = "".join(p.extract_text() for p in PdfReader(str(pdf)).pages)
if fresh != shipped:
    fails.append("shipped PDF text != fresh compile of .tex (stale PDF?)")

regen = out / "regen.txt"
r = subprocess.run(["python3", str(S / "tex2txt.py"), str(tex), str(regen), str(pdf)], capture_output=True, text=True)
print("tex2txt:", r.stdout.strip() or r.stderr.strip())
if r.returncode or regen.read_text() != txt.read_text():
    fails.append(".txt does not match a fresh conversion of the .tex / PDF")

# Number audit: every number in the variant must exist in a current master.
def body(p):
    s = p.read_text()
    s = "\n".join(re.sub(r"(?<!\\)%.*", "", ln) for ln in s.splitlines())
    return s.split("\\begin{document}", 1)[1]

masters = "".join(body(m) for m in candidate.masters())
catalog = (R / "resumes/catalog.md").read_text()
nums = set(re.findall(r"\d[\d,.]*\d|\d", body(tex)))
known = set(re.findall(r"\d[\d,.]*\d|\d", masters + catalog))
new = sorted(n for n in nums if n not in known)
if new:
    fails.append(f"numbers in neither a master nor catalog.md: {new}")

# Watchlist scan (catalog §1d-style bounds and verb inflation) on lines that differ from the master.
# The pattern lives in config/candidate.json "audit_watchlist".
pm_lines = set(own.read_text().splitlines())
changed = [ln for ln in tex.read_text().splitlines() if ln not in pm_lines]
bad = re.compile(candidate.CFG.get("audit_watchlist", r"production|deployed|launched|revenue"), re.I)
for ln in changed:
    if bad.search(ln):
        print(f"  REVIEW (changed line hits watchlist): {ln.strip()[:160]}")

# Preamble/macro integrity: everything before \begin{document} must match the master except the two guards.
pre_m = own.read_text().split("\\begin{document}")[0]
if tex.read_text().split("\\begin{document}")[0] != pre_m:
    fails.append(f"preamble/macros differ from {own.name}")

# GPA: a variant always carries its master's GPA (catalog §2 is the source).
gpa = lambda src: re.findall(r"GPA: (\d\.\d+)", src)
if gpa(tex.read_text()) != gpa(own.read_text()) or len(gpa(own.read_text())) != 1:
    fails.append(f"GPA {gpa(tex.read_text())} differs from {own.name} {gpa(own.read_text())}")

# Heading dates: every \resumeSubheading / \resumeProjectHeading date must read
# "Mon. YYYY -- Mon. YYYY" or "Mon. YYYY -- Present", the masters' convention
# (abbreviated months carry a period; May does not). Reuses tex2txt's parser,
# whose clean() turns "--" into an en dash.
sys.path.insert(0, str(S))
import tex2txt  # noqa: E402

MON = r"(?:Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\.|May"
DATE = re.compile(rf"^(?:{MON}) \d{{4}} – (?:(?:{MON}) \d{{4}}|Present)$")
tbody = tex2txt.strip_comments(tex.read_text()).split("\\begin{document}", 1)[1]
for name, blk in tex2txt.sections(tbody).items():
    macro, n = ("\\resumeProjectHeading", 2) if name == "Projects" else ("\\resumeSubheading", 4)
    for args, _ in tex2txt.entries(blk, macro, n):
        d = args[3] if name == "Education" else args[1]  # Education puts dates in the 4th slot
        if not DATE.match(d):
            fails.append(f"heading date '{d}' under '{args[0][:40]}' is not 'Mon. YYYY -- Mon. YYYY' or 'Mon. YYYY -- Present'")

# Titles: a job title is a fact (the offer letter's), so every employer the
# variant shares with its master carries the master's title, never a posting's.
def titles(src):
    return {m.group(2).strip(): m.group(1).strip() for m in re.finditer(
        r"\\resumeSubheading\s*\{([^}]*)\}\{[^}]*\}\s*\{([^}]*)\}", src)}

mine, theirs = titles(tex.read_text()), titles(own.read_text())
for org, title in mine.items():
    if org in theirs and title != theirs[org]:
        fails.append(f"{org} title '{title}' differs from {own.name} '{theirs[org]}'")

# Skills: every item must exist in the master's Skills block or in catalog.md.
def skill_items(src):
    blk = re.split(r"\\section\{(?:Technical )?Skills\}", src, maxsplit=1)[1].split("\\end{itemize}", 1)[0]
    out = set()
    for m in re.finditer(r"\\textbf\{[^}]*\}\s*\{:\s*((?:[^{}]|\{[^{}]*\})*)\}", blk):
        out |= {s.strip().lower() for s in re.split(r",(?![^(]*\))", m.group(1)) if s.strip()}
    return out

extra = skill_items(tex.read_text()) - skill_items(own.read_text())
extra = {x for x in extra if x not in catalog.lower()}
if extra:
    fails.append(f"skills in neither {own.name} nor catalog.md: {sorted(extra)}")

# Vocabulary: words in changed \resumeItem lines found in neither master nor catalog.md.
vocab = set(re.findall(r"[a-z][a-z'-]+", (masters + catalog).lower()))
for ln in changed:
    if "\\resumeItem" in ln:
        novel = sorted(set(re.findall(r"[a-z][a-z'-]+", ln.lower())) - vocab)
        if novel:
            print(f"  NEW WORDS {novel}: {ln.strip()[12:140]}")

print(f"changed lines vs {own.name}: {len(changed)}")
print("AUDIT", "FAIL:\n  " + "\n  ".join(fails) if fails else "PASS")
sys.exit(1 if fails else 0)
