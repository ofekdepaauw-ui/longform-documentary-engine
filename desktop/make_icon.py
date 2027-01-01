"""Pure-stdlib generator for desktop/icon.ico (PNG-in-ICO: 16, 32, 48, 256 px)."""
from __future__ import annotations

import struct
import zlib
from pathlib import Path

TEAL = (0x1B, 0x5E, 0x6F, 255)
PAPER = (0xFC, 0xFB, 0xF8, 255)
AMBER = (0xB8, 0x6F, 0x24, 255)
TRANSPARENT = (0, 0, 0, 0)


def _in_round_rect(x: float, y: float, x0: float, y0: float, x1: float, y1: float, r: float) -> bool:
    if x < x0 or x > x1 or y < y0 or y > y1:
        return False
    cx = min(max(x, x0 + r), x1 - r)
    cy = min(max(y, y0 + r), y1 - r)
    return (x - cx) ** 2 + (y - cy) ** 2 <= r * r


def _render_png(size: int) -> bytes:
    scale = size / 28.0
    rows = bytearray()
    for py in range(size):
        rows.append(0)  # PNG filter type None
        y = (py + 0.5) / scale
        for px in range(size):
            x = (px + 0.5) / scale
            color = TRANSPARENT
            # Back teal page (3,5)-(19,23)
            if _in_round_rect(x, y, 3.0, 5.0, 19.0, 23.0, 2.5):
                color = TEAL
            # Front paper card (9,3)-(25,21) with 2px teal stroke
            if _in_round_rect(x, y, 9.0, 3.0, 25.0, 21.0, 2.5):
                if _in_round_rect(x, y, 11.0, 5.0, 23.0, 19.0, 1.4):
                    color = PAPER
                else:
                    color = TEAL
            # Three amber script lines inside the card
            for lx1, ly in ((21.0, 9.0), (19.0, 13.0), (17.0, 17.0)):
                if _in_round_rect(x, y, 12.2, ly - 1.0, lx1, ly + 1.0, 1.0):
                    color = AMBER
            rows.extend(color)

    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(rows), 9)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


def write_icon(out_path: Path, sizes: tuple[int, ...] = (16, 32, 48, 256)) -> Path:
    images = [(sz, _render_png(sz)) for sz in sizes]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    header = struct.pack("<HHH", 0, 1, len(images))
    entries = bytearray()
    offset = 6 + 16 * len(images)
    for sz, png in images:
        dim = 0 if sz >= 256 else sz
        entries.extend(struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(png), offset))
        offset += len(png)
    out_path.write_bytes(header + bytes(entries) + b"".join(p for _, p in images))
    return out_path


if __name__ == "__main__":
    dest = Path(__file__).resolve().parent / "icon.ico"
    write_icon(dest)
    print(f"Wrote {dest} ({dest.stat().st_size} bytes)")
