#!/usr/bin/env python3
"""Build the application packet for one role folder (automation plan step 3).

Usage:
    python3 scripts/packet.py "<role folder>" [--ats A --board B --job J]
                              [--track pm|swe] [--submit user|claude] [--force]

The role folder is a path under 1 Pending Submission/ (relative to the repo
root, relative to the stage folder, or absolute). The ATS target comes from
applications/apply-urls.json under the key "<Company>/<Role>", unless
--ats/--board/--job are given.

Writes into the role folder:
    packet.json  the contract shape (docs/automation-contract.md), state "drafted"
    packet.md    a table for you, the "Needs you" list, and the free-response questions

Read-only against the ATS: the schema comes from ats_schema.py (public GETs).
Nothing here clicks, fills, or submits a form.
"""

import argparse
import csv
import json
import re
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
ROOT = SCRIPTS.parent
if str(SCRIPTS) not in sys.path:
    sys.path.insert(0, str(SCRIPTS))

import ats_schema  # noqa: E402
import answers as answers_mod  # noqa: E402
import candidate  # noqa: E402

STAGE = ROOT / "1 Pending Submission"
TRACKER = ROOT / "applications" / "tracker.csv"
APPLY_URLS = ROOT / "applications" / "apply-urls.json"
ANSWERS_MD = ROOT / "answers.md"
RESUME_NAME = candidate.sent_name("Resume", "pdf")
RESUME_TEX = candidate.sent_name("Resume", "tex")
MASTERS = {t: candidate.master(t) for t in candidate.TRACKS}
STATES_BEYOND_DRAFTED = {"verified", "filled", "submitted"}
STATUS_ORDER = ["mapped", "file", "ask", "eligibility", "free_response", "skip"]
LONG_QUESTION = 80          # characters; longer text questions are free-response
OPTION_PREVIEW = 12         # options listed in a note before "+N more"
PASTE_ALTERNATIVES = {"resume_text", "cover_letter_text"}   # Greenhouse paste-as-text twins of file uploads

RESUME_RE = re.compile(r"\bresume\b|\bcv\b|curriculum vitae", re.I)
COVER_RE = re.compile(r"cover\s*letter", re.I)
ELIGIBILITY_RE = re.compile(
    r"authori[sz]ed to work|authori[sz]ation to work|work authori[sz]ation|"
    r"legally (already )?(authori[sz]ed|eligible|permitted)|right to work|eligib\w* to work|"
    r"sponsor|\bvisa\b|citizen|relocat|countries listed|country for which you are applying|"
    r"countr(y|ies) (in )?(which|listed|for which)|require .{0,40}(work|employment)|"
    r"willing to (work|commute)|on-?site|in[- ]office|in[- ]person|hybrid|office location|work location|"
    r"\b18 years|\b18\+|over 18|at least 18|age of 18|18 or older",
    re.I,
)
EEO_RE = re.compile(
    r"\bgender\b|\brace\b|racial|ethnic|veteran|military|armed forces|disabilit|transgender|"
    r"lgbt|sexual orientation|\beeo\b|self-?identif|demographic",
    re.I,
)
CONSENT_RE = re.compile(
    r"\bI (understand|agree|acknowledge|consent|certify|confirm)\b|\bconsent\b|acknowledg|\bterms\b|"
    r"privacy|\bagreement\b|check this box|sign up|background check|opt[- ]in|newsletter",
    re.I,
)
PROSE_CUE_RE = re.compile(r"\?|\b(describe|share|explain|tell us|walk us|why|what|how|example)\b", re.I)
CHOICE_TYPES = {"select", "combobox", "radio", "yesno"}
MULTI_TYPES = {"multicheck"}
TEXT_TYPES = {"text", "textarea", "email", "phone", "url", "number", "date", "location"}
SUBMIT_PERSONALLY_RE = re.compile(
    r"(must|needs? to|have to|required to|should) (be )?(submit|apply|complete)\w*( the (application|form))?"
    r"( yourself| personally| in person)|personally submit|submit (this|your|the) application (yourself|personally)",
    re.I,
)


