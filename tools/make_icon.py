"""生成 CTMD 的图标（纯标准库，不需要 Pillow）。

用法：python tools/make_icon.py
产物：
    assets/ctmd.ico（64x64，PNG-in-ICO，Windows Vista+ 原生支持）
    assets/ctmd.png（256x256，X11 / macOS 用 iconphoto 设置窗口图标）
"""

import math
import struct
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "ctmd.ico"
OUT_PNG = ROOT / "assets" / "ctmd.png"

SIZE = 64          # ico 用的尺寸（保持原样，Windows 资源里就是这么大）
PNG_SIZE = 256     # png 用的尺寸
BG_TOP = (47, 111, 235)      # #2f6feb
BG_BOT = (30, 64, 175)       # #1e40af
FG = (255, 255, 255)
RADIUS = 15.0

# 5x7 点阵里的字母 C
GLYPH = [
    "01110",
    "10001",
    "10000",
    "10000",
    "10000",
    "10001",
    "01110",
]
SCALE = 5


def _geom(size: int):
    """按尺寸等比算出字形缩放、圆角半径与字形左上角。size=64 时与原常量一致。"""
    k = size / float(SIZE)
    scale = max(1, int(round(SCALE * k)))
    gw = len(GLYPH[0]) * scale
    gh = len(GLYPH) * scale
    return scale, gw, gh, (size - gw) // 2, (size - gh) // 2, RADIUS * k


def _round_alpha(x: float, y: float, size: int, radius: float) -> float:
    """圆角矩形的覆盖率（做一点抗锯齿）。"""
    cx = min(max(x, radius), size - 1 - radius)
    cy = min(max(y, radius), size - 1 - radius)
    d = math.hypot(x - cx, y - cy)
    return max(0.0, min(1.0, radius - d + 0.5))


def _in_glyph(x: int, y: int, scale: int, gw: int, gh: int, gx: int, gy: int) -> bool:
    px, py = x - gx, y - gy
    if not (0 <= px < gw and 0 <= py < gh):
        return False
    return GLYPH[py // scale][px // scale] == "1"


def _rows(size: int = SIZE):
    scale, gw, gh, gx, gy, radius = _geom(size)
    rows = []
    for y in range(size):
        t = y / (size - 1)
        bg = tuple(int(BG_TOP[i] + (BG_BOT[i] - BG_TOP[i]) * t) for i in range(3))
        row = []
        for x in range(size):
            a = _round_alpha(x + 0.5, y + 0.5, size, radius)
            if a <= 0:
                row.append((0, 0, 0, 0))
                continue
            if _in_glyph(x, y, scale, gw, gh, gx, gy):
                row.append((*FG, int(255 * a)))
            else:
                row.append((*bg, int(255 * a)))
        rows.append(row)
    return rows


def png_bytes(rows, size: int = SIZE) -> bytes:
    raw = b"".join(b"\x00" + b"".join(bytes(px) for px in row) for row in rows)

    def chunk(tag: bytes, data: bytes) -> bytes:
        body = tag + data
        return struct.pack(">I", len(data)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)

    ihdr = struct.pack(">IIBBBBB", size, size, 8, 6, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b""))


def ico_file(path: "str | Path" = OUT, size: int = SIZE) -> Path:
    """写一个 PNG-in-ICO。"""
    path = Path(path)
    png = png_bytes(_rows(size), size)
    header = struct.pack("<HHH", 0, 1, 1)                     # reserved, type=1(icon), count
    entry = struct.pack("<BBBBHHII", size, size, 0, 0, 1, 32, len(png), 6 + 16)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(header + entry + png)
    return path


def png_file(path: "str | Path" = OUT_PNG, size: int = PNG_SIZE) -> Path:
    """写一个 RGBA PNG（任意尺寸）。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(png_bytes(_rows(size), size))
    return path


def main() -> None:
    ico = ico_file(OUT, SIZE)
    png = png_file(OUT_PNG, PNG_SIZE)
    print(f"✓ {ico}（{ico.stat().st_size} 字节，{SIZE}x{SIZE}）")
    print(f"✓ {png}（{png.stat().st_size} 字节，{PNG_SIZE}x{PNG_SIZE}）")


if __name__ == "__main__":
    main()
