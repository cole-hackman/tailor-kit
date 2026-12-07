#!/usr/bin/env python3
"""Pull new internship postings from GitHub board READMEs into jobs/inbox/.

Each board README carries a table of Company | Role | Location | Application
| Date Posted (or Age). Both table styles in use are parsed: markdown pipe
tables and the HTML <table> the SimplifyJobs boards now publish. A row whose
company cell is "↳" inherits the company from the row above; a row marked 🔒
is closed and skipped. Every new posting becomes
jobs/inbox/<company>-<role-slug>.md with YAML frontmatter, and its url is
recorded in jobs/seen.json so later runs skip it.

Usage:
  python3 scripts/sync-boards.py                        # boards in BOARDS
  python3 scripts/sync-boards.py --board <README url>   # repeatable
  python3 scripts/sync-boards.py --readme <file>        # offline, repeatable
Stdlib only.
"""
import argparse
import datetime
import html
import json
import pathlib
import re
import ssl
import sys
import urllib.error
import urllib.request

SYSTEM_CA = "/etc/ssl/cert.pem"  # macOS system CA bundle

# Internship board README URLs. SimplifyJobs publishes HTML tables (Company /
# Role / Location / Application / Age) with a Product Management section;
# Summer2026-Internships redirects here. vanshb03/Summer2027-Internships is
# held back until seen.json dedupes on the URL with utm_* stripped.
BOARDS: list[str] = ["https://github.com/SimplifyJobs/Summer2027-Internships"]

ROOT = pathlib.Path(__file__).resolve().parent.parent
PM_TITLE = re.compile(r"\bproduct\s+manag|\bAPM\b|\bproduct\s+owner\b", re.I)
AGE = re.compile(r"^\d+\s*(d|w|mo|y)$")
COLUMNS = {
    "company": ("company",),
    "role": ("role", "position", "title"),
    "location": ("location",),
    "url": ("application", "apply", "link"),
    "date_posted": ("date posted", "date", "age", "posted"),
}


def raw_url(url: str) -> str:
    m = re.fullmatch(r"https://github\.com/([^/]+/[^/]+?)/?", url)
    return f"https://raw.githubusercontent.com/{m.group(1)}/HEAD/README.md" if m else url


def fetch(url: str) -> str:
    req = urllib.request.Request(raw_url(url), headers={"User-Agent": "sync-boards"})
    try:
        with urllib.request.urlopen(req, timeout=20) as res:
            return res.read().decode("utf-8")
    except urllib.error.URLError as e:
        # A python.org build without "Install Certificates.command" has no CA bundle;
        # retry with the macOS system bundle before giving up.
        if not isinstance(e.reason, ssl.SSLCertVerificationError) or not pathlib.Path(SYSTEM_CA).exists():
            raise
        ctx = ssl.create_default_context(cafile=SYSTEM_CA)
        with urllib.request.urlopen(req, timeout=20, context=ctx) as res:
            return res.read().decode("utf-8")


def text(cell: str) -> str:
    cell = re.sub(r"<summary>.*?</summary>", "", cell, flags=re.S)
    cell = re.sub(r"</?br\s*/?>", "; ", cell, flags=re.I)
    cell = re.sub(r"<[^>]+>", " ", cell)
    cell = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", cell)
    cell = html.unescape(cell).replace("**", "")
    return re.sub(r"\s+", " ", cell).strip(" ;")


def link(cell: str) -> str:
    m = re.search(r'href="([^"]+)"', cell) or re.search(r"\]\((https?://[^)\s]+)\)", cell)
    return html.unescape(m.group(1)) if m else ""


def column_map(headers: list[str]) -> dict[str, int]:
    found = {}
    for i, h in enumerate(headers):
        h = text(h).lower()
        for key, names in COLUMNS.items():
            if key not in found and any(h.startswith(n) for n in names):
                found[key] = i
    return found


def tables(readme: str):
    """Yield (headers, rows) per table; every row is a list of raw cell strings."""
    for tbl in re.findall(r"<table.*?</table>", readme, flags=re.S | re.I):
        headers = re.findall(r"<th[^>]*>(.*?)</th>", tbl, flags=re.S | re.I)
        body = re.split(r"<tbody[^>]*>", tbl, flags=re.I)[-1]
        rows = [
            [re.sub(r"</td>\s*$", "", c.strip(), flags=re.I) for c in re.split(r"<td[^>]*>", tr, flags=re.I)[1:]]
            for tr in re.findall(r"<tr[^>]*>(.*?)</tr>", body, flags=re.S | re.I)
        ]
        yield headers, rows
    lines = readme.splitlines()
    for i, line in enumerate(lines[:-1]):
        if line.lstrip().startswith("|") and re.fullmatch(r"\s*\|[\s:|-]+\|?\s*", lines[i + 1]):
            rows = []
            for row in lines[i + 2:]:
                if not row.lstrip().startswith("|"):
                    break
                rows.append([c.strip() for c in row.strip().strip("|").split("|")])
            yield [c.strip() for c in line.strip().strip("|").split("|")], rows


