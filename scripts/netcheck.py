#!/usr/bin/env python3
"""Exit 0 when every host answers on port 443, 1 otherwise. Scheduled tasks run this first
and skip (report "Offline: skipped", not a failure) when it exits 1.

Usage: python3 scripts/netcheck.py [host ...]      (default: claude.ai)
"""
import socket
import sys


def reachable(host, port=443, timeout=5, connect=socket.create_connection):
    try:
        connect((host, port), timeout=timeout).close()
        return True
    except OSError:
        return False


def main(argv, connect=socket.create_connection):
    hosts = argv or ["claude.ai"]
    down = [h for h in hosts if not reachable(h, connect=connect)]
    if down:
        print("offline: cannot reach " + ", ".join(down))
        return 1
    print("online")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
