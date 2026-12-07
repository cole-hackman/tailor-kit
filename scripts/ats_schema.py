#!/usr/bin/env python3
"""Fetch a posting's application-form schema without a browser.

Usage:
    python3 scripts/ats_schema.py <greenhouse|ashby|lever> <board> <job_id>

Prints JSON:
    {"ats", "board", "job_id", "title", "apply_url", "schema_source",
     "notes": [...], "fields": [{"id", "label", "type", "required", "options", "value": null}]}

Field types follow docs/automation-contract.md:
    text textarea email phone url number select combobox yesno radio
    checkbox multicheck date file location

Field ids are the ATS's own names: Greenhouse `name`, Ashby `path`
(equal to the DOM element id), Lever input `name`.

Only public GET/POST endpoints are used. Nothing here touches a form's
submit control; no browser is started.
"""

import html.parser
import json
import os
import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request

USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_0) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
)
TIMEOUT = 30
ASHBY_GRAPHQL_URL = "https://jobs.ashbyhq.com/api/non-user-graphql?op=ApiJobPosting"
ASHBY_QUERY = (
    "query ApiJobPosting($organizationHostedJobsPageName: String!, $jobPostingId: String!) "
    "{ jobPosting(organizationHostedJobsPageName: $organizationHostedJobsPageName, "
    "jobPostingId: $jobPostingId) { id title applicationForm { sections { title "
    "fieldEntries { ... on FormFieldEntry { id field isRequired descriptionHtml } } } } } }"
)

GREENHOUSE_TYPES = {
    "input_text": "text",
    "textarea": "textarea",
    "input_file": "file",
    "multi_value_single_select": "combobox",
    "multi_value_multi_select": "multicheck",
    "checkbox": "checkbox",
    "input_date": "date",
}

ASHBY_TYPES = {
    "String": "text",
    "Email": "email",
    "Phone": "phone",
    "LongText": "textarea",
    "File": "file",
    "ValueSelect": "combobox",
    "MultiValueSelect": "multicheck",
    "Boolean": "yesno",
    "Date": "date",
    "Location": "location",
    "SocialLink": "url",
    "Url": "url",
    "URL": "url",
    "Number": "number",
}

LEVER_TYPES = {
    "text": "text",
    "textarea": "textarea",
    "multiline": "textarea",
    "dropdown": "select",
    "multiple-choice": "radio",
    "multiple-select": "multicheck",
    "file": "file",
    "date": "date",
    "email": "email",
    "phone": "phone",
    "url": "url",
    "number": "number",
}

LEVER_STANDARD = {
    # name attr: (label, type, required). Lever marks name, email and resume required.
    "name": ("Full name", "text", True),
    "email": ("Email", "email", True),
    "phone": ("Phone", "phone", False),
    "location": ("Current location", "location", False),
    "org": ("Current company", "text", False),
    "comments": ("Additional information", "textarea", False),
    "resume": ("Resume", "file", True),
}

LEVER_EEO_LABELS = {
    "eeo[gender]": "Gender",
    "eeo[race]": "Race/ethnicity",
    "eeo[veteran]": "Veteran status",
    "eeo[disability]": "Disability status",
    "eeo[disabilitySignature]": "Disability signature",
    "eeo[disabilitySignatureDate]": "Disability signature date",
}

CARD_RE = re.compile(r"^cards\[([^\]]+)\]\[field(\d+)\]$")
CARD_TEMPLATE_RE = re.compile(r"^cards\[([^\]]+)\]\[baseTemplate\]$")


class SchemaError(RuntimeError):
    pass


def _ssl_context():
    """Verified TLS context. python.org Python builds ship without a CA bundle, so fall back to certifi or the macOS bundle."""
    candidates = [os.environ.get("SSL_CERT_FILE"), "/etc/ssl/cert.pem"]
    try:
        import certifi
        candidates.insert(0, certifi.where())
    except ImportError:
        pass
    for path in candidates:
        if path and os.path.exists(path):
            return ssl.create_default_context(cafile=path)
    return ssl.create_default_context()


def _http(url, data=None, headers=None):
    req = urllib.request.Request(url, data=data, headers={"User-Agent": USER_AGENT, **(headers or {})})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT, context=_ssl_context()) as resp:
            return resp.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as exc:
        raise SchemaError(f"HTTP {exc.code} for {url}") from exc
    except urllib.error.URLError as exc:
        raise SchemaError(f"network error for {url}: {exc.reason}") from exc


def _field(fid, label, ftype, required, options=None):
    return {
        "id": fid,
        "label": " ".join((label or "").split()),
        "type": ftype,
        "required": bool(required),
        "options": [o for o in (options or []) if o],
        "value": None,
    }


def _dedupe(fields):
    seen = set()
    out = []
    for f in fields:
        if f["id"] in seen:
            continue
        seen.add(f["id"])
        out.append(f)
    return out


# ---------------------------------------------------------------- Greenhouse

def _gh_type(gh_type, name):
    ftype = GREENHOUSE_TYPES.get(gh_type, "text")
    if ftype == "text" and name == "email":
        ftype = "email"
    if ftype == "text" and name == "phone":
        ftype = "phone"
    return ftype


