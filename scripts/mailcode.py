#!/usr/bin/env python3
"""Fetch an application's verification code from your Outlook inbox via Microsoft Graph.

Nothing here opens a mailbox in a browser. Mail is read only through the Graph
API with the delegated Mail.Read scope, and the only thing printed is the code.

Commands
  login   Device-code sign-in. Prints Microsoft's verification URL and user code
          for you to enter yourself, then caches tokens outside the repo.
  code    Poll the inbox for a verification code from an allowlisted ATS sender.
          Prints ONLY the code on stdout.

Setup
  Client id: --client-id, or env MAILCODE_CLIENT_ID, or
  ~/.config/mailcode/config.json as {"client_id": "..."}. No default is baked in.
  Tenant: consumers (outlook.com accounts) unless --tenant, env MAILCODE_TENANT,
  or config "tenant" says otherwise.
  Token cache: ~/.config/mailcode/token.json (mode 600). MAILCODE_TOKEN_PATH can
  move it, but never into a git work tree or this repo.

Exit codes
  0  code printed
  1  error (no login, auth failure, Graph error, bad arguments)
  2  no code found before --wait expired

Notes
  Magic links are not extracted. A --links flag is not implemented (off until
  you decide).
  Stdlib only. Mail.Read only: nothing here sends, moves, deletes or marks mail.
"""
import argparse
import datetime
import html
import json
import os
import pathlib
import re
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
CONFIG_DIR = pathlib.Path.home() / ".config" / "mailcode"
CONFIG_PATH = CONFIG_DIR / "config.json"
TOKEN_PATH = CONFIG_DIR / "token.json"

SCOPE = "offline_access Mail.Read"
GRAPH_INBOX = "https://graph.microsoft.com/v1.0/me/mailFolders/inbox/messages"
LOGIN_BASE = "https://login.microsoftonline.com"
DEFAULT_TENANT = "consumers"
POLL_SECONDS = 5
DEFAULT_WAIT = 120
TOKEN_SKEW_SECONDS = 300

# --sender aliases. Anything else is treated as a literal domain.
SENDER_ALIASES = {
    "greenhouse": ["greenhouse.io", "greenhouse-mail.io"],
    "ashby": ["ashbyhq.com"],
    "ashbyhq": ["ashbyhq.com"],
    "lever": ["hire.lever.co", "lever.co"],
    "workday": ["myworkday.com", "myworkdayjobs.com"],
    "myworkday": ["myworkday.com", "myworkdayjobs.com"],
}
ALLOWED_SENDER_DOMAINS = sorted({d for ds in SENDER_ALIASES.values() for d in ds})

# ---------------------------------------------------------------- errors / HTTP


class MailcodeError(Exception):
    """A failure with a message that is safe to print (never mail content)."""


MACOS_CA_FILE = "/etc/ssl/cert.pem"


def ssl_context(verify_paths=None, fallback=MACOS_CA_FILE):
    """Verifying TLS context. python.org's macOS Python ships with no CA certificates
    until 'Install Certificates.command' runs; then fall back to macOS's own bundle.
    Verification is never turned off."""
    ctx = ssl.create_default_context()
    paths = verify_paths or ssl.get_default_verify_paths()
    if not (paths.cafile or paths.capath) and os.path.exists(fallback):
        ctx.load_verify_locations(cafile=fallback)
    return ctx


def _http(method, url, form=None, headers=None, timeout=30):
    """Return (status, parsed_json_or_{}). HTTP error statuses are returned, not raised."""
    if not url.startswith("https://"):
        raise MailcodeError("refusing non-HTTPS URL")
    data = urllib.parse.urlencode(form).encode() if form is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers=dict(headers or {}))
    if form is not None:
        req.add_header("Content-Type", "application/x-www-form-urlencoded")
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ssl_context()) as resp:
            status, raw = resp.status, resp.read()
    except urllib.error.HTTPError as exc:
        status, raw = exc.code, exc.read()
    except (urllib.error.URLError, OSError) as exc:
        if isinstance(getattr(exc, "reason", exc), ssl.SSLCertVerificationError):
            raise MailcodeError("TLS certificate check failed: this Python has no CA "
                                "certificates; run 'Install Certificates.command' in "
                                "/Applications/Python 3.x")
        raise MailcodeError("network error contacting Microsoft")
    try:
        body = json.loads(raw.decode("utf-8")) if raw else {}
    except ValueError:
        body = {}
    return status, body


