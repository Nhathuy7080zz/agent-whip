from __future__ import annotations

from collections import deque
import ctypes
from ctypes import wintypes
from dataclasses import dataclass
import io
import math
from pathlib import Path
import random
import struct
import sys
import threading
import time
import tkinter as tk
import urllib.request
import wave
import winsound

try:
    from PIL import Image, ImageChops, ImageDraw, ImageFilter
except ImportError:
    print("Thiếu thư viện Pillow. Chạy lệnh: pip install pillow")
    sys.exit(1)

WIN_SIZE = 640
SSAA = 2
FRAME_MS = 16

WHIP_SEGMENTS = 16
WHIP_SEG_LEN = 17.5
WHIP_HANDLE_LEN = 112.0

ASSETS_DIR = Path(__file__).resolve().parent / "assets"
CENSER_URL = "https://baolongbrass.com/Uploads/images/avatar/lu-dong-dep.png"
STICKS_URL = (
    "https://bizweb.dktcdn.net/thumb/1024x1024/100/436/707/products/"
    "huong-van-cat0317-copy-2-a9c4d775-0d45-4120-9957-84a326761b90-"
    "3352c910-5522-48da-af7c-f698105cae11.jpg?v=1734436686983"
)
WOODFISH_URL = (
    "https://shophoanhy.com/uploads/shops/mo-tung-kinh/"
    "mat-ben-mo-tung-kinh-go-mit-9cm.jpg"
)
USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
)

# Win32 constants
GWL_EXSTYLE = -20
WS_EX_LAYERED = 0x00080000
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
GA_ROOT = 2

HWND_TOPMOST = -1
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
SWP_FRAMECHANGED = 0x0020
SW_HIDE = 0
SW_SHOWNOACTIVATE = 4

BI_RGB = 0
DIB_RGB_COLORS = 0
AC_SRC_OVER = 0x00
AC_SRC_ALPHA = 0x01
ULW_ALPHA = 0x02

MOD_CONTROL = 0x0002
MOD_NOREPEAT = 0x4000
WM_HOTKEY = 0x0312
WM_QUIT = 0x0012
VK_CONTROL = 0x11

HOTKEY_SPECS: tuple[tuple[int, int, str], ...] = (
    (1, 0x31, "whip"),         # Ctrl + 1
    (2, 0x32, "incense"),      # Ctrl + 2
    (3, 0x33, "woodfish"),     # Ctrl + 3
    (4, 0x34, "toggle_hide"),  # Ctrl + 4
    (5, 0x30, "quit"),         # Ctrl + 0
    (11, 0x61, "whip"),        # Ctrl + Numpad 1
    (12, 0x62, "incense"),     # Ctrl + Numpad 2
    (13, 0x63, "woodfish"),    # Ctrl + Numpad 3
    (14, 0x64, "toggle_hide"), # Ctrl + Numpad 4
    (15, 0x60, "quit"),        # Ctrl + Numpad 0
)

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)


class POINT(ctypes.Structure):
    _fields_ = [("x", wintypes.LONG), ("y", wintypes.LONG)]


class SIZE(ctypes.Structure):
    _fields_ = [("cx", wintypes.LONG), ("cy", wintypes.LONG)]


class BLENDFUNCTION(ctypes.Structure):
    _fields_ = [
        ("BlendOp", ctypes.c_ubyte),
        ("BlendFlags", ctypes.c_ubyte),
        ("SourceConstantAlpha", ctypes.c_ubyte),
        ("AlphaFormat", ctypes.c_ubyte),
    ]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [
        ("bmiHeader", BITMAPINFOHEADER),
        ("bmiColors", wintypes.DWORD * 3),
    ]


_GetWindowLongPtrW = getattr(user32, "GetWindowLongPtrW", user32.GetWindowLongW)
_SetWindowLongPtrW = getattr(user32, "SetWindowLongPtrW", user32.SetWindowLongW)
_GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
_GetWindowLongPtrW.restype = ctypes.c_ssize_t
_SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
_SetWindowLongPtrW.restype = ctypes.c_ssize_t

user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetAncestor.restype = wintypes.HWND
user32.GetDC.argtypes = [wintypes.HWND]
user32.GetDC.restype = wintypes.HDC
user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HDC]
user32.ReleaseDC.restype = ctypes.c_int
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.ShowWindow.restype = wintypes.BOOL
user32.SetWindowPos.argtypes = [
    wintypes.HWND, wintypes.HWND, ctypes.c_int, ctypes.c_int,
    ctypes.c_int, ctypes.c_int, wintypes.UINT,
]
user32.SetWindowPos.restype = wintypes.BOOL
user32.UpdateLayeredWindow.argtypes = [
    wintypes.HWND, wintypes.HDC, ctypes.POINTER(POINT), ctypes.POINTER(SIZE),
    wintypes.HDC, ctypes.POINTER(POINT), wintypes.COLORREF,
    ctypes.POINTER(BLENDFUNCTION), wintypes.DWORD,
]
user32.UpdateLayeredWindow.restype = wintypes.BOOL
user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
user32.RegisterHotKey.restype = wintypes.BOOL
user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
user32.UnregisterHotKey.restype = wintypes.BOOL
user32.GetMessageW.argtypes = [
    ctypes.POINTER(wintypes.MSG), wintypes.HWND, wintypes.UINT, wintypes.UINT,
]
user32.GetMessageW.restype = ctypes.c_int
user32.PostThreadMessageW.argtypes = [
    wintypes.DWORD, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM,
]
user32.PostThreadMessageW.restype = wintypes.BOOL
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short

gdi32.CreateCompatibleDC.argtypes = [wintypes.HDC]
gdi32.CreateCompatibleDC.restype = wintypes.HDC
gdi32.DeleteDC.argtypes = [wintypes.HDC]
gdi32.DeleteDC.restype = wintypes.BOOL
gdi32.CreateDIBSection.argtypes = [
    wintypes.HDC, ctypes.POINTER(BITMAPINFO), wintypes.UINT,
    ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD,
]
gdi32.CreateDIBSection.restype = wintypes.HBITMAP
gdi32.SelectObject.argtypes = [wintypes.HDC, wintypes.HGDIOBJ]
gdi32.SelectObject.restype = wintypes.HGDIOBJ
gdi32.DeleteObject.argtypes = [wintypes.HGDIOBJ]
gdi32.DeleteObject.restype = wintypes.BOOL
kernel32.GetCurrentThreadId.argtypes = []
kernel32.GetCurrentThreadId.restype = wintypes.DWORD


@dataclass(slots=True)
class SmokeNode:
    x: float
    y: float
    vx: float
    vy: float
    phase: float
    age: int = 0
    max_age: int = 72


@dataclass(slots=True)
class Spark:
    x: float
    y: float
    vx: float
    vy: float
    color: tuple[int, int, int]
    width: float = 2.6
    age: int = 0
    max_age: int = 16


@dataclass(slots=True)
class Shockwave:
    x: float
    y: float
    color: tuple[int, int, int]
    radius: float = 10.0
    max_radius: float = 82.0
    speed: float = 6.5


@dataclass(slots=True)
class FlashBurst:
    x: float
    y: float
    angle: float
    age: int = 0
    max_age: int = 7


def _make_wav(samples: list[float], sample_rate: int = 22050) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        pcm = bytearray()
        for sample in samples:
            clamped = max(-1.0, min(1.0, sample))
            pcm.extend(struct.pack("<h", int(clamped * 32767)))
        wf.writeframes(bytes(pcm))
    return buf.getvalue()


def _build_whip_sound() -> bytes:
    rate = 22050
    total = int(rate * 0.17)
    samples: list[float] = []
    rng = random.Random(42)
    for i in range(total):
        t = i / rate
        if t < 0.068:
            env = (t / 0.068) ** 1.9 * 0.28
            val = (
                rng.uniform(-1.0, 1.0) * 0.65
                + math.sin(2 * math.pi * (280 + t * 4600) * t) * 0.35
            ) * env
        else:
            dt = t - 0.068
            env = math.exp(-dt * 44.0)
            val = (
                rng.uniform(-1.0, 1.0) * 0.88
                + math.sin(2 * math.pi * 1750 * dt) * 0.12
            ) * env
        samples.append(val)
    return _make_wav(samples, rate)


