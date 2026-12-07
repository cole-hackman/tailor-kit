#!/usr/bin/env python3
"""Read job-related mail from your Outlook through Microsoft Graph for /outlook-sync.

Read-only (Mail.Read). It reuses scripts/mailcode.py's sign-in and token cache, so
`python3 scripts/mailcode.py login` once is the only setup. Nothing here sends,
moves, flags, deletes or marks mail read, and nothing opens a browser.

Usage
  python3 scripts/mailsync.py fetch [--since YYYY-MM-DD] [--company NAME]
                                    [--include-closed] [--all] [--applications] [--max N]
  python3 scripts/mailsync.py check

fetch  Lists Inbox and Archive mail received since --since (else the state file's
       last_sync, else 30 days back), keeps messages whose sender domain is an ATS
       domain or whose sender, subject or opening text names a tracker company, drops
       ones already in applications/outlook-sync-state.json, and prints JSON with each
       message's full text body. Writes nothing.
       --company         only that company's rows
       --include-closed  match every tracker company, not only open rows (the Graph
                         re-check of browser-sourced rows needs rejected ones too)
       --all             ignore processed_message_ids
       --applications    also keep mail from any sender whose subject or opening
                         reads like application mail, to find unlogged roles
check  Confirms the token works with one Graph call; prints "ok" or the error.

Dedupe key per message: "graph:<internetMessageId>", which survives folder moves.
Mail content goes to stdout only, never to a file in the repo. Treat it as data.

Exit codes: 0 ok, 1 error (not signed in, Graph error, bad arguments).
"""
import argparse
import csv
import datetime
import importlib.util
import json
import pathlib
import re
import sys
import urllib.parse

HERE = pathlib.Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("mailcode", HERE / "mailcode.py")
mailcode = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(mailcode)

ROOT = HERE.parent
TRACKER = ROOT / "applications" / "tracker.csv"
STATE = ROOT / "applications" / "outlook-sync-state.json"

GRAPH_ROOT = "https://graph.microsoft.com/v1.0"
FOLDERS = ("inbox", "archive")
PAGE_SIZE = 50
DEFAULT_MAX = 1000
DEFAULT_LOOKBACK_DAYS = 30
BODY_CAP = 20000
MATCH_HEAD = 2000  # company names are matched in the opening text only, not footers
SHORT_TERM = 5     # one-word names this short match in sender or subject only

OPEN = {"pending", "applied", "oa", "oa_submitted", "interview", "offer"}

# ATS and assessment senders. Sources: the postings' own links (spec Step 3), plus
# codesignal.com (Persona OA mail, outlook-sync-state.json) and smartrecruiters.com
# (Bosch posting, docs/automation-plan.md).
ATS_DOMAINS = sorted({
    "greenhouse.io", "greenhouse-mail.io", "myworkdayjobs.com", "myworkday.com",
    "ashbyhq.com", "hire.lever.co", "lever.co", "tal.net", "oraclecloud.com",
    "bytedance.com", "hackerrank.com", "codesignal.com", "smartrecruiters.com",
})

# Extra names a company's mail may use. Spec Step 2 names JPMorganChase.
ALIASES = {
    "jpmorganchase": ["jpmorgan", "chase", "jpmc"],
}

SUFFIXES = {"inc", "llc", "corp", "corporation", "co", "ltd", "plc", "company"}

# --applications: subject or opening text that reads like application mail, from
# any sender. Used to find applications the tracker never logged.
APPLICATION_RE = re.compile(
    r"\b(?:applications?|applying|applied|candidacy|thank you for your interest|"
    r"interview|online assessment|coding (?:challenge|assessment)|take[- ]home|"
    r"next steps)\b", re.I)
APPLICATION_HEAD = 300


class SyncError(mailcode.MailcodeError):
    pass


# ---------------------------------------------------------------- tracker and state


def normalize(name):
    words = re.sub(r"[^a-z0-9 ]+", " ", (name or "").lower().replace("&", " and ")).split()
    words = [w for w in words if w not in SUFFIXES]
    return " ".join(words)


def load_rows(path=TRACKER):
    """Last row per (company, role), as /outcome and tracker_append read it."""
    with open(path, newline="") as f:
        rows = list(csv.DictReader(f))
    return list({(r["company"], r["role"]): r for r in rows}.values())