def parse(readme: str, source: str, today: str) -> tuple[list[dict], int]:
    """Return (open postings, count of closed rows skipped)."""
    postings, closed = [], 0
    for headers, rows in tables(readme):
        cols = column_map(headers)
        if not {"company", "role", "url"} <= cols.keys():
            continue
        company = ""
        for cells in rows:
            if len(cells) <= max(cols.values()):
                continue
            name = text(cells[cols["company"]])
            if name != "↳":
                company = name
            if any("🔒" in c for c in cells):
                closed += 1
                continue
            url = link(cells[cols["url"]])
            if not url or not company:
                continue
            role = text(cells[cols["role"]])
            posted = text(cells[cols["date_posted"]]) if "date_posted" in cols else ""
            if AGE.match(posted):
                posted = f"{posted} before {today}"
            postings.append({
                "company": company,
                "role": role,
                "location": text(cells[cols["location"]]) if "location" in cols else "",
                "url": url,
                "date_posted": posted,
                "track": "pm" if PM_TITLE.search(role) else "swe",
                "source": source,
                "status": "new",
            })
    return postings, closed


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")[:60].strip("-") or "untitled"


def write_posting(inbox: pathlib.Path, p: dict) -> pathlib.Path:
    base = f"{slug(p['company'])}-{slug(p['role'])}"
    path, n = inbox / f"{base}.md", 2
    while path.exists():
        path, n = inbox / f"{base}-{n}.md", n + 1
    front = "\n".join(f"{k}: {json.dumps(v, ensure_ascii=False)}" for k, v in p.items())
    path.write_text(
        f"---\n{front}\n---\n\n# {p['company']} — {p['role']}\n\nApply: {p['url']}\n\n"
        "Board metadata only. Paste the posting text below before running /rank.\n"
    )
    return path


def sync(readmes: list[tuple[str, str]], jobs_dir: pathlib.Path, today: str) -> dict:
    seen_path = jobs_dir / "seen.json"
    seen = json.loads(seen_path.read_text()) if seen_path.exists() else {}
    inbox = jobs_dir / "inbox"
    inbox.mkdir(parents=True, exist_ok=True)
    summary = {"parsed": 0, "closed": 0, "already_seen": 0, "new": {"swe": 0, "pm": 0}, "files": []}
    for source, readme in readmes:
        postings, closed = parse(readme, source, today)
        summary["parsed"] += len(postings)
        summary["closed"] += closed
        for p in postings:
            if p["url"] in seen:
                summary["already_seen"] += 1
                continue
            path = write_posting(inbox, p)
            seen[p["url"]] = {"company": p["company"], "role": p["role"], "first_seen": today,
                              "file": str(path.relative_to(jobs_dir.parent))}
            summary["new"][p["track"]] += 1
            summary["files"].append(str(path.relative_to(jobs_dir.parent)))
    seen_path.write_text(json.dumps(seen, indent=2, ensure_ascii=False) + "\n")
    return summary


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--board", action="append", default=[], help="board README URL (repeatable)")
    ap.add_argument("--readme", action="append", default=[], help="local README file (repeatable)")
    ap.add_argument("--jobs-dir", default=str(ROOT / "jobs"))
    ap.add_argument("--today", default=datetime.date.today().isoformat())
    args = ap.parse_args()

    boards = args.board or ([] if args.readme else BOARDS)
    if not boards and not args.readme:
        sys.exit("BLOCKED: no board URLs. Add README URLs to BOARDS in scripts/sync-boards.py "
                 "or pass --board <url>.")
    readmes, errors = [], []
    for url in boards:
        try:
            readmes.append((url, fetch(url)))
        except Exception as e:  # one dead board should not sink the rest
            errors.append(f"{url}: {e}")
    readmes += [(str(pathlib.Path(f).resolve()), pathlib.Path(f).read_text()) for f in args.readme]

    summary = sync(readmes, pathlib.Path(args.jobs_dir), args.today)
    summary["errors"] = errors
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    if errors and not readmes:
        sys.exit(1)


if __name__ == "__main__":
    main()