def _build_chime_sound() -> bytes:
    rate = 22050
    total = int(rate * 0.65)
    samples: list[float] = []
    for i in range(total):
        t = i / rate
        env = math.exp(-t * 4.8) * (1.0 - math.exp(-t * 150.0))
        val = (
            math.sin(2 * math.pi * 528 * t) * 0.55
            + math.sin(2 * math.pi * 1056 * t) * 0.26
            + math.sin(2 * math.pi * 1584 * t) * 0.14
        ) * env * 0.55
        samples.append(val)
    return _make_wav(samples, rate)


def _build_woodfish_sound() -> bytes:
    rate = 22050
    total = int(rate * 0.24)
    samples: list[float] = []
    rng = random.Random(7)
    for i in range(total):
        t = i / rate
        attack = 1.0 - math.exp(-t * 950.0)
        click = rng.uniform(-1.0, 1.0) * math.exp(-t * 340.0) * 0.32
        f0 = 470.0 + 38.0 * math.exp(-t * 85.0)
        body1 = math.sin(2 * math.pi * f0 * t) * math.exp(-t * 23.0) * 0.68
        body2 = math.sin(2 * math.pi * 930.0 * t) * math.exp(-t * 46.0) * 0.26
        body3 = math.sin(2 * math.pi * 1540.0 * t) * math.exp(-t * 78.0) * 0.11
        samples.append((body1 + body2 + body3 + click) * attack * 0.9)
    return _make_wav(samples, rate)


def _enable_dpi_awareness() -> None:
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (AttributeError, OSError):
        pass


def _download_bytes(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=12) as resp:
        return resp.read()


def _has_real_transparency(img: Image.Image) -> bool:
    """Kiểm tra ảnh đã được tách nền sẵn hay chưa để tránh flood-fill làm lẹm chi tiết."""
    if img.mode not in ("RGBA", "LA", "PA"):
        return False
    alpha = img.convert("RGBA").getchannel("A")
    lo, _ = alpha.getextrema()
    if lo > 25:
        return False
    hist = alpha.histogram()
    transparent_px = sum(hist[:30])
    return transparent_px > (img.width * img.height * 0.08)


def _feather_alpha_edges(rgba: Image.Image, radius: float = 0.7) -> Image.Image:
    """Làm mềm nhẹ mép alpha để loại bỏ răng cưa mà không làm mờ phần ruột ảnh."""
    r, g, b, a = rgba.split()
    blurred = a.filter(ImageFilter.GaussianBlur(radius=radius))
    # Chỉ làm mềm tại ranh giới; giữ nguyên độ đặc ở vùng bên trong
    soft = ImageChops.darker(a, blurred)
    return Image.merge("RGBA", (r, g, b, soft))


def _flood_remove_bg_from_corners(
    img: Image.Image,
    *,
    color_tol: float,
    min_luma: int,
    max_chroma: int,
) -> Image.Image:
    """Tách nền sáng từ viền bằng khoảng cách màu so với góc ảnh, giữ nguyên vùng sáng bên trong vật thể."""
    rgba = img.convert("RGBA")
    w, h = rgba.size
    px = rgba.load()

    corners = (px[0, 0], px[w - 1, 0], px[0, h - 1], px[w - 1, h - 1])
    bg_r = sum(c[0] for c in corners) / 4.0
    bg_g = sum(c[1] for c in corners) / 4.0
    bg_b = sum(c[2] for c in corners) / 4.0
    tol_sq = color_tol * color_tol

    visited = bytearray(w * h)
    queue: deque[tuple[int, int]] = deque()

    def _is_bg(x: int, y: int) -> bool:
        r, g, b, a = px[x, y]
        if a < 25:
            return True
        hi = max(r, g, b)
        lo = min(r, g, b)
        if lo < min_luma or (hi - lo) > max_chroma:
            return False
        dr, dg, db = r - bg_r, g - bg_g, b - bg_b
        return (dr * dr + dg * dg + db * db) <= tol_sq

    for x in range(w):
        for y in (0, h - 1):
            idx = y * w + x
            if not visited[idx] and _is_bg(x, y):
                visited[idx] = 1
                queue.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            idx = y * w + x
            if not visited[idx] and _is_bg(x, y):
                visited[idx] = 1
                queue.append((x, y))

    while queue:
        cx, cy = queue.popleft()
        px[cx, cy] = (0, 0, 0, 0)
        for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
            if 0 <= nx < w and 0 <= ny < h:
                idx = ny * w + nx
                if not visited[idx] and _is_bg(nx, ny):
                    visited[idx] = 1
                    queue.append((nx, ny))

    # Khử viền sáng bán trong suốt đúng 1px sát biên bằng alpha mềm (không xóa cứng)
    soft_tol_sq = (color_tol * 2.1) ** 2
    for y in range(1, h - 1):
        for x in range(1, w - 1):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            if (
                px[x - 1, y][3] == 0
                or px[x + 1, y][3] == 0
                or px[x, y - 1][3] == 0
                or px[x, y + 1][3] == 0
            ):
                dr, dg, db = r - bg_r, g - bg_g, b - bg_b
                d_sq = dr * dr + dg * dg + db * db
                if d_sq < soft_tol_sq:
                    ratio = math.sqrt(d_sq) / (color_tol * 2.1)
                    new_a = max(0, min(255, int(ratio * 255)))
                    px[x, y] = (r, g, b, new_a)

    return _feather_alpha_edges(rgba, radius=0.65)


def _remove_dark_bg_soft(img: Image.Image) -> Image.Image:
    """Tách nền đen của bó nhang bằng flood-fill từ biên + alpha mượt quanh mép thân nhang."""
    rgba = img.convert("RGBA")
    w, h = rgba.size
    px = rgba.load()
    visited = bytearray(w * h)
    queue: deque[tuple[int, int]] = deque()

    def _is_dark(x: int, y: int) -> bool:
        r, g, b, _ = px[x, y]
        return max(r, g, b) <= 36

    for x in range(w):
        for y in (0, h - 1):
            idx = y * w + x
            if not visited[idx] and _is_dark(x, y):
                visited[idx] = 1
                queue.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            idx = y * w + x
            if not visited[idx] and _is_dark(x, y):
                visited[idx] = 1
                queue.append((x, y))

    while queue:
        cx, cy = queue.popleft()
        px[cx, cy] = (0, 0, 0, 0)
        for nx, ny in ((cx + 1, cy), (cx - 1, cy), (cx, cy + 1), (cx, cy - 1)):
            if 0 <= nx < w and 0 <= ny < h:
                idx = ny * w + nx
                if not visited[idx] and _is_dark(nx, ny):
                    visited[idx] = 1
                    queue.append((nx, ny))

    # Làm mượt các pixel nửa tối sát nền đen để biên que nhang mịn
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            hi = max(r, g, b)
            if hi < 58:
                new_a = max(0, min(255, int((hi - 20) * 6.7)))
                px[x, y] = (r, g, b, new_a)

    return _feather_alpha_edges(rgba, radius=0.55)


def _resize_to_width(img: Image.Image, width: int) -> Image.Image:
    ratio = width / max(1, img.width)
    height = max(1, int(round(img.height * ratio)))
    return img.resize((width, height), Image.Resampling.LANCZOS)


def _resize_to_height(img: Image.Image, height: int) -> Image.Image:
    ratio = height / max(1, img.height)
    width = max(1, int(round(img.width * ratio)))
    return img.resize((width, height), Image.Resampling.LANCZOS)


def _add_soft_shadow(img: Image.Image, offset: tuple[int, int] = (0, 8), blur: float = 9.0) -> Image.Image:
    pad = int(blur * 2.5) + max(abs(offset[0]), abs(offset[1]))
    out = Image.new("RGBA", (img.width + pad * 2, img.height + pad * 2), (0, 0, 0, 0))
    alpha = img.getchannel("A")
    shadow_alpha = alpha.point(lambda p: int(p * 0.34)).filter(ImageFilter.GaussianBlur(blur))
    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    shadow.putalpha(shadow_alpha)
    out.alpha_composite(shadow, (pad + offset[0], pad + offset[1]))
    out.alpha_composite(img, (pad, pad))
    return out