class PacketError(RuntimeError):
    pass


# ---------------------------------------------------------------- folder and target

def resolve_folder(arg):
    for candidate in (Path(arg), ROOT / arg, STAGE / arg):
        if candidate.is_dir():
            return candidate.resolve()
    raise PacketError(f"role folder not found: {arg}")


def folder_rel(folder):
    try:
        return folder.relative_to(ROOT).as_posix()
    except ValueError:
        return folder.as_posix()


def apply_entry(key):
    if not APPLY_URLS.exists():
        return None
    return json.loads(APPLY_URLS.read_text(encoding="utf-8")).get(key)


def resolve_target(key, args):
    """Return (ats, board, job_id, apply_url or None)."""
    if args.ats or args.board or args.job:
        if not (args.ats and args.board and args.job):
            raise PacketError("--ats, --board and --job go together")
        entry = apply_entry(key)
        return args.ats, args.board, str(args.job), (entry or {}).get("apply_url")
    entry = apply_entry(key)
    if entry is None:
        raise PacketError(f"no applications/apply-urls.json entry for {key!r}; pass --ats --board --job")
    if entry.get("status") != "resolved":
        raise PacketError(f"apply-urls status for {key!r} is {entry.get('status')!r}; "
                          "pass --ats --board --job to override")
    return entry["ats"], entry["board"], str(entry["job_id"]), entry.get("apply_url")