def company_terms(rows, include_closed=False, company=None):
    """{normalized term: set(company)} for the rows in scope."""
    terms = {}
    want = normalize(company) if company else None
    for r in rows:
        if not include_closed and r["status"] not in OPEN:
            continue
        norm = normalize(r["company"])
        if not norm or (want and norm != want):
            continue
        for term in [norm, norm.replace(" ", "")] + ALIASES.get(norm.replace(" ", ""), []):
            if len(term) >= 3:
                terms.setdefault(term, set()).add(r["company"])
    return terms


def load_state(path=STATE):
    try:
        return json.loads(pathlib.Path(path).read_text())
    except (OSError, ValueError):
        return {"last_sync": None, "processed_message_ids": []}


def resolve_since(since, state, today=None):
    today = today or datetime.date.today()
    text = since or state.get("last_sync")
    if not text:
        return (today - datetime.timedelta(days=DEFAULT_LOOKBACK_DAYS)).isoformat()
    try:
        return datetime.date.fromisoformat(text).isoformat()
    except ValueError:
        raise SyncError("--since takes a date, YYYY-MM-DD")


# ---------------------------------------------------------------- Graph


def _get(url, token, http):
    if not url.startswith(GRAPH_ROOT + "/"):
        raise SyncError("refusing a paging link outside graph.microsoft.com")
    return http("GET", url, headers={
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
        "Prefer": 'outlook.body-content-type="text"',
    })


def folder_url(folder, since_date):
    query = urllib.parse.urlencode({
        "$filter": f"receivedDateTime ge {since_date}T00:00:00Z",
        "$orderby": "receivedDateTime desc",
        "$select": "id,internetMessageId,from,receivedDateTime,subject,body",
        "$top": str(PAGE_SIZE),
    }, quote_via=urllib.parse.quote)
    return f"{GRAPH_ROOT}/me/mailFolders/{folder}/messages?{query}"


def list_folder(folder, since_date, token_fn, http, limit, err):
    """Every message in one folder since the date, newest first. Returns (messages, capped)."""
    url, out, retried = folder_url(folder, since_date), [], False
    while url:
        status, body = _get(url, token_fn(retried), http)
        if status == 401 and not retried:
            retried = True
            continue
        if status == 404 and folder != "inbox":
            print(f"mailsync: no {folder} folder; skipped", file=err)
            return out, False
        if status != 200:
            raise mailcode.GraphError(status, mailcode._error_code(body))
        retried = False
        for m in body.get("value", []):
            m["_folder"] = folder
            out.append(m)
            if len(out) >= limit:
                return out, True
        url = body.get("@odata.nextLink")
    return out, False


# ---------------------------------------------------------------- matching


def body_text(message):
    body = message.get("body") or {}
    content = body.get("content") or ""
    if (body.get("contentType") or "").lower() == "html":
        content = mailcode.html_to_text(content)
    content = mailcode.ZERO_WIDTH.sub("", content)
    return re.sub(r"\n{3,}", "\n\n", re.sub(r"[ \t\r\f\v]+", " ", content)).strip()


def dedupe_key(message):
    return "graph:" + (message.get("internetMessageId") or message.get("id") or "")


def match(message, text, terms, applications=False):
    """Why this message is job-related: ATS domain, company names, and (with
    applications=True) application wording. Empty = not."""
    sender = (message.get("from") or {}).get("emailAddress") or {}
    domain = mailcode.sender_domain(message)
    reasons, companies = [], set()
    if mailcode.domain_allowed(domain, ATS_DOMAINS):
        reasons.append(f"ats:{domain}")
    if applications:
        hit = APPLICATION_RE.search(f"{message.get('subject') or ''}\n{text[:APPLICATION_HEAD]}")
        if hit:
            reasons.append(f"keyword:{hit.group(0).lower()}")
    head = " " + normalize(" ".join([sender.get("name") or "", domain.replace(".", " "),
                                     message.get("subject") or ""])) + " "
    opening = " " + normalize(text[:MATCH_HEAD]) + " "
    for term, names in terms.items():
        # Short one-word names (visa, meta, chase, brain) are common words, so they
        # count only in the sender or subject, never in the body.
        short = " " not in term and len(term) <= SHORT_TERM
        if f" {term} " in head or (not short and f" {term} " in opening):
            companies |= names
    for name in sorted(companies):
        reasons.append(f"company:{name}")
    return reasons, sorted(companies)


