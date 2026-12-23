"""Xem màn hình: lõi chụp dùng chung + CLI cho agent.

    python screen.py info                      màn hình và cửa sổ đang mở (JSON)
    python screen.py shot                      chụp màn hình có cửa sổ đang dùng
    python screen.py shot --monitor 2          chụp màn hình số 2
    python screen.py shot --window "League"    chụp một cửa sổ, bôi đen chỗ bị che

Chỉ đọc điểm ảnh từ Windows; không chạm vào tiến trình hay bộ nhớ của game.
"""
import argparse
import ctypes
import json
import sys
from ctypes import wintypes
from datetime import datetime
from pathlib import Path

import mss
from PIL import Image

ROOT = Path(__file__).resolve().parent
LATEST = ROOT / "captures" / "latest.png"

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
dwmapi = ctypes.WinDLL("dwmapi")

# Tọa độ phải là pixel thật kể cả khi Windows đang phóng to 125%/150%.
user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4))

user32.GetForegroundWindow.restype = wintypes.HWND
for _name in ("IsWindowVisible", "IsIconic", "GetWindowTextLengthW"):
    getattr(user32, _name).argtypes = [wintypes.HWND]
user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
user32.GetWindowDisplayAffinity.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
dwmapi.DwmGetWindowAttribute.argtypes = [
    wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.QueryFullProcessImageNameW.argtypes = [
    wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]

EnumProc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
user32.EnumWindows.argtypes = [EnumProc, wintypes.LPARAM]

DWMWA_EXTENDED_FRAME_BOUNDS = 9
DWMWA_CLOAKED = 14
GWL_EXSTYLE = -20
WS_EX_TRANSPARENT = 0x20
WDA_EXCLUDEFROMCAPTURE = 0x11
MAX_COVERED = .5  # game bị che quá mức này thì không chụp
PROCESS_QUERY_LIMITED_INFORMATION = 0x1000


class ScreenError(Exception):
    pass


def list_monitors():
    with mss.MSS() as grabber:
        found = grabber.monitors[1:]
    return [
        {"id": i, "left": m["left"], "top": m["top"], "width": m["width"],
         "height": m["height"], "primary": m["left"] == 0 and m["top"] == 0}
        for i, m in enumerate(found, 1)
    ]


def _process_name(hwnd):
    """Tên file .exe của cửa sổ, chỉ dùng quyền truy vấn thông tin cơ bản."""
    pid = wintypes.DWORD()
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid.value)
    if not handle:
        return None
    try:
        size = wintypes.DWORD(1024)
        buffer = ctypes.create_unicode_buffer(size.value)
        ok = kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size))
        return Path(buffer.value).name if ok else None
    finally:
        kernel32.CloseHandle(handle)


def _monitor_of(box, monitors):
    """Màn hình chứa phần lớn nhất của cửa sổ, None nếu nằm ngoài mọi màn hình."""
    def overlap(m):
        w = min(box["left"] + box["width"], m["left"] + m["width"]) - max(box["left"], m["left"])
        h = min(box["top"] + box["height"], m["top"] + m["height"]) - max(box["top"], m["top"])
        return max(w, 0) * max(h, 0)

    best = max(monitors, key=overlap)
    return best["id"] if overlap(best) else None


def _hides_others(hwnd):
    """False với lớp phủ cho bấm xuyên qua, và cửa sổ vốn không lọt vào ảnh chụp."""
    affinity = wintypes.DWORD()
    user32.GetWindowDisplayAffinity(hwnd, ctypes.byref(affinity))
    return (affinity.value != WDA_EXCLUDEFROMCAPTURE
            and not user32.GetWindowLongW(hwnd, GWL_EXSTYLE) & WS_EX_TRANSPARENT)


