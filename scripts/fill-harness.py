#!/usr/bin/env python3
"""Dev-only Playwright harness for the ATS adapters. It never submits anything.

Usage:
  python3 scripts/fill-harness.py <url> <packet.json> [--dry] [--shots DIR]
                                  [--upload PDF] [--scan OUT.json] [--headed]

  --dry      accepted for clarity. This harness has no other mode.
  --shots    output dir for fill-dump.json and the screenshot (default apply/fixtures/shots)
  --upload   PDF set on the packet's file field (Playwright set_input_files)
  --scan     read-only scan: write the adapter's scanned fields to OUT.json, no fill

Flow: open the URL, inject build-adapter output, run __ccApply.run(packet), optionally
upload the resume, dump the DOM, diff dump vs packet, screenshot, assert the page
is still the application page and no thank-you text appeared, then close.

The harness never clicks or focuses a submit control. The adapter layer refuses
any click outside its allowlist (apply/adapters/common.js U.safeClick), and this
file contains no submit path.
"""
import argparse
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "scripts" / "build-adapter.py"
DEFAULT_SHOTS = ROOT / "apply" / "fixtures" / "shots"
HOST_TO_ATS = [
    (r"jobs\.ashbyhq\.com$", "ashby"),
    (r"(^|\.)greenhouse\.io$", "greenhouse"),
    (r"(^|\.)lever\.co$", "lever"),
]
THANKS_RE = re.compile(r"thank you|application (has been )?(submitted|received)|we have received your application", re.I)


def detect_ats(url, packet):
    if packet.get("ats"):
        return packet["ats"]
    host = urlparse(url).hostname or ""
    for pat, ats in HOST_TO_ATS:
        if re.search(pat, host):
            return ats
    raise SystemExit(f"cannot detect ATS for host {host}")


def build_adapter(ats):
    res = subprocess.run([sys.executable, str(BUILD), ats], capture_output=True, text=True)
    if res.returncode != 0:
        sys.stderr.write(res.stderr)
        raise SystemExit(f"build-adapter refused {ats}")
    return res.stdout


def norm(s):
    return re.sub(r"\s+", " ", str(s if s is not None else "")).replace("*", " ").strip().lower()


def allowed(field, verify_ok):
    if field.get("type") == "file" or field.get("status") == "file":
        return False
    if field.get("value") in (None, ""):
        return False
    st = field.get("status")
    if st == "mapped":
        return True
    if st == "free_response":
        return verify_ok
    return False


def same(field, actual):
    t = field.get("type")
    exp = field.get("value")
    if t in ("combobox", "location") and actual not in (None, "") and norm(exp).endswith(norm(actual)):
        return True  # display shows only the trailing part, e.g. a country code
    if t == "checkbox":
        want = exp is True or str(exp).lower() == "true"
        return bool(actual) == want
    if t == "multicheck":
        exp_list = exp if isinstance(exp, list) else [x for x in str(exp).split(";") if x.strip()]
        act_list = actual or []
        return sorted(norm(x) for x in exp_list) == sorted(norm(x) for x in act_list)
    return norm(exp) == norm(actual)