def _gh_questions(questions, out):
    """Walk Greenhouse question blocks. Sections nest `questions`; questions carry `fields`."""
    for q in questions or []:
        if not isinstance(q, dict):
            continue
        if "fields" not in q:
            if "questions" in q:
                _gh_questions(q["questions"], out)
            elif q.get("name"):
                out.append(_field(q["name"], q.get("label"), _gh_type(q.get("type"), q["name"]),
                                  q.get("required"), [v.get("label", "") for v in q.get("values") or []]))
            continue
        label = q.get("label") or ""
        required = q.get("required", False)
        for f in q.get("fields") or []:
            name = f.get("name") or ""
            if not name or f.get("type") == "input_hidden":
                continue
            values = f.get("values") or q.get("values") or []
            options = [v.get("label", "") for v in values if isinstance(v, dict)]
            out.append(_field(name, label, _gh_type(f.get("type"), name), required, options))


def normalize_greenhouse(data, board, job_id):
    fields = []
    _gh_questions(data.get("questions"), fields)
    _gh_questions(data.get("location_questions"), fields)
    notes = []
    for key in ("demographic_questions", "compliance"):
        if data.get(key):
            notes.append(f"{key} present on the board API; its fields are included as returned, untested live")
            _gh_questions(data.get(key), fields)
    return {
        "ats": "greenhouse",
        "board": board,
        "job_id": str(job_id),
        "title": data.get("title"),
        "apply_url": f"https://job-boards.greenhouse.io/{board}/jobs/{job_id}",
        "schema_source": "greenhouse-api",
        "notes": notes,
        "fields": _dedupe(fields),
    }


def fetch_greenhouse(board, job_id):
    url = (f"https://boards-api.greenhouse.io/v1/boards/{urllib.parse.quote(board)}"
           f"/jobs/{urllib.parse.quote(str(job_id))}?questions=true")
    return normalize_greenhouse(json.loads(_http(url)), board, job_id)


# ---------------------------------------------------------------- Ashby

def normalize_ashby(data, board, job_id):
    if data.get("errors"):
        raise SchemaError("Ashby GraphQL error: " + json.dumps(data["errors"])[:300])
    posting = (data.get("data") or {}).get("jobPosting")
    if not posting:
        raise SchemaError(f"no Ashby jobPosting for board {board!r} id {job_id!r} (closed, or wrong id)")
    fields = []
    notes = [
        "Ashby's public GraphQL form has no EEO survey block; if the live page shows one "
        "(race, gender, transgender, LGBTQ2S+, disability, military), those controls are not in this schema.",
    ]
    form = posting.get("applicationForm") or {}
    for section in form.get("sections") or []:
        for entry in section.get("fieldEntries") or []:
            f = entry.get("field")
            if not f:
                continue
            if f.get("type") not in ASHBY_TYPES:
                notes.append(f"unknown Ashby field type {f.get('type')!r} for {f.get('path')}; mapped to text")
            ftype = ASHBY_TYPES.get(f.get("type"), "text")
            if f.get("type") == "Boolean":
                options = ["Yes", "No"]
            else:
                options = [sv.get("label", "") for sv in f.get("selectableValues") or []]
            fields.append(_field(f["path"], f.get("title"), ftype, entry.get("isRequired"), options))
    return {
        "ats": "ashby",
        "board": board,
        "job_id": str(job_id),
        "title": posting.get("title"),
        "apply_url": f"https://jobs.ashbyhq.com/{board}/{job_id}/application",
        "schema_source": "ashby-graphql",
        "notes": notes,
        "fields": _dedupe(fields),
    }


def fetch_ashby(board, job_id):
    body = json.dumps({
        "operationName": "ApiJobPosting",
        "variables": {"organizationHostedJobsPageName": board, "jobPostingId": str(job_id)},
        "query": ASHBY_QUERY,
    }).encode("utf-8")
    raw = _http(ASHBY_GRAPHQL_URL, data=body, headers={"content-type": "application/json"})
    return normalize_ashby(json.loads(raw), board, job_id)


# ---------------------------------------------------------------- Lever