def process_has_window(process):
    """Chương trình có cửa sổ nào không, kể cả đang thu nhỏ."""
    found = []

    def visit(hwnd, _):
        if (user32.IsWindowVisible(hwnd) and user32.GetWindowTextLengthW(hwnd)
                and (_process_name(hwnd) or "").lower() == process.lower()):
            found.append(hwnd)
        return not found

    user32.EnumWindows(EnumProc(visit), 0)
    return bool(found)


def _client_box(window):
    """Phần nội dung bên trong cửa sổ, bỏ thanh tiêu đề và viền."""
    rect, corner = wintypes.RECT(), wintypes.POINT(0, 0)
    if (user32.GetClientRect(window["hwnd"], ctypes.byref(rect)) and rect.right and rect.bottom
            and user32.ClientToScreen(window["hwnd"], ctypes.byref(corner))):
        return {"left": corner.x, "top": corner.y, "width": rect.right, "height": rect.bottom}
    return {k: window[k] for k in ("left", "top", "width", "height")}


def cover(image, region, above):
    """Bôi đen phần bị cửa sổ khác che, để không chụp nhầm nội dung của chúng."""
    mask = Image.new("L", image.size, 0)
    for w in above:
        left, top = w["left"] - region["left"], w["top"] - region["top"]
        right, bottom = left + w["width"], top + w["height"]
        if right > 0 and bottom > 0 and left < image.width and top < image.height:
            mask.paste(255, (max(left, 0), max(top, 0),
                             min(right, image.width), min(bottom, image.height)))
    image.paste((0, 0, 0), mask=mask)
    return mask.histogram()[255] / (image.width * image.height)


def list_windows(monitors=None):
    """Các cửa sổ đang mở, từ trên xuống dưới (cửa sổ nằm trên cùng đứng trước)."""
    monitors = monitors or list_monitors()
    foreground = user32.GetForegroundWindow()
    windows = []

    def visit(hwnd, _):
        length = user32.GetWindowTextLengthW(hwnd)
        if not length or not user32.IsWindowVisible(hwnd) or user32.IsIconic(hwnd):
            return True
        cloaked = wintypes.DWORD()
        dwmapi.DwmGetWindowAttribute(hwnd, DWMWA_CLOAKED, ctypes.byref(cloaked), 4)
        if cloaked.value:
            return True
        rect = wintypes.RECT()
        if dwmapi.DwmGetWindowAttribute(
                hwnd, DWMWA_EXTENDED_FRAME_BOUNDS, ctypes.byref(rect), ctypes.sizeof(rect)):
            return True
        box = {"left": rect.left, "top": rect.top,
               "width": rect.right - rect.left, "height": rect.bottom - rect.top}
        monitor = _monitor_of(box, monitors)
        if monitor is None:
            return True
        title = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, title, length + 1)
        process = _process_name(hwnd)
        if title.value == "Program Manager" and process == "explorer.exe":
            return True  # nền desktop
        windows.append({"title": title.value, "process": process, "monitor": monitor,
                        "active": hwnd == foreground, "hwnd": hwnd, "opaque": _hides_others(hwnd), **box})
        return True

    user32.EnumWindows(EnumProc(visit), 0)
    return windows


def cursor_in(process):
    """Vị trí con trỏ chuột bên trong cửa sổ của chương trình (x, y); None nếu ở ngoài."""
    window = next((w for w in list_windows() if (w["process"] or "").lower() == process.lower()), None)
    point = wintypes.POINT()
    if window is None or not user32.GetCursorPos(ctypes.byref(point)):
        return None
    box = _client_box(window)
    x, y = point.x - box["left"], point.y - box["top"]
    return (x, y) if 0 <= x < box["width"] and 0 <= y < box["height"] else None


def screen_info():
    monitors = list_monitors()
    return {"time": datetime.now().isoformat(timespec="seconds"),
            "monitors": monitors, "windows": list_windows(monitors)}