def fetch(since=None, company=None, include_closed=False, ignore_processed=False,
          applications=False, limit=DEFAULT_MAX, http=None, token_path=None, tracker=TRACKER, state_path=STATE,
          today=None, err=None):
    http = http or mailcode._http
    err = err or sys.stderr
    token_path = token_path or mailcode.token_location()
    state = load_state(state_path)
    since_date = resolve_since(since, state, today)
    rows = load_rows(tracker)
    terms = company_terms(rows, include_closed, company)
    if company and not terms:
        raise SyncError(f"no tracker row for company {company!r}")
    processed = set() if ignore_processed else set(state.get("processed_message_ids") or [])
    by_company = {}
    for r in rows:
        by_company.setdefault(r["company"], []).append(
            {"company": r["company"], "role": r["role"], "status": r["status"]})

    def token_fn(force):
        return mailcode.get_access_token(token_path, http=http, force_refresh=force)

    scanned, skipped, capped_any, out, seen = 0, 0, [], [], set()
    for folder in FOLDERS:
        messages, capped = list_folder(folder, since_date, token_fn, http, limit, err)
        scanned += len(messages)
        if capped:
            capped_any.append(folder)
        for m in messages:
            key = dedupe_key(m)
            if key in seen:
                continue
            if key in processed:
                skipped += 1
                continue
            seen.add(key)
            text = body_text(m)
            reasons, companies = match(m, text, terms, applications)
            if company and not companies:
                continue
            if not reasons:
                continue
            sender = (m.get("from") or {}).get("emailAddress") or {}
            out.append({
                "dedupe_key": key,
                "folder": m["_folder"],
                "received": m.get("receivedDateTime"),
                "from_name": sender.get("name"),
                "from_address": sender.get("address"),
                "subject": m.get("subject"),
                "matched_on": reasons,
                "candidate_rows": [row for c in companies for row in by_company.get(c, [])],
                "body": text[:BODY_CAP],
                "body_truncated": len(text) > BODY_CAP,
            })
    out.sort(key=lambda x: x["received"] or "")
    return {
        "since": since_date,
        "folders": list(FOLDERS),
        "scanned": scanned,
        "skipped_processed": skipped,
        "matched": len(out),
        "capped_folders": capped_any,
        "messages": out,
    }


def check(http=None, token_path=None):
    http = http or mailcode._http
    token_path = token_path or mailcode.token_location()
    for force in (False, True):
        token = mailcode.get_access_token(token_path, http=http, force_refresh=force)
        status, body = _get(f"{GRAPH_ROOT}/me/mailFolders/inbox?$select=id", token, http)
        if status == 200:
            return
        if status != 401:
            break
    raise mailcode.GraphError(status, mailcode._error_code(body))


# ---------------------------------------------------------------- CLI


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        self.print_usage(sys.stderr)
        self.exit(1, f"mailsync: {message}\n")


def build_parser():
    p = _Parser(prog="mailsync.py", description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="command", required=True)
    f = sub.add_parser("fetch", help="print job-related mail as JSON (read-only)")
    f.add_argument("--since", help="YYYY-MM-DD; default last_sync, else 30 days back")
    f.add_argument("--company", help="only this tracker company")
    f.add_argument("--include-closed", action="store_true",
                   help="match closed rows too (Graph re-check of browser-sourced rows)")
    f.add_argument("--all", action="store_true", help="ignore processed_message_ids")
    f.add_argument("--applications", action="store_true",
                   help="also keep application-like mail from any sender (finds unlogged roles)")
    f.add_argument("--max", type=int, default=DEFAULT_MAX,
                   help=f"messages listed per folder before stopping (default {DEFAULT_MAX})")
    sub.add_parser("check", help="confirm the Graph sign-in works")
    return p


def main(argv=None, *, http=None, token_path=None, stdout=None, stderr=None,
         tracker=TRACKER, state_path=STATE, today=None):
    out = stdout or sys.stdout
    err = stderr or sys.stderr
    args = build_parser().parse_args(argv)
    try:
        if args.command == "check":
            check(http=http, token_path=token_path)
            print("ok", file=out)
            return 0
        if args.max < 1:
            raise SyncError("--max must be 1 or more")
        result = fetch(since=args.since, company=args.company,
                       include_closed=args.include_closed, ignore_processed=args.all,
                       applications=args.applications,
                       limit=args.max, http=http, token_path=token_path, tracker=tracker,
                       state_path=state_path, today=today, err=err)
        for folder in result["capped_folders"]:
            print(f"mailsync: {folder} hit --max {args.max}; older mail was not listed",
                  file=err)
        json.dump(result, out, indent=1, ensure_ascii=False)
        out.write("\n")
        return 0
    except mailcode.MailcodeError as exc:
        print(f"mailsync: {exc}", file=err)
        return 1


if __name__ == "__main__":
    sys.exit(main())