class _LeverForm(html.parser.HTMLParser):
    """Collects input, textarea and select controls in document order."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.controls = []
        self._select = None
        self._option = None

    def _finish_option(self):
        if self._option is not None and self._select is not None:
            text = " ".join("".join(self._option["text"]).split())
            # An explicit value="" marks the placeholder ("Select..."); options with no value attribute count.
            if text and not self._option["placeholder"]:
                self._select["options"].append(text)
        self._option = None

    def handle_starttag(self, tag, attrs):
        attrs_d = dict(attrs)
        if tag == "input":
            self.controls.append({
                "tag": "input",
                "type": (attrs_d.get("type") or "text").lower(),
                "name": attrs_d.get("name") or "",
                "required": "required" in attrs_d,
                "value": attrs_d.get("value") or "",
                "options": [],
            })
        elif tag == "textarea":
            self.controls.append({
                "tag": "textarea", "type": "textarea", "name": attrs_d.get("name") or "",
                "required": "required" in attrs_d, "value": "", "options": [],
            })
        elif tag == "select":
            self._finish_option()
            self._select = {
                "tag": "select", "type": "select", "name": attrs_d.get("name") or "",
                "required": "required" in attrs_d, "value": "", "options": [],
            }
            self.controls.append(self._select)
        elif tag == "option" and self._select is not None:
            self._finish_option()
            self._option = {"placeholder": attrs_d.get("value") == "", "text": []}

    def handle_data(self, data):
        if self._option is not None:
            self._option["text"].append(data)

    def handle_endtag(self, tag):
        if tag == "option":
            self._finish_option()
        elif tag == "select":
            self._finish_option()
            self._select = None


def normalize_lever(page_html, board, job_id, title=None):
    parser = _LeverForm()
    parser.feed(page_html)
    controls = parser.controls

    cards = {}
    for c in controls:
        m = CARD_TEMPLATE_RE.match(c["name"])
        if m and c["type"] == "hidden":
            try:
                cards[m.group(1)] = json.loads(c["value"])
            except json.JSONDecodeError:
                pass

    groups = {}
    for c in controls:
        name = c["name"]
        if not name or CARD_TEMPLATE_RE.match(name):
            continue
        if c["type"] in ("submit", "button", "image", "reset", "hidden"):
            continue
        g = groups.setdefault(name, {"control": c, "options": [], "required": False})
        g["required"] = g["required"] or c["required"]
        if c["tag"] == "input" and c["type"] in ("checkbox", "radio"):
            g["options"].append(c["value"])
        if c["tag"] == "select":
            g["options"] = list(c["options"])

    fields = []
    for name, g in groups.items():
        c = g["control"]
        m = CARD_RE.match(name)
        if m and m.group(1) in cards:
            template = cards[m.group(1)].get("fields") or []
            idx = int(m.group(2))
            if idx < len(template):
                tf = template[idx]
                ftype = LEVER_TYPES.get(tf.get("type"), "text")
                options = [o.get("text", "") for o in tf.get("options") or []]
                if ftype == "radio" and {o.lower() for o in options} == {"yes", "no"}:
                    ftype, options = "yesno", ["Yes", "No"]
                fields.append(_field(name, tf.get("text"), ftype, tf.get("required"), options or g["options"]))
                continue
        if name in LEVER_STANDARD:
            label, ftype, required = LEVER_STANDARD[name]
            fields.append(_field(name, label, ftype, required or g["required"], g["options"]))
        elif name.startswith("eeo["):
            label = LEVER_EEO_LABELS.get(name, "EEO " + name[4:].rstrip("]"))
            fields.append(_field(name, label, c["type"] if c["tag"] == "select" else "text",
                                 g["required"], g["options"]))
        elif name.startswith("urls["):
            key = name[len("urls["):].rstrip("]")
            fields.append(_field(name, f"{key} URL", "url", g["required"]))
        else:
            ftype = "textarea" if c["tag"] == "textarea" else (
                "select" if c["tag"] == "select" else "text")
            if c["type"] == "checkbox":
                ftype = "checkbox"
            fields.append(_field(name, name, ftype, g["required"], g["options"]))

    notes = []
    if any(c["name"] == "h-captcha-response" for c in controls):
        notes.append("hCaptcha is present on this Lever form (hidden h-captcha-response)")
    return {
        "ats": "lever",
        "board": board,
        "job_id": str(job_id),
        "title": title,
        "apply_url": f"https://jobs.lever.co/{board}/{job_id}/apply",
        "schema_source": "lever-html",
        "notes": notes + ["Lever standard fields (name, email, resume) are treated as required; "
                          "the apply HTML does not mark them with an attribute."],
        "fields": _dedupe(fields),
    }


def fetch_lever(board, job_id):
    base = f"https://jobs.lever.co/{urllib.parse.quote(board)}/{urllib.parse.quote(str(job_id))}"
    page = _http(base + "/apply")
    title = None
    try:
        api = json.loads(_http(f"https://api.lever.co/v0/postings/{urllib.parse.quote(board)}"
                               f"/{urllib.parse.quote(str(job_id))}?mode=json"))
        title = api.get("text")
    except (SchemaError, json.JSONDecodeError, AttributeError):
        title = None
    return normalize_lever(page, board, job_id, title)


# ---------------------------------------------------------------- entry points

def fetch_schema(ats, board, job_id):
    ats = (ats or "").lower()
    if ats == "greenhouse":
        return fetch_greenhouse(board, job_id)
    if ats == "ashby":
        return fetch_ashby(board, job_id)
    if ats == "lever":
        return fetch_lever(board, job_id)
    raise SchemaError(f"unsupported ATS {ats!r}; use greenhouse, ashby or lever")


def main(argv):
    if len(argv) != 3:
        print("usage: ats_schema.py <greenhouse|ashby|lever> <board> <job_id>", file=sys.stderr)
        return 2
    try:
        schema = fetch_schema(*argv)
    except SchemaError as exc:
        print(f"ats_schema: {exc}", file=sys.stderr)
        return 1
    print(json.dumps(schema, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