def _error_code(body):
    """Only the error code, never the description, so nothing sensitive can leak."""
    if not isinstance(body, dict):
        return "unknown"
    err = body.get("error")
    if isinstance(err, dict):
        err = err.get("code")
    if isinstance(err, str):
        return re.sub(r"[^A-Za-z0-9_.-]", "", err)[:60] or "unknown"
    return "unknown"


# ---------------------------------------------------------------- config and token cache


def load_config(path=None):
    try:
        return json.loads(pathlib.Path(path or CONFIG_PATH).read_text())
    except (OSError, ValueError):
        return {}


def check_token_path(path):
    """Refuse any token path inside this repo or inside any git work tree."""
    resolved = pathlib.Path(os.path.realpath(os.path.expanduser(str(path))))
    repo = pathlib.Path(os.path.realpath(REPO_ROOT))
    if resolved == repo or repo in resolved.parents:
        raise MailcodeError("refusing to keep the token cache inside the repo; "
                            "use the default ~/.config/mailcode/token.json")
    for ancestor in resolved.parents:
        if (ancestor / ".git").exists():
            raise MailcodeError("refusing to keep the token cache inside a git work tree")
    return resolved


def load_token(path):
    path = check_token_path(path)
    if not path.exists():
        return None
    mode = path.stat().st_mode & 0o777
    if mode & 0o077:
        print("mailcode: token cache had loose permissions; setting to 600", file=sys.stderr)
        os.chmod(path, 0o600)
    return json.loads(path.read_text())


def save_token(data, path):
    path = check_token_path(path)
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as fh:
        json.dump(data, fh)
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)
    os.chmod(path, 0o600)


def _token_endpoint(tenant):
    return f"{LOGIN_BASE}/{tenant}/oauth2/v2.0/token"


def _validate_tenant(tenant):
    if not re.fullmatch(r"[A-Za-z0-9.-]{1,64}", tenant or ""):
        raise MailcodeError("invalid tenant value")
    return tenant


def _store_tokens(body, client_id, tenant, previous_refresh=None):
    if "access_token" not in body:
        raise MailcodeError("token response had no access token")
    refresh = body.get("refresh_token") or previous_refresh
    if not refresh:
        raise MailcodeError("token response had no refresh token; check the offline_access scope")
    return {
        "client_id": client_id,
        "tenant": tenant,
        "scope": SCOPE,
        "access_token": body["access_token"],
        "refresh_token": refresh,
        "expires_at": int(time.time()) + int(body.get("expires_in", 3600)) - TOKEN_SKEW_SECONDS,
    }


# ---------------------------------------------------------------- login (device code)


