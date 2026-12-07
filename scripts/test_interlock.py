#!/usr/bin/env python3
"""Submit interlock from build-adapter's real output, on a local fixture page in headless
Chromium. No network, no live form. Run: python3 scripts/test_interlock.py"""
import subprocess
import sys
from pathlib import Path

from playwright.sync_api import sync_playwright

R = Path(__file__).resolve().parent.parent
PAGE = (R / "apply/fixtures/interlock/page.html").as_uri()
BUILD = R / "scripts/build-adapter.py"
# Every adapter has to build, or /fill can't load one at all.
BUILT = {a: subprocess.run([sys.executable, str(BUILD), a], capture_output=True, text=True)
         for a in ("ashby", "greenhouse", "lever")}
COMMON = BUILT["greenhouse"].stdout
bad = 0


def check(name, ok):
    global bad
    print(("ok  " if ok else "FAIL") + " " + name)
    bad += not ok


check("every adapter builds through the gate", all(r.returncode == 0 for r in BUILT.values()))
check("the build carries the interlock", all("__ccApply" in r.stdout and "cc.arm = function" in r.stdout for r in BUILT.values()))

with sync_playwright() as p:
    b = p.chromium.launch()
    pg = b.new_page()
    pg.goto(PAGE)
    pg.add_script_tag(content=COMMON)
    pg.evaluate("window.__ccApply.arm()")
    pg.click("#handler")
    pg.click("#sub")
    pg.evaluate("document.getElementById('f').submit()")
    state = pg.evaluate("window.__ccApply.interlock()")
    check("armed page stayed put", pg.url == PAGE)
    check("no submit reached the page's handler", pg.evaluate("window.__sent") == 0)
    check("three attempts recorded", len(state["blocked"]) == 3)
    pg.evaluate("window.__ccApply.disarm()")
    check("disarm reports unarmed", not pg.evaluate("window.__ccApply.interlock()")["armed"])
    pg.click("#sub")
    check("Submit works after disarm", pg.evaluate("window.__sent") == 1)
    b.close()
print(f"\n{5 - bad}/5 cases as expected")
sys.exit(1 if bad else 0)