def capture(monitor=None, window=None):
    """Trả về (ảnh PIL, thông tin). Mặc định: màn hình có cửa sổ đang dùng."""
    info = screen_info()
    monitors, windows = info["monitors"], info["windows"]
    target = None

    if window:
        key = window.lower()
        matches = [w for w in windows
                   if key in w["title"].lower() or key in (w["process"] or "").lower()]
        if not matches:
            raise ScreenError(f'Không thấy cửa sổ nào khớp "{window}" (có thể đang thu nhỏ).')
        target = matches[0]
        monitor = target["monitor"]
    elif monitor is None:
        active = next((w for w in windows if w["active"]), None)
        monitor = active["monitor"] if active else next(
            (m["id"] for m in monitors if m["primary"]), 1)

    screen = next((m for m in monitors if m["id"] == monitor), None)
    if screen is None:
        raise ScreenError(f"Không có màn hình {monitor}. Đang có: {[m['id'] for m in monitors]}")

    box = screen
    if target:  # cắt phần cửa sổ tràn ra ngoài màn hình
        inner = _client_box(target)
        left, top = max(inner["left"], screen["left"]), max(inner["top"], screen["top"])
        right = min(inner["left"] + inner["width"], screen["left"] + screen["width"])
        bottom = min(inner["top"] + inner["height"], screen["top"] + screen["height"])
        if right <= left or bottom <= top:
            raise ScreenError(f'Cửa sổ "{target["title"]}" nằm ngoài màn hình.')
        box = {"left": left, "top": top, "width": right - left, "height": bottom - top}

    region = {k: box[k] for k in ("left", "top", "width", "height")}
    with mss.MSS() as grabber:
        raw = grabber.grab(region)
    image = Image.frombuffer("RGB", raw.size, raw.bgra, "raw", "BGRX", 0, 1).copy()

    if target:
        above = [w for w in windows[:windows.index(target)] if w["opaque"]]
        if cover(image, region, above) > MAX_COVERED:
            raise ScreenError(f'Cửa sổ "{target["title"]}" đang bị cửa sổ khác che, chưa đọc được.')
        if region != inner:  # chừa đen phần nằm ngoài màn hình để tỉ lệ khung hình không lệch
            whole = Image.new("RGB", (inner["width"], inner["height"]))
            whole.paste(image, (region["left"] - inner["left"], region["top"] - inner["top"]))
            image = whole

    result = {"time": info["time"], "monitor": monitor, "region": region,
              "windows": [w for w in windows if w["monitor"] == monitor]}
    if target:
        result["window"] = target["title"]
    if max(high for _, high in image.getextrema()) < 8:
        result["warning"] = ("Ảnh đen hoàn toàn. Nếu game đang chạy Fullscreen, "
                             "hãy đổi sang Borderless.")
    return image, result


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Xem màn hình đang hiển thị gì.")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("info", help="liệt kê màn hình và cửa sổ (JSON)")
    shot = commands.add_parser("shot", help="chụp ảnh, in đường dẫn và thông tin (JSON)")
    where = shot.add_mutually_exclusive_group()
    where.add_argument("--monitor", type=int, help="số màn hình, xem bằng lệnh info")
    where.add_argument("--window", help="một phần tên cửa sổ hoặc tên file .exe")
    shot.add_argument("--max-size", type=int, default=1600,
                      help="thu nhỏ cạnh dài nhất về mức này, 0 = giữ nguyên (mặc định 1600)")
    shot.add_argument("--out", type=Path, default=LATEST,
                      help="file ảnh (mặc định captures/latest.png, ghi đè mỗi lần)")
    args = parser.parse_args()

    if args.command == "info":
        result = screen_info()
    else:
        try:
            image, result = capture(args.monitor, args.window)
        except ScreenError as error:
            parser.exit(1, f"Lỗi: {error}\n")
        if args.max_size > 0:
            image.thumbnail((args.max_size, args.max_size), Image.Resampling.LANCZOS)
        out = args.out.resolve()
        out.parent.mkdir(parents=True, exist_ok=True)
        image.save(out)
        result = {"image": str(out), "image_size": list(image.size), **result}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
