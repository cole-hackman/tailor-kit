#!/usr/bin/env python3
"""Generate simple PNG icons for the Chrome extension (no external deps)."""
import struct
import zlib
import os

ACCENT = (109, 139, 255)
ACCENT_DK = (79, 106, 220)
PAGE = (245, 246, 250)
LINE = (150, 165, 225)


def lerp(a, b, t):
    return tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))


def rounded(x, y, w, h, rx, ry, r):
    # inside rounded rect test
    if x < rx and y < ry:
        return (x - rx) ** 2 / r**2 + (y - ry) ** 2 / r**2 <= 1
    if x > w - rx and y < ry:
        return (x - (w - rx)) ** 2 / r**2 + (y - ry) ** 2 / r**2 <= 1
    if x < rx and y > h - ry:
        return (x - rx) ** 2 / r**2 + (y - (h - ry)) ** 2 / r**2 <= 1
    if x > w - rx and y > h - ry:
        return (x - (w - rx)) ** 2 / r**2 + (y - (h - ry)) ** 2 / r**2 <= 1
    return True


def make(size):
    w = h = size
    r = max(2, size // 6)
    px = bytearray()
    # page geometry
    pad = size * 0.22
    pw = w - 2 * pad
    ph = h - 2 * pad
    for y in range(h):
        px.append(0)  # filter byte per scanline
        for x in range(w):
            # background gradient rounded square
            if rounded(x, y, w, h, r, r, r):
                t = (x + y) / (w + h)
                bg = lerp(ACCENT, ACCENT_DK, t)
            else:
                px.extend((0, 0, 0, 0))
                continue
            # page
            if pad <= x < pad + pw and pad <= y < pad + ph:
                # accent header band on page
                if y < pad + ph * 0.22:
                    col = lerp(ACCENT, ACCENT_DK, 0.3)
                else:
                    col = PAGE
                    # text lines
                    rel = (y - pad) / ph
                    for ly in (0.42, 0.56, 0.70, 0.84):
                        if abs(rel - ly) < 0.045 and x < pad + pw * 0.82:
                            col = LINE
                px.extend((col[0], col[1], col[2], 255))
            else:
                px.extend((bg[0], bg[1], bg[2], 255))
    raw = bytes(px)
    comp = zlib.compress(raw, 9)

    def chunk(tag, data):
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    sig = b"\x89PNG\r\n\x1a\n"
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 6, 0, 0, 0)
    return sig + chunk(b"IHDR", ihdr) + chunk(b"IDAT", comp) + chunk(b"IEND", b"")


here = os.path.join(os.path.dirname(__file__), "..", "extension", "icons")
os.makedirs(here, exist_ok=True)
for s in (16, 48, 128):
    with open(os.path.join(here, f"icon{s}.png"), "wb") as f:
        f.write(make(s))
    print("wrote", f"icon{s}.png")