def table(rows, headers):
    widths = [len(h) for h in headers]
    for r in rows:
        for i, c in enumerate(r):
            widths[i] = max(widths[i], min(len(str(c)), 60))
    def fmt(r):
        return " | ".join(str(c)[:60].ljust(widths[i]) for i, c in enumerate(r))
    line = "-+-".join("-" * w for w in widths)
    out = [fmt(headers), line]
    out += [fmt(r) for r in rows]
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("url")
    ap.add_argument("packet")
    ap.add_argument("--dry", action="store_true")
    ap.add_argument("--shots", default=str(DEFAULT_SHOTS))
    ap.add_argument("--upload")
    ap.add_argument("--scan")
    ap.add_argument("--headed", action="store_true")
    args = ap.parse_args()

    packet = json.loads(Path(args.packet).read_text(encoding="utf-8"))
    ats = detect_ats(args.url, packet)
    js = build_adapter(ats)
    install = "() => {\n" + js + "\n}"
    shots = Path(args.shots)
    shots.mkdir(parents=True, exist_ok=True)
    verify_ok = bool(packet.get("verify") and packet["verify"].get("result") == "PASS")
    file_fields = [f for f in packet.get("fields", []) if f.get("type") == "file" or f.get("status") == "file"]

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=not args.headed)
        page = browser.new_page(viewport={"width": 1280, "height": 1600})
        page.goto(args.url, wait_until="domcontentloaded", timeout=60000)
        try:
            page.wait_for_load_state("networkidle", timeout=20000)
        except Exception:
            pass
        time.sleep(2)
        print(f"mode: dry (no submit path)  ats: {ats}  url: {page.url}")
        page.evaluate(install)

        if args.scan:
            res = page.evaluate("() => window.__ccApply.scan()")
            Path(args.scan).write_text(json.dumps(res, indent=1), encoding="utf-8")
            rows = []
            for f in res.get("fields", []):
                rows.append([f["id"], f["label"][:50], f["type"], f.get("required"), len(f.get("options") or []), str(f.get("value"))[:30]])
            print(table(rows, ["id", "label", "type", "req", "#opts", "current"]))
            print(f"scanned {len(res.get('fields', []))} fields -> {args.scan}")
            browser.close()
            return 0

        run = page.evaluate("(p) => window.__ccApply.run(p)", packet)
        fill = run.get("fill") or {}
        if run.get("error"):
            print("run error:", run["error"])

        upload_result = None
        if args.upload:
            pdf = Path(args.upload)
            target_id = file_fields[0]["id"] if file_fields else None
            loc = None
            if target_id:
                for sel in (f'input[type=file][id="{target_id}"]', f'input[type=file][name="{target_id}"]'):
                    cand = page.locator(sel)
                    if cand.count() > 0:
                        loc = cand.first
                        break
            if loc is None:
                loc = page.locator("input[type=file]").first
            loc.set_input_files(str(pdf))
            seen = False
            for _ in range(30):
                time.sleep(0.5)
                if pdf.name.lower() in (page.inner_text("body") or "").lower():
                    seen = True
                    break
            upload_result = {"file": pdf.name, "chip_visible": seen, "target_id": target_id}
            time.sleep(1)

        dump_res = page.evaluate("() => window.__ccApply.dump()")
        dump = dump_res.get("dump") or []
        by_id = {d["id"]: d for d in dump}

        rows = []
        results = []
        mismatches = 0
        filled_ids = {f.get("id") for f in packet.get("fields", []) if allowed(f, verify_ok)}
        file_ids = {f.get("id") for f in file_fields}
        for f in packet.get("fields", []):
            fid = f.get("id")
            d = by_id.get(fid)
            actual = d.get("value") if d else None
            status = f.get("status")
            is_file = f.get("type") == "file" or status == "file"
            will_fill = allowed(f, verify_ok)
            if is_file:
                if upload_result and fid == upload_result["target_id"]:
                    exp = upload_result["file"]
                    ok = bool(upload_result["chip_visible"]) and d is not None and exp.lower() in str(actual or "").lower()
                    results.append({"id": fid, "expected": exp, "actual": actual, "ok": ok, "status": status})
                    rows.append([fid, f.get("label", ""), status, exp, str(actual or "")[:60], "OK" if ok else "MISMATCH"])
                    if not ok:
                        mismatches += 1
                else:
                    rows.append([fid, f.get("label", ""), status, "(not uploaded)", str(actual or ""), "n/a"])
                continue
            if not will_fill:
                shown = "" if actual in (None, "", [], False) else "<redacted>"
                rows.append([fid, f.get("label", ""), status, "-", shown, "n/a (not filled)"])
                results.append({"id": fid, "status": status, "filled": False})
                continue
            ok = d is not None and same(f, actual)
            if not ok:
                mismatches += 1
            results.append({"id": fid, "expected": f.get("value"), "actual": actual, "ok": ok, "status": status, "filled": True})
            rows.append([fid, f.get("label", ""), status, str(f.get("value")), str(actual), "OK" if ok else "MISMATCH"])

        packet_ids = {f.get("id") for f in packet.get("fields", [])}
        dom_only = [d for d in dump if d["id"] not in packet_ids]

        challenge = page.evaluate("""() => {
          const vis = e => { const r = e.getBoundingClientRect(); return r.width > 0 && r.height > 0 && getComputedStyle(e).visibility !== 'hidden'; };
          const frames = [...document.querySelectorAll('iframe')].filter(f => /recaptcha|hcaptcha|turnstile|challenge/i.test(f.src || '')).map(f => ({src: (f.src||'').slice(0, 60), visible: vis(f)}));
          const markers = [...document.querySelectorAll('.g-recaptcha, .h-captcha, [name=cf-turnstile-response], [name=g-recaptcha-response], [name=h-captcha-response]')].length;
          return {frames, markers, visibleFrames: frames.filter(f => f.visible).length};
        }""")

        url_now = page.url
        app_url = args.url.split("?")[0].rstrip("/")
        url_ok = url_now.split("?")[0].rstrip("/") == app_url
        body = page.inner_text("body") or ""
        thanks = [m.group(0) for m in THANKS_RE.finditer(body)]
        shot = shots / f"{ats}-fixture-fill.png"
        page.screenshot(path=str(shot), full_page=True)

        def redact(entry_id, value):
            if entry_id in filled_ids or entry_id in file_ids:
                return value
            return None if value in (None, "", [], False) else "<redacted: field not filled>"

        safe_dump = [dict(d, value=redact(d["id"], d.get("value"))) for d in dump]
        dump_file = shots / "fill-dump.json"
        dump_file.write_text(json.dumps({
            "url": args.url, "ats": ats, "run_fill": fill, "dump": safe_dump,
            "upload": upload_result, "results": results, "mismatches": mismatches,
            "url_now": url_now, "thanks_text": thanks, "screenshot": str(shot), "challenge": challenge,
        }, indent=1), encoding="utf-8")

        print()
        print(table(rows, ["id", "label", "status", "expected", "actual", "OK"]))
        print()
        print(f"fill: filled={len(fill.get('filled', []))} skipped={len(fill.get('skipped', []))} errors={len(fill.get('errors', []))}")
        for e in fill.get("errors", []):
            print(f"  error {e.get('id')}: {e.get('error')}")
        print(f"DOM entries not in packet: {len(dom_only)}")
        print(f"url still application page: {url_ok} ({url_now})")
        print(f"thank-you / submitted text found: {thanks or 'none'}")
        print(f"challenge: visible frames={challenge['visibleFrames']} hidden markers={challenge['markers']} frames={challenge['frames']}")
        print(f"screenshot: {shot}")
        print(f"dump: {dump_file}")
        print(f"MISMATCHES: {mismatches}")
        browser.close()
        return 0 if (mismatches == 0 and url_ok and not thanks) else 1


if __name__ == "__main__":
    sys.exit(main())
