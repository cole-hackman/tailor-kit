#!/usr/bin/env python3
"""Build the Simplify autofill profile for one track from the current master.

Usage: python3 scripts/simplify-profile.py swe|pm

Writes apply/simplify/simplify_profile_<track>.txt and the master's plain text
beside it. The profile is the CONTACT block (config/candidate.json), the master's
text from tex2txt.py (so it can never drift from the master), and, after the
master's Experience entries, any extra roles a form can hold that the master
omits: config/candidate.json "simplify_bench"[track], a list of
{"title", "company", "location", "dates", "ids": [catalog IDs]}. Every bench
bullet is read from resumes/catalog.md by its ID, never typed here.
Side effect: recompiles the master's PDF next to the .tex.
"""
import re, subprocess, sys, tempfile
from pathlib import Path

R = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(R / "scripts"))
import candidate  # noqa: E402

track = sys.argv[1]
master = candidate.master(track)
pdf = master.with_suffix(".pdf")
subprocess.run(["tectonic", "-o", str(master.parent), str(master)], check=True, capture_output=True)
tmp = Path(tempfile.mkdtemp()) / "m.txt"
r = subprocess.run(["python3", str(R / "scripts/tex2txt.py"), str(master), str(tmp), str(pdf)], capture_output=True, text=True)
if r.returncode:
    sys.exit("tex2txt failed:\n" + r.stdout + r.stderr)
body = tmp.read_text()
(R / "apply/simplify").mkdir(parents=True, exist_ok=True)
root_txt = R / "apply/simplify" / master.with_suffix(".txt").name
root_txt.write_text(body)

cat = (R / "resumes/catalog.md").read_text()
def bullet(bid):
    m = re.search(r"^\s*- " + re.escape(bid) + r" `(.*?)`", cat, re.M)
    if not m:
        sys.exit(f"catalog has no bullet {bid}")
    t = m.group(1)
    for a, b in [("\\%", "%"), ("\\$", "$"), ("\\&", "&"), ("---", " - "), ("--", "–"), ("``", "\u201c"), ("''", "\u201d")]:
        t = t.replace(a, b)
    return re.sub(r"\\texttt\{([^}]*)\}", r"\1", t)

def entry(title, company, location, dates, ids):
    return (f"Title: {title}\nCompany: {company}\nLocation: {location}\nDates: {dates}\nDescription:\n"
            + "".join(f"\u2022 {bullet(i)}\n" for i in ids) + "\n")

bench = "".join(entry(e["title"], e["company"], e["location"], e["dates"], e["ids"])
                for e in candidate.CFG.get("simplify_bench", {}).get(track, []))

c = candidate.CFG["contact"]
contact = (f"CONTACT\n\nName: {candidate.NAME}\nLocation: {c.get('location', '')}\nPhone: {c.get('phone', '')}\n"
           f"Email: {c.get('email', '')}\nWebsite: {c.get('website', '')}\nLinkedIn: {c.get('linkedin', '')}\n"
           f"GitHub: {c.get('github', '')}\n\n")
head, proj = body.split("\nPROJECTS\n", 1)
out = contact + head.rstrip("\n") + "\n\n" + bench + "PROJECTS\n" + proj
dest = R / "apply/simplify" / f"simplify_profile_{track}.txt"
dest.write_text(out)
print(f"wrote {dest.relative_to(R)} ({out.count(chr(8226))} bullets) and {root_txt.name}")
