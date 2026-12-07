#!/usr/bin/env python3
"""Compare what an ATS's resume parser put in the form with the filed resume.

Usage: python3 scripts/parsed-diff.py <fill-dump.json> <Avery_Quinn_Resume.txt> [--packet packet.json]

Run by /fill Step 4 after the upload. Lever's parser has written into empty fields,
and only the dump shows it. packet.json is read from beside the dump unless --packet
says otherwise. Never edits anything and corrects nothing: any line below stops the
fill for your review.

  CHANGED  a field the packet filled reads back with a different value
  MISSING  a field the packet filled reads back empty
  ABSENT   a field the packet left alone holds a value the resume doesn't contain

Only text-like fields are compared. Exits 0 when clean, 1 on any finding.
"""
import json
import re
import sys
from pathlib import Path

TEXT_TYPES = {"text", "textarea", "email", "phone", "url", "location", "number"}


def norm(s):
    return re.sub(r"[^a-z0-9]+", " ", str(s).lower()).strip()


def digits(s):
    return re.sub(r"\D", "", str(s))


def in_resume(value, resume_norm, resume_digits):
    v = norm(value)
    if not v:
        return True
    if v in resume_norm:
        return True
    d = digits(value)
    if len(d) >= 7 and len(d) >= len(v.replace(" ", "")) - 2 and d[-10:] in resume_digits:
        return True
    words = v.split()
    return len(words) > 1 and all(w in resume_norm.split() for w in words)


def same(a, b):
    if norm(a) == norm(b):
        return True
    da, db = digits(a), digits(b)
    return len(da) >= 7 and da[-10:] == db[-10:]


def diff(dump, resume_text, packet):
    fields = dump.get("dump", dump) if isinstance(dump, dict) else dump
    resume_norm, resume_digits = norm(resume_text), digits(resume_text)
    planned = {}
    for f in (packet or {}).get("fields", []):
        if f.get("value") not in (None, ""):
            planned[f.get("id")] = f["value"]
    out = []
    for f in fields:
        if f.get("type") not in TEXT_TYPES:
            continue
        fid, label, value = f.get("id"), f.get("label", ""), f.get("value")
        value = "" if value is None else value
        if fid in planned:
            if not str(value).strip():
                out.append(f"MISSING {label} ({fid}): packet had {planned[fid]!r}, form is empty")
            elif not same(value, planned[fid]):
                out.append(f"CHANGED {label} ({fid}): packet {planned[fid]!r}, form {value!r}")
        elif str(value).strip() and not in_resume(value, resume_norm, resume_digits):
            out.append(f"ABSENT  {label} ({fid}): form has {value!r}, not on the resume")
    return out


def main(argv):
    args = [a for a in argv if not a.startswith("--")]
    if len(args) < 2 or (("--packet" in argv) and len(args) < 3):
        print(__doc__)
        return 2
    dump_path = Path(args[0])
    packet_path = Path(argv[argv.index("--packet") + 1]) if "--packet" in argv else dump_path.with_name("packet.json")
    packet = json.loads(packet_path.read_text()) if packet_path.exists() else None
    if packet is None:
        print(f"no packet at {packet_path}: comparing every field against the resume")
    found = diff(json.loads(dump_path.read_text()), Path(args[1]).read_text(), packet)
    for line in found:
        print(line)
    print(f"PARSED DIFF {'CLEAN' if not found else f'STOP: {len(found)} finding(s) for review'}")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