def login(client_id, tenant, token_path=None, http=_http, sleep=time.sleep, out=None, err=None):
    out = out or sys.stdout
    err = err or sys.stderr
    tenant = _validate_tenant(tenant)
    token_path = check_token_path(token_path or TOKEN_PATH)  # refuse before signing in

    status, dc = http("POST", f"{LOGIN_BASE}/{tenant}/oauth2/v2.0/devicecode",
                      form={"client_id": client_id, "scope": SCOPE})
    if status != 200 or "device_code" not in dc:
        raise MailcodeError(f"device-code request failed: HTTP {status} {_error_code(dc)}")

    # Only Microsoft's URL and code are printed; the device code stays in memory.
    print(f"Open: {dc.get('verification_uri', 'https://microsoft.com/devicelogin')}", file=out)
    print(f"Code: {dc['user_code']}", file=out)
    out.flush()
    print("waiting for sign-in (Ctrl-C to stop)", file=err)

    interval = int(dc.get("interval", POLL_SECONDS))
    attempts = max(1, int(dc.get("expires_in", 900)) // max(interval, 1))
    for _ in range(attempts):
        sleep(interval)
        status, body = http("POST", _token_endpoint(tenant), form={
            "grant_type": "urn:ietf:params:oauth:grant-type:device_code",
            "client_id": client_id,
            "device_code": dc["device_code"],
        })
        if status == 200:
            save_token(_store_tokens(body, client_id, tenant), token_path)
            print(f"signed in; token cached at {token_path} (mode 600)", file=err)
            return 0
        code = _error_code(body)
        if code == "authorization_pending":
            continue
        if code == "slow_down":
            interval += 5
            continue
        raise MailcodeError(f"sign-in failed: {code}")
    raise MailcodeError("sign-in timed out; run login again")


# ---------------------------------------------------------------- access token


def _refresh(tok, token_path, http):
    status, body = http("POST", _token_endpoint(tok["tenant"]), form={
        "grant_type": "refresh_token",
        "client_id": tok["client_id"],
        "refresh_token": tok["refresh_token"],
        "scope": SCOPE,
    })
    if status != 200:
        raise MailcodeError(f"token refresh failed: HTTP {status} {_error_code(body)}; "
                            "run: python3 scripts/mailcode.py login")
    new = _store_tokens(body, tok["client_id"], tok["tenant"], previous_refresh=tok["refresh_token"])
    save_token(new, token_path)
    return new["access_token"]


def get_access_token(token_path, http=_http, force_refresh=False, now=None):
    tok = load_token(token_path)
    if tok is None:
        raise MailcodeError("no token cache; run: python3 scripts/mailcode.py login")
    now = now if now is not None else time.time()
    if not force_refresh and tok.get("expires_at", 0) > now:
        return tok["access_token"]
    return _refresh(tok, token_path, http)


# ---------------------------------------------------------------- Graph inbox read


def parse_since(text):
    m = re.fullmatch(r"(\d{1,4})([smhd])", text or "")
    if not m:
        raise MailcodeError("--since takes a number and s, m, h or d, for example 10m")
    amount, unit = int(m.group(1)), m.group(2)
    seconds = amount * {"s": 1, "m": 60, "h": 3600, "d": 86400}[unit]
    if seconds > 86400:
        raise MailcodeError("--since may be at most 1d")
    start = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(seconds=seconds)
    return start.strftime("%Y-%m-%dT%H:%M:%SZ")


def fetch_inbox(access_token, since_iso, http=_http):
    query = (
        f"$filter={urllib.parse.quote('receivedDateTime ge ' + since_iso)}"
        f"&$select=from,receivedDateTime,body,subject"
        f"&$orderby={urllib.parse.quote('receivedDateTime desc')}"
        f"&$top=10"
    )
    status, body = http("GET", f"{GRAPH_INBOX}?{query}", headers={
        "Authorization": f"Bearer {access_token}",
        "Accept": "application/json",
        "Prefer": 'outlook.body-content-type="text"',
    })
    if status != 200:
        raise GraphError(status, _error_code(body))
    return body.get("value", []) if isinstance(body, dict) else []


class GraphError(MailcodeError):
    def __init__(self, status, code):
        super().__init__(f"graph returned HTTP {status} ({code})")
        self.status = status


def resolve_senders(value):
    """Map --sender to its allowlisted domains. A literal domain is allowed as itself."""
    key = (value or "").strip().lower()
    if key in SENDER_ALIASES:
        return list(SENDER_ALIASES[key])
    if re.fullmatch(r"(?=.{4,253}$)([a-z0-9-]+\.)+[a-z]{2,63}", key):
        return [key]
    raise MailcodeError("--sender must be greenhouse, ashby, lever, workday or a domain")


def sender_domain(message):
    address = (((message.get("from") or {}).get("emailAddress") or {}).get("address") or "").lower()
    return address.rsplit("@", 1)[1] if "@" in address else ""


def domain_allowed(domain, domains):
    return any(domain == d or domain.endswith("." + d) for d in domains)


# ---------------------------------------------------------------- text and code extraction

ZERO_WIDTH = re.compile("[­​-‏⁠﻿]")
BLOCK_TAG = re.compile(
    r"</?(?:p|div|br|tr|li|h[1-6]|table|section|article|header|footer|ul|ol|blockquote)\b[^>]*>",
    re.I)
INLINE_TAG = re.compile(
    r"</?(?:span|b|strong|em|i|u|font|a|code|small|big|sup|sub|mark)\b[^>]*>", re.I)
URL = re.compile(r"(?i)(?:https?://|www\.|mailto:)\S+")
EMAIL = re.compile(r"\S+@\S+")
PHONE = re.compile(
    r"(?<!\d)(?:\+?\d{1,3}[\s.-]?)?\(?\d{3}\)?[\s.-]\d{3}[\s.-]\d{4}(?!\d)"
    r"|(?<!\d)\d{3}[\s.-]\d{4}(?!\d)")

CUE = re.compile(
    r"\b(?:verification|verify|one[- ]?time|pass ?code|passcode|otp|codes?)\b", re.I)
CODE_WORD = re.compile(r"\bcodes?\b", re.I)
# "code" used for these is not a verification code (zip code, promo code, ...).
NON_CODE_PREFIX = {"zip", "postal", "area", "country", "promo", "promotional", "discount",
                   "error", "status", "tracking", "product", "color", "colour", "qr", "sku",
                   "dress", "language", "currency"}
# Numbers introduced by these labels are IDs, not codes.
NON_CODE_LABEL = re.compile(
    r"\b(?:order|invoice|req|requisition|job|reference|ref|ticket|case|tracking|phone|tel|"
    r"telephone|mobile|fax|zip|postal|account|application|candidate|receipt|transaction|sku|"
    r"customer|member|ext|extension)\b[\s#:.\-]*(?:(?:id|no|num|number|code)\b[\s#:.\-]*)?$",
    re.I)
CANDIDATE = re.compile(r"(?<![A-Za-z0-9#&$%+\-/.(,_])([A-Za-z0-9]{4,8})(?![A-Za-z0-9_\-/%])(?!\.\d)")
CUE_WINDOW_AFTER = 60   # cue ... code
CUE_WINDOW_BEFORE = 25  # code ... cue ("123456 is your verification code")


def html_to_text(raw):
    text = re.sub(r"(?is)<(style|script|head|title)\b.*?</\1\s*>", " ", raw)
    text = re.sub(r"(?s)<!--.*?-->", " ", text)
    text = BLOCK_TAG.sub("\n", text)
    text = INLINE_TAG.sub("", text)
    text = re.sub(r"<[^>]*>", " ", text)
    return html.unescape(text).replace("\xa0", " ")


def normalize_text(raw):
    text = ZERO_WIDTH.sub("", raw)
    text = URL.sub(" ", text)
    text = EMAIL.sub(" ", text)
    text = PHONE.sub(" ", text)
    text = re.sub(r"[ \t\r\f\v]+", " ", text)
    return text


def message_text(message):
    body = message.get("body") or {}
    content = body.get("content") or ""
    kind = (body.get("contentType") or "").lower()
    if kind == "html" or (not kind and "<" in content):
        content = html_to_text(content)
    return normalize_text(f"{message.get('subject') or ''}\n{content}")


def _cue_spans(text):
    spans = []
    for m in CUE.finditer(text):
        word = m.group(0).lower()
        prev = re.search(r"([A-Za-z]+)\W*$", text[max(0, m.start() - 40):m.start()])
        if word.startswith("code") and prev and prev.group(1).lower() in NON_CODE_PREFIX:
            continue
        spans.append((m.start(), m.end()))
    return spans


def extract_code(text):
    """Return the verification code in text, or None. Only the code is ever returned."""
    cues = _cue_spans(text)
    if not cues:
        return None
    alnum_ok = bool(CODE_WORD.search(text))
    best, best_dist = None, None
    for m in CANDIDATE.finditer(text):
        token, start, end = m.group(1), m.start(1), m.end(1)
        if token.isdigit():
            if len(token) == 4 and 1900 <= int(token) <= 2099:
                continue  # a year
        else:
            if not (alnum_ok and 6 <= len(token) <= 8
                    and any(c.isdigit() for c in token) and any(c.isalpha() for c in token)):
                continue
        if NON_CODE_LABEL.search(text[max(0, start - 40):start]):
            continue
        dist = None
        for cs, ce in cues:
            if ce <= start and start - ce <= CUE_WINDOW_AFTER:
                d = start - ce
            elif end <= cs and cs - end <= CUE_WINDOW_BEFORE:
                d = cs - end
            else:
                continue
            dist = d if dist is None else min(dist, d)
        if dist is None:
            continue
        if best_dist is None or dist < best_dist:
            best, best_dist = token, dist
    return best


def find_code(messages, domains):
    """Return (code_or_None, allowlisted_message_count). Newest messages come first."""
    count = 0
    for message in messages:
        if not domain_allowed(sender_domain(message), domains):
            continue
        count += 1
        code = extract_code(message_text(message))
        if code:
            return code, count
    return None, count


def wait_for_code(token_path, domains, since_iso, wait, http=_http, sleep=time.sleep,
                  clock=time.monotonic, err=None):
    err = err or sys.stderr
    deadline = clock() + wait
    force_refresh = False
    last_error = None
    while True:
        try:
            token = get_access_token(token_path, http=http, force_refresh=force_refresh)
            messages = fetch_inbox(token, since_iso, http=http)
            last_error = None
            force_refresh = False
            code, count = find_code(messages, domains)
            if code:
                return code
            if count:
                print(f"found {count} message(s) from allowlisted sender, no code yet", file=err)
            else:
                print("no code yet", file=err)
        except GraphError as exc:
            last_error = exc
            force_refresh = exc.status == 401
            print(f"{exc}; retrying", file=err)
        remaining = deadline - clock()
        if remaining <= 0:
            if last_error is not None:
                raise last_error
            return None
        sleep(min(POLL_SECONDS, remaining))


# ---------------------------------------------------------------- CLI


class _Parser(argparse.ArgumentParser):
    def error(self, message):  # argparse's default exit code 2 is reserved for "no code"
        self.print_usage(sys.stderr)
        self.exit(1, f"mailcode: {message}\n")


def build_parser():
    parser = _Parser(
        prog="mailcode.py",
        description="Print an application's verification code from Outlook (Microsoft Graph).",
        epilog=(
            "exit codes: 0 code printed, 1 error, 2 no code before --wait expired.\n"
            "Mail.Read only: nothing is sent, moved, deleted or marked read.\n"
            "Magic links are not extracted. A --links flag is not implemented "
            "(off until you decide).\n"
            "Token cache: ~/.config/mailcode/token.json (mode 600), never inside the repo."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    login_p = sub.add_parser(
        "login", help="device-code sign-in; prints the URL and code for you to enter")
    login_p.add_argument("--client-id", help="Entra app (client) id; or env MAILCODE_CLIENT_ID "
                                             "or config.json client_id")
    login_p.add_argument("--tenant", help="default: consumers (outlook.com accounts)")

    code_p = sub.add_parser("code", help="print only the verification code, from an allowlisted sender")
    code_p.add_argument("--sender", required=True,
                        help="greenhouse, ashby, lever, workday, or an exact sender domain")
    code_p.add_argument("--since", default="10m",
                        help="look back this far: Ns, Nm, Nh or Nd (default 10m, max 1d)")
    code_p.add_argument("--wait", type=int, default=DEFAULT_WAIT,
                        help=f"seconds to poll every {POLL_SECONDS}s (default {DEFAULT_WAIT})")
    return parser


def token_location():
    env = os.environ.get("MAILCODE_TOKEN_PATH")
    return pathlib.Path(env).expanduser() if env else TOKEN_PATH


def main(argv=None, *, http=_http, sleep=time.sleep, clock=time.monotonic,
         token_path=None, stdout=None, stderr=None):
    out = stdout or sys.stdout
    err = stderr or sys.stderr
    args = build_parser().parse_args(argv)
    token_path = token_path or token_location()
    try:
        if args.command == "login":
            config = load_config()
            client_id = (args.client_id or os.environ.get("MAILCODE_CLIENT_ID")
                         or config.get("client_id"))
            if not client_id:
                raise MailcodeError("no client id; pass --client-id, set MAILCODE_CLIENT_ID, "
                                    f"or write {CONFIG_PATH} as {{\"client_id\": \"...\"}}")
            tenant = (args.tenant or os.environ.get("MAILCODE_TENANT")
                      or config.get("tenant") or DEFAULT_TENANT)
            return login(client_id, tenant, token_path=token_path, http=http,
                         sleep=sleep, out=out, err=err)

        domains = resolve_senders(args.sender)
        if args.wait < 0:
            raise MailcodeError("--wait must be 0 or more")
        since_iso = parse_since(args.since)
        code = wait_for_code(token_path, domains, since_iso, args.wait, http=http,
                             sleep=sleep, clock=clock, err=err)
        if code is None:
            print("no verification code found", file=err)
            return 2
        out.write(code + "\n")
        out.flush()
        return 0
    except MailcodeError as exc:
        print(f"mailcode: {exc}", file=err)
        return 1


if __name__ == "__main__":
    sys.exit(main())
