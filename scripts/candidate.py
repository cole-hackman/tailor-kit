"""Candidate settings from config/candidate.json: name, file names, masters.

    sys.path.insert(0, "scripts"); import candidate
    candidate.master("pm")            # Path to the PM master .tex
    candidate.track("pm-acme-pm-intern")  # "pm" or "swe" from a variant slug
    candidate.sent_name("Resume", "pdf")  # "Avery_Quinn_Resume.pdf"
"""
import json
from pathlib import Path

R = Path(__file__).resolve().parent.parent
CONFIG = R / "config" / "candidate.json"
CFG = json.loads(CONFIG.read_text())
NAME = CFG["name"]
PREFIX = CFG["file_prefix"]
TRACKS = tuple(CFG["masters"])


def master(track):
    return R / CFG["masters"][track]


def masters():
    return [master(t) for t in TRACKS]


def track(slug):
    """A variant slug starts with its track: pm-... or swe-...; anything else is swe."""
    head = slug.split("-", 1)[0]
    return head if head in CFG["masters"] else "swe"


def sent_name(kind, ext):
    """File name a role folder ships: <prefix>_Resume.pdf, <prefix>_Cover_Letter.tex."""
    return f"{PREFIX}_{kind}.{ext}"