def tracker_row(rel):
    if not TRACKER.exists():
        return None
    with TRACKER.open(newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if (row.get("posting_path") or "").startswith(rel + "/"):
                return row
    return None


def _lines(path):
    return {ln.strip() for ln in path.read_text(encoding="utf-8", errors="replace").splitlines()
            if len(ln.strip()) > 20}


def detect_track(folder, row):
    """pm or swe: tracker track column, then the tracker's resume_variant prefix, then the .tex against the masters."""
    if row and row.get("track") in ("pm", "swe"):
        return row["track"]
    variant = (row or {}).get("resume_variant") or ""
    for track in ("pm", "swe"):
        if variant.startswith(track + "-"):
            return track
    tex = folder / RESUME_TEX
    if tex.exists() and all(p.exists() for p in MASTERS.values()):
        lines = _lines(tex)
        if lines:
            scores = {t: len(lines & _lines(p)) / len(lines) for t, p in MASTERS.items()}
            best = max(scores, key=scores.get)
            others = [v for t, v in scores.items() if t != best]
            if scores[best] - max(others) >= 0.02:
                return best
    return None


def posting_text(folder):
    parts = []
    for md in sorted(folder.glob("*.md")):
        if md.name != "packet.md":
            parts.append(md.read_text(encoding="utf-8", errors="replace"))
    return "\n".join(parts)


def detect_submit(company, text):
    if company.strip().upper() == "ICF" or company.strip().upper().startswith("ICF "):
        return "user"
    if SUBMIT_PERSONALLY_RE.search(text or ""):
        return "user"
    return "claude"


def check_overwrite(packet_path, force):
    if not packet_path.exists() or force:
        return
    try:
        state = json.loads(packet_path.read_text(encoding="utf-8")).get("state")
    except (json.JSONDecodeError, OSError):
        state = None
    if state in STATES_BEYOND_DRAFTED:
        raise PacketError(f"{packet_path} is in state {state!r}; refusing to overwrite without --force")


# ---------------------------------------------------------------- field mapping

def _squash(text):
    return " ".join(str(text).split()).casefold()


def _option_for(value, options):
    want = _squash(value)
    for opt in options:
        if _squash(opt) == want:
            return opt
    return None


def _options_text(options):
    shown = " | ".join(options[:OPTION_PREVIEW])
    extra = len(options) - OPTION_PREVIEW
    return shown + (f" | (+{extra} more)" if extra > 0 else "")


def _value_for(ftype, options, raw):
    """The adapter value for an exact answer, or None when the answer does not fit the field."""
    if raw is None or _squash(raw) == "":
        return None
    if ftype in CHOICE_TYPES:
        if not options:
            return str(raw)
        return _option_for(raw, options)
    if ftype in MULTI_TYPES:
        parts = [p.strip() for p in str(raw).split(",") if p.strip()]
        if not parts:
            return None
        if not options:
            return None
        picked = [_option_for(p, options) for p in parts]
        return picked if all(picked) else None
    return str(raw)


def match_key(label, answers, match):
    """answers.md key for a label. match_label refuses labels over 12 words, so long Ashby-style
    labels are retried without their parentheticals, then as their first question sentence."""
    if not label:
        return None
    full = " ".join(label.split())
    no_paren = " ".join(re.sub(r"\([^)]*\)", " ", full).split())
    first = re.match(r"^(.*?[?.])(\s|$)", no_paren)
    candidates = [full, no_paren] + ([first.group(1)] if first else [])
    for candidate in dict.fromkeys(candidates):
        key = match(candidate, answers)
        if key is not None:
            return key
    return None


def _alias_hint(label, answers):
    """Longest answers.md alias found as a phrase anywhere in the label. Used only for notes, never for mapping."""
    norm = " " + " ".join(re.findall(r"[a-z0-9.+'-]+", label.lower())) + " "
    best, best_len = None, 0
    for key, entry in answers.items():
        for alias in entry.get("aliases", []):
            a = " " + " ".join(re.findall(r"[a-z0-9.+'-]+", alias.lower())) + " "
            if len(a) > best_len and a in norm:
                best, best_len = key, len(a)
    return best


def _answer_hint(label, answers, match):
    key = match_key(label, answers, match) or _alias_hint(label, answers)
    if not key:
        return "no answers.md entry; the candidate answers. Never auto-filled."
    entry = answers[key]
    return (f"answers.md {key} = {entry.get('value')!r} (confidence {entry.get('confidence')}); "
            "never auto-filled")


def classify(field, answers, match, resume_pdf):
    """Map one schema field to a packet field. Pure: no I/O.

    `match(label, answers)` returns an answers.md key or None (answers.match_label).
    Returns the field with answer_key, status, value, draft, cited_ids and note set.
    """
    label = " ".join((field.get("label") or "").split())
    fid = field.get("id") or ""
    ftype = field.get("type") or "text"
    options = list(field.get("options") or [])
    out = dict(field, answer_key=None, status="ask", value=None, draft=None, cited_ids=[], note="")

    def done(status, value=None, key=None, note=""):
        out.update(status=status, value=value, answer_key=key, note=note)
        if status != "free_response":
            out["draft"] = None
        return out

    text_hits = f"{label} {fid}"
    if ftype == "file":
        if COVER_RE.search(text_hits):
            return done("skip", note="cover letter: the packet does not send one")
        if RESUME_RE.search(text_hits):
            return done("file", value=resume_pdf, note="resume PDF, sent by file upload")
        return done("ask", note="file upload that is not the resume")
    if fid in PASTE_ALTERNATIVES:
        return done("skip", note="paste-as-text twin of a file upload; the file goes in instead")

    if label and ELIGIBILITY_RE.search(label):
        return done("eligibility", note=_answer_hint(label, answers, match))
    if EEO_RE.search(label) or fid.startswith("eeo["):
        if ftype == "textarea" and len(label) > LONG_QUESTION:
            return done("ask", note="EEO-adjacent free text: the candidate's choice")
        key = match_key(label, answers, match)
        entry = answers.get(key) if key else None
        if entry and entry.get("confidence") == "exact":
            value = _value_for(ftype, options, entry.get("value"))
            if value is not None:
                return done("mapped", value=value, key=key, note=f"answers.md {key}")
        return done("ask", key=key, note="EEO: the candidate's choice")
    if label and CONSENT_RE.search(label):
        return done("ask", note="consent or agreement: the candidate decides")
    if ftype == "checkbox":
        return done("ask", note="single checkbox: the candidate decides")

    key = match_key(label, answers, match)
    if key is not None:
        entry = answers[key]
        raw = entry.get("value")
        if entry.get("confidence") != "exact":
            return done("ask", key=key,
                        note=f"answers.md {key} = {raw!r} is confidence ask; the candidate fills in")
        value = _value_for(ftype, options, raw)
        if value is None:
            note = f"answers.md {key} = {raw!r} matches no option"
            if options:
                note += f"; options: {_options_text(options)}"
            return done("ask", key=key, note=note)
        return done("mapped", value=value, key=key, note=f"answers.md {key}")

    if ftype == "textarea" or (ftype == "text" and len(label) > LONG_QUESTION and PROSE_CUE_RE.search(label)):
        # An optional follow-up ("if you responded other...") or catch-all box is
        # left empty, so it doesn't hold up verification.
        if not field.get("required") and re.search(r"^if you (responded|answered|selected)|^additional information", label, re.I):
            return done("skip", note="optional follow-up/catch-all; left empty")
        return done("free_response", note="drafted in step 4 from catalog.md")

    note = "no answers.md match"
    near = _alias_hint(label, answers) if label else None
    if near:
        note += f"; nearest answers.md key {near} = {answers[near].get('value')!r} (confidence {answers[near].get('confidence')})"
    if options:
        note += f"; options: {_options_text(options)}"
    return done("ask", note=note)


def build_fields(schema_fields, answers, match, resume_pdf):
    return [classify(f, answers, match, resume_pdf) for f in schema_fields]


def count_statuses(fields):
    counts = {s: 0 for s in STATUS_ORDER}
    for f in fields:
        counts[f["status"]] = counts.get(f["status"], 0) + 1
    return counts


# ---------------------------------------------------------------- packet.md

def _cell(text):
    if text is None:
        return ""
    if isinstance(text, list):
        text = ", ".join(str(t) for t in text)
    return " ".join(str(text).split()).replace("|", "\\|")


def _value_cell(f):
    status = f["status"]
    if status in ("mapped", "file"):
        return _cell(f["value"])
    if status == "ask":
        return "**ASK**"
    if status == "eligibility":
        return "**ASK (eligibility)**"
    if status == "free_response":
        return "free-response (step 4)"
    return "—"


def render_md(packet, board, job_id, schema_notes):
    fields = packet["fields"]
    counts = count_statuses(fields)
    lines = [f"# Packet: {packet['company']} — {packet['role']}", ""]
    lines.append(f"- Track: {packet['track']} · ATS: {packet['ats']} (board `{board}`, job `{job_id}`) · "
                 f"schema: {packet['schema_source']} · state: {packet['state']} · submit: {packet['submit']}")
    lines.append(f"- Apply URL: {packet['apply_url']}")
    lines.append(f"- Resume: `{packet['resume_pdf']}`")
    lines.append("- Counts: " + ", ".join(f"{k} {counts[k]}" for k in STATUS_ORDER)
                 + f" (total {len(fields)})")
    lines.append("")
    if schema_notes:
        lines.append("## Schema notes")
        lines.append("")
        lines += [f"- {n}" for n in schema_notes]
        lines.append("")

    lines += ["## Fields", "", "| # | Label | Req | Status | Value / ASK | Note |",
              "| --- | --- | --- | --- | --- | --- |"]
    for i, f in enumerate(fields, 1):
        lines.append(f"| {i} | {_cell(f['label'])} | {'yes' if f['required'] else ''} | {f['status']} | "
                     f"{_value_cell(f)} | {_cell(f['note'])} |")
    lines.append("")

    needs = [f for f in fields if f["required"] and f["status"] in ("ask", "eligibility")]
    lines += ["## Needs you", ""]
    if needs:
        for f in needs:
            lines.append(f"- [{f['status']}] {_cell(f['label'])} — {_cell(f['note'])}")
    else:
        lines.append("None.")
    lines.append("")

    free = [f for f in fields if f["status"] == "free_response"]
    lines += ["## Free-response questions", ""]
    if free:
        for i, f in enumerate(free, 1):
            lines.append(f"{i}. {f['label']}")
    else:
        lines.append("None.")
    lines.append("")
    return "\n".join(lines)


# ---------------------------------------------------------------- orchestration

def build(folder_arg, args):
    folder = resolve_folder(folder_arg)
    rel = folder_rel(folder)
    company, role = folder.parent.name, folder.name
    key = f"{company}/{role}"
    packet_path = folder / "packet.json"
    check_overwrite(packet_path, args.force)

    ats, board, job_id, entry_url = resolve_target(key, args)
    schema = ats_schema.fetch_schema(ats, board, job_id)

    row = tracker_row(rel)
    track = args.track or detect_track(folder, row)
    if track not in ("pm", "swe"):
        raise PacketError("could not tell pm from swe; pass --track pm|swe")
    submit = args.submit or detect_submit(company, posting_text(folder))
    if submit not in ("user", "claude"):
        raise PacketError("--submit must be user or claude")

    resume_rel = f"{rel}/{RESUME_NAME}"
    if not (folder / RESUME_NAME).exists():
        print(f"warning: {folder / RESUME_NAME} is missing; the file field still points at it", file=sys.stderr)

    answers = answers_mod.load_answers(str(ANSWERS_MD))
    fields = build_fields(schema["fields"], answers, answers_mod.match_label, resume_rel)

    packet = {
        "company": company,
        "role": role,
        "role_folder": rel,
        "track": track,
        "ats": ats,
        "apply_url": entry_url or schema["apply_url"],
        "resume_pdf": resume_rel,
        "submit": submit,
        "state": "drafted",
        "schema_source": schema["schema_source"],
        "fields": fields,
        "verify": None,
        "fill": None,
    }
    md_path = folder / "packet.md"
    packet_path.write_text(json.dumps(packet, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    md_path.write_text(render_md(packet, board, job_id, schema.get("notes", [])), encoding="utf-8")
    return packet, packet_path, md_path, schema


def parse_args(argv):
    p = argparse.ArgumentParser(description="Build packet.json and packet.md for one role folder.")
    p.add_argument("folder", help='role folder, e.g. "1 Pending Submission/1Password/Product Management Intern, End User Experience"')
    p.add_argument("--ats", help="greenhouse | ashby | lever (overrides apply-urls.json)")
    p.add_argument("--board", help="ATS board slug")
    p.add_argument("--job", help="ATS job id")
    p.add_argument("--track", choices=["pm", "swe"], help="override track detection")
    p.add_argument("--submit", choices=["user", "claude"], help="override submit detection")
    p.add_argument("--force", action="store_true", help="overwrite a packet already past state drafted")
    return p.parse_args(argv)


def main(argv=None):
    args = parse_args(argv if argv is not None else sys.argv[1:])
    try:
        packet, packet_path, md_path, schema = build(args.folder, args)
    except (PacketError, ats_schema.SchemaError) as exc:
        print(f"packet: {exc}", file=sys.stderr)
        return 1
    counts = count_statuses(packet["fields"])
    print(f"wrote {packet_path}")
    print(f"wrote {md_path}")
    print("fields by status: " + ", ".join(f"{k} {counts[k]}" for k in STATUS_ORDER)
          + f" (total {len(packet['fields'])})")
    needs = [f for f in packet["fields"] if f["required"] and f["status"] in ("ask", "eligibility")]
    print(f"required ask/eligibility: {len(needs)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
