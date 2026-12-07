#!/usr/bin/env python3
"""Tests for the §6a rule in scripts/catalog_ids.py.

Run: python3 scripts/test_catalog_ids.py   (exit 0 when every case behaves as expected)

Example catalog: master bullets and attested BENCH bullets resolve, a draft BENCH
bullet with no attestation stays rejected. Synthetic catalogs check that a §6a
pointer still blocks an open claim.
"""
import sys
import tempfile
from pathlib import Path

S = Path(__file__).resolve().parent
sys.path.insert(0, str(S))
import catalog_ids  # noqa: E402

SYNTH = """# test catalog

## 3. Roles

### 3.1 Test role

- CUR-T-01 `Shipped the fix in 20 minutes to 3 minutes.` [CURRENT MASTER: swe] see §6a #7.
- CUR-T-02 `Built a thing with 4 users.` [CURRENT MASTER: swe] see §6a #7.
- CUR-T-03 `Built a thing that makes a claim.` [CURRENT MASTER: swe] see §6a #8.
- CUR-T-04 `Built a thing for 5 users.` [CURRENT MASTER: swe] see §6a #9.
- CUR-T-05 `Built a thing for 6 users.` [CURRENT MASTER: swe] CUT from the SWE master 2026-09-24.
- CUR-T-06 `Built a thing with 7 users.` [CURRENT MASTER: swe] see §6a #99.

## 6. Needs my input

### 6a. Conflicts

7. **Timing "20 minutes to 3 minutes"** — no source measures it.
8. **Open conflict with no quoted claim** — OPEN 2026-11-02.
9. **Settled conflict** — OPEN 2026-11-01. RESOLVED 2026-11-02 by the candidate.

### 6b. Next
"""


def synth_entries():
    d = Path(tempfile.mkdtemp())
    p = d / "catalog.md"
    p.write_text(SYNTH, encoding="utf-8")
    return catalog_ids.load(p)


def check_real():
    """The example catalog: master and attested BENCH bullets resolve, a draft BENCH does not."""
    errs = []
    e = catalog_ids.load()
    for cid in ("CUR-AL-01", "CUR-AL-04", "BENCH-AL-01", "BENCH-TM-01"):
        if not e.get(cid, {}).get("eligible"):
            errs.append(f"{cid} should resolve, got {e.get(cid, {}).get('reason')}")
    if e.get("BENCH-TM-02", {}).get("eligible") is not False:
        errs.append("BENCH-TM-02 (BENCH without attestation) must stay rejected")
    return errs


def check_synthetic():
    """A §6a pointer blocks only an unresolved item whose claim the entry makes."""
    cases = [
        ("unresolved item, entry makes its quoted claim: blocked",
         "CUR-T-01", False, "§6a"),
        ("unresolved item, entry does not make the claim: not blocked",
         "CUR-T-02", True, "attestation"),
        ("unresolved item with no quoted claim: blocked (conservative)",
         "CUR-T-03", False, "§6a"),
        ("resolved item: not blocked",
         "CUR-T-04", True, "CURRENT MASTER"),
        ("pointer to an item that does not exist: blocked",
         "CUR-T-06", False, "§6a"),
        ("a CUT note still blocks, pointers aside",
         "CUR-T-05", False, "CUT"),
    ]
    errs = []
    e = synth_entries()
    for name, cid, want, _why in cases:
        ent = e.get(cid)
        if ent is None:
            errs.append(f"{name}: {cid} not loaded")
            continue
        if ent["eligible"] != want:
            errs.append(f"{name}: eligible={ent['eligible']}, wanted {want} ({ent['reason']})")
    return errs


CASES = [
    ("example catalog: CUR and attested BENCH resolve, draft BENCH rejected", check_real),
    ("synthetic §6a rule: open claims block, resolved and non-claims do not", check_synthetic),
]


def main():
    failures = 0
    for name, fn in CASES:
        errs = fn()
        print(f"{'ok  ' if not errs else 'FAIL'} {name}")
        if errs:
            failures += 1
            print("     " + "\n     ".join(errs))
    print(f"\n{len(CASES) - failures}/{len(CASES)} cases as expected")
    return 1 if failures else 0


def test_all_cases():
    """pytest entry point: the same cases the script runs."""
    assert main() == 0

if __name__ == "__main__":
    sys.exit(main())
