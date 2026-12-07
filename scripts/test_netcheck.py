#!/usr/bin/env python3
"""Tests for scripts/netcheck.py. Run: python3 scripts/test_netcheck.py (no network used)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import netcheck  # noqa: E402


class Sock:
    def close(self):
        pass


def up(addr, timeout=None):
    return Sock()


def down(addr, timeout=None):
    raise OSError("getaddrinfo ENOTFOUND")


def only(good):
    return lambda addr, timeout=None: up(addr) if addr[0] == good else down(addr)


CASES = [
    ("all hosts up exits 0", netcheck.main(["a", "b"], connect=up) == 0),
    ("DNS failure exits 1", netcheck.main(["a"], connect=down) == 1),
    ("one host down exits 1", netcheck.main(["a", "b"], connect=only("a")) == 1),
    ("default host is claude.ai", netcheck.main([], connect=only("claude.ai")) == 0),
]
bad = 0
for name, ok in CASES:
    print(("ok  " if ok else "FAIL") + " " + name)
    bad += not ok
sys.exit(1 if bad else 0)