def _load_or_prepare_incense() -> Image.Image | None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    # Ưu tiên ảnh người dùng tự đặt nếu có
    custom = ASSETS_DIR / "incense_custom.png"
    if custom.exists():
        img = Image.open(custom).convert("RGBA")
        return _resize_to_height(img, 320) if img.height > 340 else img

    cached = ASSETS_DIR / "incense_v2.png"
    if cached.exists():
        img = Image.open(cached).convert("RGBA")
        return _resize_to_height(img, 320) if img.height > 340 else img

    try:
        censer_raw = Image.open(io.BytesIO(_download_bytes(CENSER_URL)))
        if _has_real_transparency(censer_raw):
            # Giữ nguyên kênh alpha gốc — tuyệt đối không flood-fill làm lẹm ánh đồng
            censer = censer_raw.convert("RGBA")
        else:
            censer = _flood_remove_bg_from_corners(
                censer_raw, color_tol=20.0, min_luma=238, max_chroma=18
            )
        bbox = censer.getbbox()
        if bbox:
            censer = censer.crop(bbox)
        censer = _resize_to_width(censer, 206)

        sticks_raw = Image.open(io.BytesIO(_download_bytes(STICKS_URL)))
        sw, sh = sticks_raw.size
        sticks_crop = sticks_raw.crop(
            (int(sw * 0.17), int(sh * 0.24), int(sw * 0.83), int(sh * 0.96))
        )
        sticks = _remove_dark_bg_soft(sticks_crop)
        sbbox = sticks.getbbox()
        if sbbox:
            sticks = sticks.crop(sbbox)
        sticks = _resize_to_height(sticks, 204)

        out_w = max(censer.width, sticks.width) + 20
        overlap = int(censer.height * 0.34)
        out_h = sticks.height + censer.height - overlap + 16
        composite = Image.new("RGBA", (out_w, out_h), (0, 0, 0, 0))
        composite.alpha_composite(sticks, ((out_w - sticks.width) // 2, 8))
        composite.alpha_composite(
            censer, ((out_w - censer.width) // 2, sticks.height - overlap + 8)
        )
        composite.save(cached)
        return composite
    except Exception as exc:
        print(f"[!] Không tải được ảnh nhang thật ({exc}).")
        return None


def _load_or_prepare_woodfish() -> Image.Image | None:
    ASSETS_DIR.mkdir(parents=True, exist_ok=True)
    custom = ASSETS_DIR / "woodfish_custom.png"
    if custom.exists():
        img = Image.open(custom).convert("RGBA")
        return _resize_to_width(img, 224) if img.width > 240 else img

    cached = ASSETS_DIR / "woodfish_v2.png"
    if cached.exists():
        img = Image.open(cached).convert("RGBA")
        return _resize_to_width(img, 224) if img.width > 240 else img

    try:
        raw = Image.open(io.BytesIO(_download_bytes(WOODFISH_URL)))
        if _has_real_transparency(raw):
            cut = raw.convert("RGBA")
        else:
            w, h = raw.size
            cropped = raw.crop(
                (int(w * 0.06), int(h * 0.22), int(w * 0.90), int(h * 0.77))
            )
            cut = _flood_remove_bg_from_corners(
                cropped, color_tol=38.0, min_luma=210, max_chroma=30
            )
        bbox = cut.getbbox()
        if bbox:
            cut = cut.crop(bbox)
        resized = _resize_to_width(cut, 224)
        resized.save(cached)
        return resized
    except Exception as exc:
        print(f"[!] Không tải được ảnh mõ thật ({exc}).")
        return None


def _detect_incense_tips(img: Image.Image, count: int = 5) -> list[tuple[float, float]]:
    rgba = img.convert("RGBA")
    w, h = rgba.size
    px = rgba.load()
    cx, cy = w / 2.0, h / 2.0
    x_start = int(w * 0.18)
    x_end = int(w * 0.82)
    step = max(1, (x_end - x_start) // count)
    tips: list[tuple[float, float]] = []
    for i in range(count):
        col_x = x_start + int((i + 0.5) * step)
        best: tuple[int, int] | None = None
        for y in range(0, int(h * 0.36)):
            for dx in range(-4, 5):
                xx = max(0, min(w - 1, col_x + dx))
                if px[xx, y][3] > 180:
                    best = (xx, y)
                    break
            if best is not None:
                break
        if best is not None:
            tips.append((best[0] - cx, best[1] - cy))
    return tips or [(-34.0, -cy + 16.0), (0.0, -cy + 10.0), (34.0, -cy + 16.0)]


def _chaikin(points: list[tuple[float, float]], iterations: int = 2) -> list[tuple[float, float]]:
    """Làm cong mượt chuỗi điểm bằng thuật toán Chaikin giữ cố định 2 đầu mút."""
    pts = points
    for _ in range(iterations):
        if len(pts) < 3:
            break
        nxt: list[tuple[float, float]] = [pts[0]]
        for i in range(len(pts) - 1):
            x0, y0 = pts[i]
            x1, y1 = pts[i + 1]
            nxt.append((x0 * 0.75 + x1 * 0.25, y0 * 0.75 + y1 * 0.25))
            nxt.append((x0 * 0.25 + x1 * 0.75, y0 * 0.25 + y1 * 0.75))
        nxt.append(pts[-1])
        pts = nxt
    return pts


def _draw_round_line(
    draw: ImageDraw.ImageDraw,
    pts: list[tuple[float, float]],
    fill: tuple[int, int, int, int],
    width: float,
) -> None:
    if len(pts) < 2 or width <= 0:
        return
    w_int = max(1, int(round(width)))
    draw.line(pts, fill=fill, width=w_int, joint="curve")
    r = width * 0.5
    if r >= 1.2:
        for px, py in (pts[0], pts[-1]):
            draw.ellipse((px - r, py - r, px + r, py + r), fill=fill)


class LayeredRenderer:
    """Đẩy buffer Pillow RGBA trực tiếp lên Win32 UpdateLayeredWindow với per-pixel alpha."""

    def __init__(self, hwnd: int, width: int, height: int) -> None:
        self._hwnd = hwnd
        self._width = width
        self._height = height
        self._screen_dc = user32.GetDC(None)
        self._mem_dc = gdi32.CreateCompatibleDC(self._screen_dc)

        bmi = BITMAPINFO()
        bmi.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.bmiHeader.biWidth = width
        bmi.bmiHeader.biHeight = -height  # Top-down DIB
        bmi.bmiHeader.biPlanes = 1
        bmi.bmiHeader.biBitCount = 32
        bmi.bmiHeader.biCompression = BI_RGB

        self._bits_ptr = ctypes.c_void_p()
        self._hbitmap = gdi32.CreateDIBSection(
            self._mem_dc,
            ctypes.byref(bmi),
            DIB_RGB_COLORS,
            ctypes.byref(self._bits_ptr),
            None,
            0,
        )
        if not self._hbitmap or not self._bits_ptr.value:
            raise OSError("Không thể tạo DIBSection 32-bit.")

        self._old_obj = gdi32.SelectObject(self._mem_dc, self._hbitmap)
        self._size = SIZE(width, height)
        self._src_pt = POINT(0, 0)
        self._blend = BLENDFUNCTION(AC_SRC_OVER, 0, 255, AC_SRC_ALPHA)

    def present(self, rgba_img: Image.Image, win_x: int, win_y: int) -> None:
        # Premultiply RGB với alpha ở tốc độ C qua ImageChops.multiply rồi xuất BGRA
        r, g, b, a = rgba_img.split()
        r = ImageChops.multiply(r, a)
        g = ImageChops.multiply(g, a)
        b = ImageChops.multiply(b, a)
        bgra = Image.merge("RGBA", (b, g, r, a)).tobytes()

        ctypes.memmove(self._bits_ptr.value, bgra, len(bgra))
        dst_pt = POINT(int(win_x), int(win_y))
        user32.UpdateLayeredWindow(
            self._hwnd,
            self._screen_dc,
            ctypes.byref(dst_pt),
            ctypes.byref(self._size),
            self._mem_dc,
            ctypes.byref(self._src_pt),
            0,
            ctypes.byref(self._blend),
            ULW_ALPHA,
        )

    def close(self) -> None:
        if self._mem_dc:
            if self._old_obj:
                gdi32.SelectObject(self._mem_dc, self._old_obj)
            if self._hbitmap:
                gdi32.DeleteObject(self._hbitmap)
            gdi32.DeleteDC(self._mem_dc)
            self._mem_dc = 0
        if self._screen_dc:
            user32.ReleaseDC(None, self._screen_dc)
            self._screen_dc = 0


class AgentRitualOverlay:
    """Overlay per-pixel alpha khử răng cưa 2x SSAA: Roi da, Lư nhang ảnh thật, Mõ gỗ ảnh thật."""

    def __init__(self, root: tk.Tk) -> None:
        self._root = root
        self._screen_w = root.winfo_screenwidth()
        self._screen_h = root.winfo_screenheight()

        root.title("Agent Ritual Overlay")
        root.overrideredirect(True)
        root.geometry(f"{WIN_SIZE}x{WIN_SIZE}+0+0")
        root.update_idletasks()

        self._hwnd = user32.GetAncestor(root.winfo_id(), GA_ROOT) or root.winfo_id()
        ex_style = _GetWindowLongPtrW(self._hwnd, GWL_EXSTYLE)
        _SetWindowLongPtrW(
            self._hwnd,
            GWL_EXSTYLE,
            ex_style | WS_EX_LAYERED | WS_EX_TOPMOST | WS_EX_TOOLWINDOW,
        )
        user32.SetWindowPos(
            self._hwnd,
            HWND_TOPMOST,
            0, 0, 0, 0,
            SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE | SWP_FRAMECHANGED,
        )

        self._renderer = LayeredRenderer(self._hwnd, WIN_SIZE, WIN_SIZE)
        self._sounds = {
            "whip": _build_whip_sound(),
            "incense": _build_chime_sound(),
            "woodfish": _build_woodfish_sound(),
        }

        self._mode = "whip"
        self._hidden = False
        self._dirty = True
        self._tick = 0

        self._tool_x = self._screen_w * 0.70
        self._tool_y = self._screen_h * 0.48
        self._handle_angle = -0.58
        self._lash_dx = 0.0
        self._lash_dy = 0.0

        self._dragging = False
        self._last_x = 0.0
        self._last_y = 0.0
        self._moved_dist = 0.0
        self._last_vy = 0.0
        self._last_trigger = 0.0

        # Chốt chống nảy nhiều lần cho roi
        self._whip_armed = True
        self._post_crack_damp = 0
        self._lash_ticks = 0
        self._pray_ticks = 0
        self._knock_ticks = 0

        # Vật lý dây roi
        self._nodes: list[list[float]] = []
        self._prev_nodes: list[list[float]] = []
        self._tip_trail: deque[tuple[float, float]] = deque(maxlen=8)
        self._reset_whip_chain()

        # Ảnh thật (giữ nguyên RGBA mượt, không cắt cứng alpha)
        self._incense_base: Image.Image | None = None
        self._incense_frames: dict[int, Image.Image] = {}
        self._incense_tips: list[tuple[float, float]] = []
        self._woodfish_frames: list[Image.Image] = []
        self._prepare_sprites()

        self._smoke_trails: list[list[SmokeNode]] = [
            [] for _ in range(max(3, len(self._incense_tips)))
        ]
        self._sparks: list[Spark] = []
        self._waves: list[Shockwave] = []
        self._flashes: list[FlashBurst] = []

        self._hotkey_thread_id: int = 0
        self._fallback_hotkeys: list[tuple[int, str]] = []
        self._fallback_pressed: set[int] = set()

        root.bind("<ButtonPress-1>", self._on_press)
        root.bind("<B1-Motion>", self._on_drag)
        root.bind("<ButtonRelease-1>", self._on_release)

        self._start_global_hotkeys()
        self._loop()

    def _prepare_sprites(self) -> None:
        incense_img = _load_or_prepare_incense()
        if incense_img is not None:
            self._incense_tips = _detect_incense_tips(incense_img, count=5)
            with_shadow = _add_soft_shadow(incense_img, offset=(0, 8), blur=8.0)
            self._incense_base = with_shadow
            for deg in range(-16, 17, 2):
                self._incense_frames[deg] = with_shadow.rotate(
                    deg, resample=Image.Resampling.BICUBIC, expand=True
                )

        woodfish_img = _load_or_prepare_woodfish()
        if woodfish_img is not None:
            scales = ((1.0, 1.0), (1.06, 0.91), (1.03, 0.96), (0.98, 1.03))
            for sx, sy in scales:
                nw = max(1, int(round(woodfish_img.width * sx)))
                nh = max(1, int(round(woodfish_img.height * sy)))
                scaled = woodfish_img.resize((nw, nh), Image.Resampling.LANCZOS)
                self._woodfish_frames.append(_add_soft_shadow(scaled, offset=(0, 7), blur=7.0))

    def _start_global_hotkeys(self) -> None:
        action_by_id = {hk_id: action for hk_id, _, action in HOTKEY_SPECS}

        def _hotkey_loop() -> None:
            self._hotkey_thread_id = kernel32.GetCurrentThreadId()
            registered: list[int] = []
            for hk_id, vk, action in HOTKEY_SPECS:
                if user32.RegisterHotKey(None, hk_id, MOD_CONTROL | MOD_NOREPEAT, vk):
                    registered.append(hk_id)
                else:
                    self._fallback_hotkeys.append((vk, action))

            msg = wintypes.MSG()
            while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
                if msg.message == WM_HOTKEY:
                    action = action_by_id.get(int(msg.wParam))
                    if action:
                        try:
                            self._root.after(0, lambda act=action: self._handle_action(act))
                        except tk.TclError:
                            break

            for hk_id in registered:
                user32.UnregisterHotKey(None, hk_id)

        threading.Thread(target=_hotkey_loop, daemon=True).start()

    def _poll_fallback_hotkeys(self) -> None:
        if not self._fallback_hotkeys:
            return
        ctrl_down = bool(user32.GetAsyncKeyState(VK_CONTROL) & 0x8000)
        for vk, action in self._fallback_hotkeys:
            key_down = bool(user32.GetAsyncKeyState(vk) & 0x8000)
            if ctrl_down and key_down:
                if vk not in self._fallback_pressed:
                    self._fallback_pressed.add(vk)
                    self._handle_action(action)
            else:
                self._fallback_pressed.discard(vk)

    def _shutdown(self) -> None:
        if self._hotkey_thread_id:
            user32.PostThreadMessageW(self._hotkey_thread_id, WM_QUIT, 0, 0)
        self._renderer.close()
        self._root.destroy()

    def _handle_action(self, action: str) -> None:
        if action == "quit":
            self._shutdown()
            return
        if action == "toggle_hide":
            self._hidden = not self._hidden
            user32.ShowWindow(self._hwnd, SW_HIDE if self._hidden else SW_SHOWNOACTIVATE)
            if not self._hidden:
                self._dirty = True
            return

        if self._hidden:
            self._hidden = False
            user32.ShowWindow(self._hwnd, SW_SHOWNOACTIVATE)
        self._set_mode(action)

    def _whip_handle_coords(self) -> tuple[float, float, float, float]:
        hx = self._tool_x + self._lash_dx
        hy = self._tool_y + self._lash_dy
        tx = hx + math.cos(self._handle_angle) * WHIP_HANDLE_LEN
        ty = hy + math.sin(self._handle_angle) * WHIP_HANDLE_LEN
        return hx, hy, tx, ty

    def _reset_whip_chain(self) -> None:
        _, _, tx, ty = self._whip_handle_coords()
        self._nodes = [[tx + i * 2.5, ty + i * WHIP_SEG_LEN] for i in range(WHIP_SEGMENTS)]
        self._prev_nodes = [node.copy() for node in self._nodes]
        self._tip_trail.clear()
        self._whip_armed = True
        self._post_crack_damp = 0

    def _play_sound(self, key: str) -> None:
        def _worker() -> None:
            try:
                winsound.PlaySound(self._sounds[key], winsound.SND_MEMORY)
            except RuntimeError:
                pass

        threading.Thread(target=_worker, daemon=True).start()

    def _set_mode(self, mode: str) -> None:
        if mode == self._mode:
            return
        self._mode = mode
        self._lash_ticks = 0
        self._pray_ticks = 0
        self._knock_ticks = 0
        self._lash_dx = 0.0
        self._lash_dy = 0.0
        self._dirty = True
        for trail in self._smoke_trails:
            trail.clear()
        if mode == "whip":
            self._handle_angle = -0.58
            self._reset_whip_chain()

    def _on_press(self, event: tk.Event) -> None:
        sx, sy = float(event.x_root), float(event.y_root)
        # Bỏ qua nếu bấm nhầm vào vệt khói quá xa lư hương
        if self._mode == "incense":
            if abs(sx - self._tool_x) > 130 or abs(sy - self._tool_y) > 195:
                return
        self._dragging = True
        self._last_x = sx
        self._last_y = sy
        self._moved_dist = 0.0
        self._last_vy = 0.0
        self._dirty = True

    def _on_drag(self, event: tk.Event) -> None:
        if not self._dragging:
            return
        x, y = float(event.x_root), float(event.y_root)
        dx, dy = x - self._last_x, y - self._last_y
        self._tool_x += dx
        self._tool_y += dy
        self._moved_dist += math.hypot(dx, dy)
        self._dirty = True

        if self._mode == "whip" and math.hypot(dx, dy) > 2.5:
            target_angle = math.atan2(dy, dx)
            diff = math.atan2(
                math.sin(target_angle - self._handle_angle),
                math.cos(target_angle - self._handle_angle),
            )
            self._handle_angle += diff * 0.42
        elif self._mode == "incense":
            if abs(dy) > 16.0 and (dy * self._last_vy < 0):
                self._trigger_pray()

        self._last_x, self._last_y = x, y
        self._last_vy = dy

    def _on_release(self, _event: tk.Event) -> None:
        if not self._dragging:
            return
        self._dragging = False
        self._whip_armed = True
        self._dirty = True
        if self._moved_dist < 8.0:
            if self._mode == "whip" and self._lash_ticks == 0:
                self._lash_ticks = 24
            elif self._mode == "incense":
                self._trigger_pray()
            elif self._mode == "woodfish":
                self._trigger_knock()

    def _damp_whip_tail(self, retain: float = 0.20) -> None:
        """Hấp thụ xung lực ở đoạn đuôi roi ngay sau khi nổ để chặn hiện tượng nảy ngược."""
        for i in range(3, WHIP_SEGMENTS):
            x, y = self._nodes[i]
            px, py = self._prev_nodes[i]
            self._prev_nodes[i] = [x - (x - px) * retain, y - (y - py) * retain]

    def _trigger_whip_crack(self, x: float, y: float, *, from_click: bool = False) -> None:
        now = time.monotonic()
        if not from_click:
            if not self._whip_armed or (now - self._last_trigger < 0.45):
                return
        self._last_trigger = now
        self._whip_armed = False
        self._post_crack_damp = 12
        self._damp_whip_tail(retain=0.20)
        self._play_sound("whip")

        self._flashes.append(FlashBurst(x=x, y=y, angle=random.uniform(0.0, math.pi)))
        self._waves.append(
            Shockwave(x=x, y=y, color=(255, 206, 68), radius=10.0, max_radius=82.0, speed=7.2)
        )
        self._waves.append(
            Shockwave(x=x, y=y, color=(255, 92, 38), radius=6.0, max_radius=52.0, speed=5.8)
        )

        for _ in range(14):
            angle = random.uniform(0.0, math.tau)
            speed = random.uniform(5.5, 15.5)
            self._sparks.append(
                Spark(
                    x=x,
                    y=y,
                    vx=math.cos(angle) * speed,
                    vy=math.sin(angle) * speed,
                    color=random.choice(
                        ((255, 255, 255), (255, 242, 130), (255, 185, 30), (255, 95, 42))
                    ),
                    width=random.uniform(2.0, 3.2),
                    max_age=random.randint(11, 17),
                )
            )

    def _trigger_pray(self) -> None:
        now = time.monotonic()
        if now - self._last_trigger < 0.48:
            return
        self._last_trigger = now
        self._pray_ticks = 42
        self._play_sound("incense")

        self._waves.append(
            Shockwave(
                x=self._tool_x,
                y=self._tool_y - 95,
                color=(255, 215, 85),
                radius=16.0,
                max_radius=130.0,
                speed=4.0,
            )
        )
        self._waves.append(
            Shockwave(
                x=self._tool_x,
                y=self._tool_y - 95,
                color=(255, 165, 20),
                radius=8.0,
                max_radius=88.0,
                speed=3.2,
            )
        )
        for _ in range(14):
            angle = random.uniform(-math.pi * 0.9, -math.pi * 0.1)
            speed = random.uniform(1.8, 4.8)
            self._sparks.append(
                Spark(
                    x=self._tool_x + random.uniform(-42, 42),
                    y=self._tool_y - 132 + random.uniform(-12, 12),
                    vx=math.cos(angle) * speed,
                    vy=math.sin(angle) * speed - 1.1,
                    color=random.choice(((255, 246, 160), (255, 214, 80), (255, 178, 30))),
                    width=2.2,
                    max_age=random.randint(24, 35),
                )
            )

    def _trigger_knock(self) -> None:
        now = time.monotonic()
        if now - self._last_trigger < 0.11:
            return
        self._last_trigger = now
        self._knock_ticks = 14
        self._dirty = True

    def _step_whip(self) -> None:
        if self._lash_ticks > 0:
            step = 24 - self._lash_ticks
            if step < 7:
                ratio = step / 7.0
                self._handle_angle = -0.58 - ratio * 1.85
                self._lash_dx = ratio * 34.0
                self._lash_dy = -ratio * 30.0
            elif step < 12:
                ratio = (step - 7) / 5.0
                self._handle_angle = -2.43 + ratio * 2.95
                self._lash_dx = 34.0 - ratio * 84.0
                self._lash_dy = -30.0 + ratio * 46.0
                if step == 11:
                    end_x, end_y = self._nodes[-1]
                    self._trigger_whip_crack(end_x, end_y, from_click=True)
            else:
                # Thu tay êm để không tạo thêm cú giật thứ 2
                self._handle_angle += (-0.58 - self._handle_angle) * 0.18
                self._lash_dx *= 0.78
                self._lash_dy *= 0.78
            self._lash_ticks -= 1
            if self._lash_ticks == 0:
                self._lash_dx = 0.0
                self._lash_dy = 0.0
                self._whip_armed = True

        _, _, tx, ty = self._whip_handle_coords()
        self._nodes[0] = [tx, ty]
        self._prev_nodes[0] = [tx, ty]

        damping = 0.74 if self._post_crack_damp > 0 else 0.84
        if self._post_crack_damp > 0:
            self._post_crack_damp -= 1

        for i in range(1, WHIP_SEGMENTS):
            x, y = self._nodes[i]
            px, py = self._prev_nodes[i]
            vx = max(-58.0, min(58.0, (x - px) * damping))
            vy = max(-58.0, min(58.0, (y - py) * damping + 0.78))
            self._prev_nodes[i] = [x, y]
            self._nodes[i] = [x + vx, y + vy]

        for _ in range(7):
            self._nodes[0] = [tx, ty]
            for i in range(1, WHIP_SEGMENTS):
                x0, y0 = self._nodes[i - 1]
                x1, y1 = self._nodes[i]
                dx, dy = x1 - x0, y1 - y0
                dist = math.hypot(dx, dy) or 1e-6
                diff = (dist - WHIP_SEG_LEN) / dist
                if i == 1:
                    self._nodes[i][0] -= dx * diff
                    self._nodes[i][1] -= dy * diff
                else:
                    self._nodes[i - 1][0] += dx * diff * 0.32
                    self._nodes[i - 1][1] += dy * diff * 0.32
                    self._nodes[i][0] -= dx * diff * 0.68
                    self._nodes[i][1] -= dy * diff * 0.68

        end_x, end_y = self._nodes[-1]
        prev_x, prev_y = self._prev_nodes[-1]
        tip_speed = math.hypot(end_x - prev_x, end_y - prev_y)
        self._tip_trail.append((end_x, end_y))

        if self._dragging and self._lash_ticks == 0:
            if self._whip_armed and tip_speed > 38.0:
                self._trigger_whip_crack(end_x, end_y)
            elif not self._whip_armed and tip_speed < 12.0:
                self._whip_armed = True

    def _window_origin(self) -> tuple[int, int]:
        half = WIN_SIZE // 2
        if self._mode == "whip":
            hx, hy, _, _ = self._whip_handle_coords()
            ex, ey = self._nodes[-1]
            cx = (hx + ex) * 0.5
            cy = (hy + ey) * 0.5
            return int(round(cx - half)), int(round(cy - half))
        if self._mode == "incense":
            return int(round(self._tool_x - half)), int(round(self._tool_y - 95 - half))
        return int(round(self._tool_x + 35 - half)), int(round(self._tool_y - 15 - half))

    def _draw_whip_2x(self, draw: ImageDraw.ImageDraw, ox: float, oy: float) -> None:
        s = SSAA

        def pt(x: float, y: float) -> tuple[float, float]:
            return ((x - ox) * s, (y - oy) * s)

        hx, hy, tx, ty = self._whip_handle_coords()

        # Vệt gió mờ mượt sau đầu roi khi vung nhanh
        ex, ey = self._nodes[-1]
        px, py = self._prev_nodes[-1]
        if len(self._tip_trail) >= 4 and math.hypot(ex - px, ey - py) > 16.0:
            trail_pts = _chaikin([pt(x, y) for x, y in self._tip_trail], iterations=1)
            n = len(trail_pts)
            for i in range(n - 1):
                t = (i + 1) / n
                alpha = int(165 * (t ** 1.6))
                _draw_round_line(
                    draw,
                    [trail_pts[i], trail_pts[i + 1]],
                    (255, 224, 150, alpha),
                    width=(1.6 + 3.2 * t) * s,
                )

        # Thân roi da bện mượt (Chaikin + dải đa giác thuôn dần)
        n_thong = WHIP_SEGMENTS - 2
        smooth_center = _chaikin([(self._nodes[i][0], self._nodes[i][1]) for i in range(n_thong)], 2)
        m = len(smooth_center)
        left_outer: list[tuple[float, float]] = []
        right_outer: list[tuple[float, float]] = []
        left_inner: list[tuple[float, float]] = []
        right_inner: list[tuple[float, float]] = []
        shadow_left: list[tuple[float, float]] = []
        shadow_right: list[tuple[float, float]] = []
        highlight_pts: list[tuple[float, float]] = []

        for i in range(m):
            x, y = smooth_center[i]
            if i == 0:
                dx, dy = smooth_center[1][0] - x, smooth_center[1][1] - y
            elif i == m - 1:
                dx, dy = x - smooth_center[i - 1][0], y - smooth_center[i - 1][1]
            else:
                dx = smooth_center[i + 1][0] - smooth_center[i - 1][0]
                dy = smooth_center[i + 1][1] - smooth_center[i - 1][1]
            length = math.hypot(dx, dy) or 1.0
            nx, ny = -dy / length, dx / length

            t = i / max(1, m - 1)
            half_w = 6.8 * ((1.0 - t) ** 1.12) + 1.5
            inner_w = half_w * 0.64

            left_outer.append(pt(x + nx * half_w, y + ny * half_w))
            right_outer.append(pt(x - nx * half_w, y - ny * half_w))
            left_inner.append(pt(x + nx * inner_w, y + ny * inner_w))
            right_inner.append(pt(x - nx * inner_w, y - ny * inner_w))
            shadow_left.append(pt(x + nx * (half_w + 1.2) + 3.0, y + ny * (half_w + 1.2) + 5.0))
            shadow_right.append(pt(x - nx * (half_w + 1.2) + 3.0, y - ny * (half_w + 1.2) + 5.0))
            if i < int(m * 0.85):
                highlight_pts.append(pt(x + nx * half_w * 0.34, y + ny * half_w * 0.34))

        draw.polygon(shadow_left + list(reversed(shadow_right)), fill=(0, 0, 0, 52))
        draw.polygon(left_outer + list(reversed(right_outer)), fill=(38, 19, 11, 255))
        draw.polygon(left_inner + list(reversed(right_inner)), fill=(104, 57, 31, 255))
        if len(highlight_pts) >= 2:
            _draw_round_line(draw, highlight_pts, (172, 108, 66, 220), width=1.9 * s)

        # Vết đan chéo da bện dọc phần thân
        for i in range(1, min(11, n_thong - 1)):
            x, y = self._nodes[i]
            dx = self._nodes[i + 1][0] - self._nodes[i - 1][0]
            dy = self._nodes[i + 1][1] - self._nodes[i - 1][1]
            length = math.hypot(dx, dy) or 1.0
            ux, uy = dx / length, dy / length
            nx, ny = -uy, ux
            t = i / max(1, n_thong - 1)
            half_w = 6.8 * ((1.0 - t) ** 1.12) + 1.5
            _draw_round_line(
                draw,
                [
                    pt(x + nx * half_w * 0.72 - ux * 3.2, y + ny * half_w * 0.72 - uy * 3.2),
                    pt(x - nx * half_w * 0.72 + ux * 3.2, y - ny * half_w * 0.72 + uy * 3.2),
                ],
                (48, 24, 13, 220),
                width=1.4 * s,
            )

        # Dây mảnh ở ngọn roi (fall) + tua nổ đỏ (cracker)
        fall_pts = _chaikin([(self._nodes[idx][0], self._nodes[idx][1]) for idx in range(n_thong - 1, WHIP_SEGMENTS)], 2)
        _draw_round_line(draw, [pt(x, y) for x, y in fall_pts], (56, 28, 16, 255), width=2.4 * s)

        tip_ang = math.atan2(self._nodes[-1][1] - self._nodes[-2][1], self._nodes[-1][0] - self._nodes[-2][0])
        for spread, color, flen in (
            (-0.24, (208, 42, 42, 255), 18.0),
            (0.0, (255, 86, 78, 255), 22.0),
            (0.24, (176, 28, 28, 255), 18.0),
        ):
            fx = ex + math.cos(tip_ang + spread) * flen
            fy = ey + math.sin(tip_ang + spread) * flen
            _draw_round_line(draw, [pt(ex, ey), pt(fx, fy)], color, width=1.9 * s)

        # Cán roi da 3D + dây đeo cổ tay + khâu đồng
        dx, dy = tx - hx, ty - hy
        dist = math.hypot(dx, dy) or 1.0
        ux, uy = dx / dist, dy / dist
        nx, ny = -uy, ux

        loop_mid_x = hx - ux * 34.0
        loop_mid_y = hy - uy * 34.0 + 16.0
        strap = _chaikin(
            [
                (hx - nx * 4, hy - ny * 4),
                (loop_mid_x - nx * 13, loop_mid_y - ny * 13),
                (loop_mid_x - ux * 10, loop_mid_y + 10),
                (loop_mid_x + nx * 13, loop_mid_y + ny * 13),
                (hx + nx * 4, hy + ny * 4),
            ],
            2,
        )
        strap_s = [pt(x, y) for x, y in strap]
        _draw_round_line(draw, [pt(x + 3, y + 5) for x, y in strap], (0, 0, 0, 52), width=4.6 * s)
        _draw_round_line(draw, strap_s, (56, 28, 16, 255), width=4.0 * s)
        _draw_round_line(draw, strap_s, (124, 72, 40, 255), width=1.7 * s)

        r0, r1 = 10.4, 7.1
        # Bóng đổ cán
        draw.polygon(
            [
                pt(hx + nx * r0 + 3, hy + ny * r0 + 5),
                pt(tx + nx * r1 + 3, ty + ny * r1 + 5),
                pt(tx - nx * r1 + 3, ty - ny * r1 + 5),
                pt(hx - nx * r0 + 3, hy - ny * r0 + 5),
            ],
            fill=(0, 0, 0, 56),
        )
        # Thân cán chính
        draw.polygon(
            [
                pt(hx + nx * r0, hy + ny * r0),
                pt(tx + nx * r1, ty + ny * r1),
                pt(tx - nx * r1, ty - ny * r1),
                pt(hx - nx * r0, hy - ny * r0),
            ],
            fill=(82, 44, 24, 255),
            outline=(30, 14, 8, 255),
        )
        # Nửa bóng đậm
        draw.polygon(
            [
                pt(hx, hy),
                pt(tx, ty),
                pt(tx - nx * r1 * 0.9, ty - ny * r1 * 0.9),
                pt(hx - nx * r0 * 0.9, hy - ny * r0 * 0.9),
            ],
            fill=(48, 24, 13, 255),
        )
        # Dải sáng dọc thân cán
        _draw_round_line(
            draw,
            [
                pt(hx + nx * r0 * 0.42, hy + ny * r0 * 0.42),
                pt(tx + nx * r1 * 0.42, ty + ny * r1 * 0.42),
            ],
            (164, 102, 62, 230),
            width=3.0 * s,
        )

        # Vân quấn da chéo trên cán
        for idx in range(1, 9):
            frac = 0.12 + idx * 0.088
            cx = hx + dx * frac
            cy = hy + dy * frac
            rad = r0 + (r1 - r0) * frac
            _draw_round_line(
                draw,
                [
                    pt(cx + nx * rad * 0.9 - ux * 4.2, cy + ny * rad * 0.9 - uy * 4.2),
                    pt(cx - nx * rad * 0.9 + ux * 4.2, cy - ny * rad * 0.9 + uy * 4.2),
                ],
                (34, 16, 9, 235),
                width=1.9 * s,
            )

        # Vòng đồng hai đầu cán
        for frac, rad, w in ((0.06, 11.8, 8.8), (0.94, 9.0, 7.8)):
            kx = hx + dx * frac
            ky = hy + dy * frac
            _draw_round_line(
                draw,
                [pt(kx - nx * rad, ky - ny * rad), pt(kx + nx * rad, ky + ny * rad)],
                (118, 80, 22, 255),
                width=(w + 2.4) * s,
            )
            _draw_round_line(
                draw,
                [
                    pt(kx - nx * (rad - 1.4), ky - ny * (rad - 1.4)),
                    pt(kx + nx * (rad - 1.4), ky + ny * (rad - 1.4)),
                ],
                (214, 166, 56, 255),
                width=(w - 1.4) * s,
            )
            _draw_round_line(
                draw,
                [
                    pt(kx + nx * 1.0, ky + ny * 1.0),
                    pt(kx + nx * (rad - 2.0), ky + ny * (rad - 2.0)),
                ],
                (255, 228, 138, 240),
                width=2.1 * s,
            )

        # Chụp đồng tròn đuôi cán
        phx, phy = pt(hx, hy)
        pr = 10.0 * s
        draw.ellipse(
            (phx - pr, phy - pr, phx + pr, phy + pr),
            fill=(202, 152, 44, 255),
            outline=(60, 36, 10, 255),
            width=int(2.0 * s),
        )
        draw.ellipse(
            (phx - 5.2 * s, phy - 6.0 * s, phx + 1.8 * s, phy + 1.0 * s),
            fill=(255, 242, 178, 230),
        )

    def _draw_incense_and_update(
        self,
        frame_1x: Image.Image,
        draw_2x: ImageDraw.ImageDraw,
        ox: float,
        oy: float,
    ) -> None:
        tilt_deg = 0.0
        bob = 0.0
        if self._pray_ticks > 0:
            phase = (42 - self._pray_ticks) * math.pi / 7.0
            tilt_deg = math.sin(phase) * 14.0
            bob = math.sin(phase) * 10.0
            self._pray_ticks -= 1

        bx = self._tool_x
        by = self._tool_y + bob
        s = SSAA

        # Hào quang vàng mờ mịn khi đang khấn
        if self._pray_ticks > 0:
            pulse = 1.0 + math.sin(self._tick * 0.35) * 0.08
            gx, gy = (bx - ox) * s, (by - 78 - oy) * s
            for mult, alpha in ((1.0, 24), (0.72, 34), (0.45, 42)):
                rad = 108.0 * pulse * mult * s
                draw_2x.ellipse((gx - rad, gy - rad, gx + rad, gy + rad), fill=(255, 214, 78, alpha))

        if self._incense_frames:
            snapped = max(-16, min(16, int(round(tilt_deg / 2.0)) * 2))
            sprite = self._incense_frames[snapped]
            px = int(round((bx - ox) - sprite.width / 2.0))
            py = int(round((by - oy) - sprite.height / 2.0))
            frame_1x.alpha_composite(sprite, (px, py))

            rad = -math.radians(snapped)
            cos_a, sin_a = math.cos(rad), math.sin(rad)
            for idx, (tx_off, ty_off) in enumerate(self._incense_tips):
                tx = bx + tx_off * cos_a - ty_off * sin_a
                ty = by + tx_off * sin_a + ty_off * cos_a
                flicker = 1.0 + math.sin(self._tick * 0.28 + idx * 1.9) * 0.20

                # Quầng than đỏ lập lòe bằng alpha thật
                ex, ey = (tx - ox) * s, (ty - oy) * s
                for r_val, col in (
                    (8.0 * flicker * s, (255, 92, 24, 58)),
                    (4.8 * flicker * s, (255, 68, 16, 150)),
                    (2.6 * flicker * s, (255, 196, 64, 240)),
                    (1.3 * flicker * s, (255, 250, 210, 255)),
                ):
                    draw_2x.ellipse((ex - r_val, ey - r_val, ex + r_val, ey + r_val), fill=col)

                if self._tick % 2 == 0 and idx < len(self._smoke_trails):
                    self._smoke_trails[idx].append(
                        SmokeNode(
                            x=tx + random.uniform(-0.8, 0.8),
                            y=ty - 3.0,
                            vx=random.uniform(-0.14, 0.14),
                            vy=random.uniform(-2.15, -1.7),
                            phase=random.uniform(0.0, math.tau),
                        )
                    )

    def _draw_woodfish_and_update(
        self,
        frame_1x: Image.Image,
        draw_2x: ImageDraw.ImageDraw,
        ox: float,
        oy: float,
    ) -> None:
        bx, by = self._tool_x, self._tool_y
        frame_idx = 0
        mallet_angle = -0.78

        if self._knock_ticks > 0:
            step = 14 - self._knock_ticks
            if step <= 3:
                ratio = step / 3.0
                mallet_angle = -0.78 + ratio * 0.72
                if step == 3:
                    self._play_sound("woodfish")
                    hit_x, hit_y = bx + 18.0, by - 44.0
                    self._waves.append(
                        Shockwave(
                            x=hit_x, y=hit_y, color=(255, 214, 82),
                            radius=12.0, max_radius=92.0, speed=6.6,
                        )
                    )
                    self._waves.append(
                        Shockwave(
                            x=hit_x, y=hit_y, color=(255, 146, 20),
                            radius=6.0, max_radius=58.0, speed=5.4,
                        )
                    )
                    for _ in range(8):
                        ang = random.uniform(-math.pi * 0.9, -math.pi * 0.1)
                        spd = random.uniform(3.0, 7.8)
                        self._sparks.append(
                            Spark(
                                x=hit_x, y=hit_y,
                                vx=math.cos(ang) * spd, vy=math.sin(ang) * spd,
                                color=random.choice(((255, 246, 160), (255, 214, 82), (255, 178, 30))),
                                width=2.2, max_age=14,
                            )
                        )
            elif step <= 6:
                frame_idx = 1 if step == 4 else 2
                ratio = (step - 3) / 3.0
                mallet_angle = -0.06 - ratio * 0.35
            elif step <= 10:
                frame_idx = 3 if step <= 8 else 0
                ratio = (step - 6) / 4.0
                mallet_angle = -0.41 - ratio * 0.43
            else:
                ratio = (step - 10) / 4.0
                mallet_angle = -0.84 + ratio * 0.06
            self._knock_ticks -= 1

        if self._woodfish_frames:
            sprite = self._woodfish_frames[min(frame_idx, len(self._woodfish_frames) - 1)]
            y_shift = 5 if frame_idx == 1 else (2 if frame_idx == 2 else (-2 if frame_idx == 3 else 0))
            px = int(round((bx - ox) - sprite.width / 2.0))
            py = int(round((by + y_shift - oy) - sprite.height / 2.0))
            frame_1x.alpha_composite(sprite, (px, py))

        # Dùi gõ mõ vẽ 2x SSAA khử răng cưa hoàn toàn
        s = SSAA
        pivot_x = bx + 132.0
        pivot_y = by - 36.0
        stick_len = 122.0
        head_x = pivot_x - math.cos(mallet_angle) * stick_len
        head_y = pivot_y + math.sin(mallet_angle) * stick_len
        tail_x = pivot_x + math.cos(mallet_angle) * 28.0
        tail_y = pivot_y - math.sin(mallet_angle) * 28.0

        p_tail = ((tail_x - ox) * s, (tail_y - oy) * s)
        p_head = ((head_x - ox) * s, (head_y - oy) * s)
        # Bóng đổ dùi
        _draw_round_line(
            draw_2x,
            [(p_tail[0] + 4 * s, p_tail[1] + 6 * s), (p_head[0] + 4 * s, p_head[1] + 6 * s)],
            (0, 0, 0, 56),
            width=12.5 * s,
        )
        _draw_round_line(draw_2x, [p_tail, p_head], (58, 28, 16, 255), width=12.0 * s)
        _draw_round_line(draw_2x, [p_tail, p_head], (142, 78, 42, 255), width=7.2 * s)
        _draw_round_line(
            draw_2x,
            [(p_tail[0], p_tail[1] - 2 * s), (p_head[0], p_head[1] - 2 * s)],
            (204, 140, 92, 225),
            width=2.1 * s,
        )

        # Đầu dùi bọc vải nỉ
        hr = 16.0 * s
        hx_s, hy_s = p_head
        draw_2x.ellipse(
            (hx_s - hr + 4 * s, hy_s - hr + 6 * s, hx_s + hr + 4 * s, hy_s + hr + 6 * s),
            fill=(0, 0, 0, 55),
        )
        draw_2x.ellipse(
            (hx_s - hr, hy_s - hr, hx_s + hr, hy_s + hr),
            fill=(232, 216, 188, 255),
            outline=(110, 76, 62, 255),
            width=int(2.0 * s),
        )
        draw_2x.ellipse(
            (hx_s - 9.5 * s, hy_s - 10.5 * s, hx_s + 4.5 * s, hy_s + 2.5 * s),
            fill=(255, 250, 238, 230),
        )

    def _draw_effects_2x(self, draw: ImageDraw.ImageDraw, ox: float, oy: float) -> None:
        s = SSAA

        # 1. Khói hương bán trong suốt mượt mà
        for idx, trail in enumerate(self._smoke_trails):
            alive: list[SmokeNode] = []
            for node in trail:
                node.age += 1
                if node.age >= node.max_age:
                    continue
                swirl = 0.24 + (node.age / node.max_age) * 1.42
                node.x += node.vx + math.sin(node.age * 0.13 + node.phase) * swirl
                node.y += node.vy * (1.0 - (node.age / node.max_age) * 0.35)
                alive.append(node)
            self._smoke_trails[idx] = alive

            if len(alive) < 3:
                continue

            pts = _chaikin([((n.x - ox) * s, (n.y - oy) * s) for n in alive], 1)
            total = len(pts)
            for i in range(total - 1):
                t = i / max(1, total - 1)
                # Khói mới (cuối danh sách) sắc và đậm hơn, khói cũ tan dần thành sương
                life = 1.0 - t
                alpha = int(max(0, min(145, 145 * ((1.0 - life) ** 0.7) * (1.0 - (life ** 1.6)))))
                if alpha < 4:
                    continue
                width = (1.6 + life * 6.5) * s
                _draw_round_line(draw, [pts[i], pts[i + 1]], (226, 234, 240, alpha), width=width)

            for n_idx, node in enumerate(alive):
                if node.age > 30 and n_idx % 2 == 0:
                    ratio = (node.age - 30) / (node.max_age - 30)
                    rad = (4.5 + ratio * 13.0) * s
                    alpha = int(max(0, 48 * (1.0 - ratio)))
                    if alpha > 2:
                        sx_n, sy_n = (node.x - ox) * s, (node.y - oy) * s
                        draw.ellipse(
                            (sx_n - rad, sy_n - rad, sx_n + rad, sy_n + rad),
                            fill=(220, 230, 238, alpha),
                        )

        # 2. Chớp sáng 4 cánh khi roi nổ
        next_flashes: list[FlashBurst] = []
        for flash in self._flashes:
            flash.age += 1
            if flash.age >= flash.max_age:
                continue
            scale = 1.0 - flash.age / flash.max_age
            fx, fy = (flash.x - ox) * s, (flash.y - oy) * s
            glow_r = (36.0 * scale + 10.0) * s
            draw.ellipse(
                (fx - glow_r, fy - glow_r, fx + glow_r, fy + glow_r),
                fill=(255, 190, 60, int(110 * scale)),
            )
            long_r = (42.0 * scale + 12.0) * s
            short_r = (8.5 * scale + 2.5) * s
            pts_f: list[tuple[float, float]] = []
            for k in range(8):
                ang = flash.angle + k * (math.pi / 4.0)
                rad = long_r if k % 2 == 0 else short_r
                pts_f.append((fx + math.cos(ang) * rad, fy + math.sin(ang) * rad))
            draw.polygon(pts_f, fill=(255, 253, 232, int(250 * scale)))
            next_flashes.append(flash)
        self._flashes = next_flashes

        # 3. Sóng xung kích / vòng hào quang mượt với độ mờ giảm dần
        next_waves: list[Shockwave] = []
        for wave_fx in self._waves:
            wave_fx.radius += wave_fx.speed
            if wave_fx.radius >= wave_fx.max_radius:
                continue
            fade = max(0.0, 1.0 - wave_fx.radius / wave_fx.max_radius)
            wx, wy = (wave_fx.x - ox) * s, (wave_fx.y - oy) * s
            wr = wave_fx.radius * s
            r_c, g_c, b_c = wave_fx.color
            draw.ellipse(
                (wx - wr, wy - wr, wx + wr, wy + wr),
                outline=(r_c, g_c, b_c, int(225 * fade)),
                width=max(1, int(round((4.0 * fade + 1.0) * s))),
            )
            next_waves.append(wave_fx)
        self._waves = next_waves

        # 4. Tia lửa
        next_sparks: list[Spark] = []
        for spark in self._sparks:
            spark.age += 1
            if spark.age >= spark.max_age:
                continue
            x0, y0 = spark.x, spark.y
            spark.x += spark.vx
            spark.y += spark.vy
            spark.vx *= 0.89
            spark.vy = spark.vy * 0.89 + 0.30
            fade = 1.0 - spark.age / spark.max_age
            r_c, g_c, b_c = spark.color
            _draw_round_line(
                draw,
                [((x0 - ox) * s, (y0 - oy) * s), ((spark.x - ox) * s, (spark.y - oy) * s)],
                (r_c, g_c, b_c, int(255 * fade)),
                width=spark.width * fade * s,
            )
            next_sparks.append(spark)
        self._sparks = next_sparks

    def _has_active_fx(self) -> bool:
        return bool(self._flashes or self._waves or self._sparks)

    def _render_frame(self) -> None:
        ox, oy = self._window_origin()

        frame_1x = Image.new("RGBA", (WIN_SIZE, WIN_SIZE), (0, 0, 0, 0))
        vec_2x = Image.new("RGBA", (WIN_SIZE * SSAA, WIN_SIZE * SSAA), (0, 0, 0, 0))
        draw_2x = ImageDraw.Draw(vec_2x, "RGBA")

        if self._mode == "whip":
            self._step_whip()
            self._draw_whip_2x(draw_2x, ox, oy)
            self._draw_effects_2x(draw_2x, ox, oy)
            frame_1x = vec_2x.resize((WIN_SIZE, WIN_SIZE), Image.Resampling.BOX)
        elif self._mode == "incense":
            self._draw_incense_and_update(frame_1x, draw_2x, ox, oy)
            self._draw_effects_2x(draw_2x, ox, oy)
            overlay_1x = vec_2x.resize((WIN_SIZE, WIN_SIZE), Image.Resampling.BOX)
            frame_1x.alpha_composite(overlay_1x)
        else:
            self._draw_woodfish_and_update(frame_1x, draw_2x, ox, oy)
            self._draw_effects_2x(draw_2x, ox, oy)
            overlay_1x = vec_2x.resize((WIN_SIZE, WIN_SIZE), Image.Resampling.BOX)
            frame_1x.alpha_composite(overlay_1x)

        self._renderer.present(frame_1x, ox, oy)

    def _loop(self) -> None:
        self._poll_fallback_hotkeys()
        if not self._hidden:
            self._tick += 1
            # Ở chế độ mõ khi đang đứng yên hoàn toàn thì bỏ qua render để tiết kiệm CPU
            if (
                self._mode == "woodfish"
                and not self._dirty
                and not self._dragging
                and self._knock_ticks == 0
                and not self._has_active_fx()
            ):
                pass
            else:
                self._dirty = False
                self._render_frame()
        self._root.after(FRAME_MS, self._loop)


def main() -> None:
    _enable_dpi_awareness()
    root = tk.Tk()
    AgentRitualOverlay(root)
    root.mainloop()


if __name__ == "__main__":
    main()