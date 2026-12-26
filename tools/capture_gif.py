#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
錄製 README 用的遊戲 GIF · Record the gameplay GIF used in the README.

做法 · How it works
1. 匯入 manhole.py，開真正的 tkinter 視窗（不是重畫，是實際執行）。
2. 主執行緒排程一個「完美玩家」：看得到 logic.walkers，提前把橋板移到
   下一個要過的缺口，所以畫面會有連續得分。
3. 背景執行緒用 GDI BitBlt 抓視窗客⼾區，依 LCD 底色自動裁切螢幕區。
4. 全部幀存成 docs/demo.gif。

用法 · Usage:
    py -3 tools/capture_gif.py            # 預設 15 秒、12 fps
    py -3 tools/capture_gif.py 8 15       # 8 秒、15 fps
"""

import ctypes
import os
import sys
import threading
import time
from ctypes import wintypes

from PIL import Image

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT_DIR)

import manhole  # noqa: E402

OUT_PATH = os.path.join(ROOT_DIR, "docs", "demo.gif")
LCD_BG_RGB = tuple(int(manhole.LCD_BG[i:i + 2], 16) for i in (1, 3, 5))

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD), ("biWidth", wintypes.LONG),
        ("biHeight", wintypes.LONG), ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD), ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD), ("biXPelsPerMeter", wintypes.LONG),
        ("biYPelsPerMeter", wintypes.LONG), ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


def find_window(title_part: str):
    found = []

    @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
    def cb(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        n = user32.GetWindowTextLengthW(hwnd)
        if n:
            buf = ctypes.create_unicode_buffer(n + 1)
            user32.GetWindowTextW(hwnd, buf, n + 1)
            if title_part in buf.value:
                found.append(hwnd)
                return False
        return True

    user32.EnumWindows(cb, 0)
    return found[0] if found else None


def grab_client(hwnd):
    """GDI 抓客⼾區，回傳 PIL RGB 影格 · grab client area as a PIL image."""
    rect = wintypes.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(rect))
    w, h = rect.right, rect.bottom
    if w <= 0 or h <= 0:
        return None

    hdc = user32.GetDC(hwnd)
    mdc = gdi32.CreateCompatibleDC(hdc)
    bmp = gdi32.CreateCompatibleBitmap(hdc, w, h)
    gdi32.SelectObject(mdc, bmp)
    gdi32.BitBlt(mdc, 0, 0, w, h, hdc, 0, 0, 0x00CC0020)  # SRCCOPY

    bi = BITMAPINFOHEADER()
    bi.biSize = ctypes.sizeof(bi)
    bi.biWidth, bi.biHeight = w, -h
    bi.biPlanes, bi.biBitCount = 1, 32
    buf = ctypes.create_string_buffer(w * h * 4)
    gdi32.GetDIBits(mdc, bmp, 0, h, buf, ctypes.byref(bi), 0)
    img = Image.frombuffer("RGB", (w, h), buf, "raw", "BGRX", 0, 1)

    gdi32.DeleteObject(bmp)
    gdi32.DeleteDC(mdc)
    user32.ReleaseDC(hwnd, hdc)
    return img


def lcd_bbox(img, tol=6):
    """找出 LCD 灰綠底色的範圍 · bounding box of the LCD background colour.

    用「每行符合色數」判定，避免把顏色接近的銀色按鍵算進來。
    Row-density based, so the silver buttons (#A8A598) are not mistaken
    for the LCD background (#9FA88F).
    """
    w, h = img.size
    px = img.load()
    rows = []
    for y in range(h):
        n = 0
        for x in range(0, w, 3):
            r, g, b = px[x, y]
            if abs(r - LCD_BG_RGB[0]) <= tol and abs(g - LCD_BG_RGB[1]) <= tol and abs(b - LCD_BG_RGB[2]) <= tol:
                n += 1
        rows.append(n)
    peak = max(rows) if rows else 0
    if peak < w / 3 / 3:
        return None
    good = [y for y, n in enumerate(rows) if n >= peak * 0.85]
    y0, y1 = good[0], good[-1]

    cols = []
    for x in range(w):
        n = 0
        for y in range(y0, y1 + 1, 3):
            r, g, b = px[x, y]
            if abs(r - LCD_BG_RGB[0]) <= tol and abs(g - LCD_BG_RGB[1]) <= tol and abs(b - LCD_BG_RGB[2]) <= tol:
                n += 1
        cols.append(n)
    cpeak = max(cols) if cols else 0
    goodx = [x for x, n in enumerate(cols) if n >= cpeak * 0.85]
    x0, x1 = goodx[0], goodx[-1]

    return (max(0, x0 - 5), max(0, y0 - 5), min(w, x1 + 6), min(h, y1 + 6))


def next_target(logic):
    """完美玩家：挑最近要進缺口的那個人 · greedy planner."""
    best = None
    for w in logic.walkers:
        if w.falling:
            continue
        for idx, (lo, hi) in enumerate((manhole.GAP_LEFT_X, manhole.GAP_RIGHT_X)):
            if w.scored_gaps[idx]:
                continue
            dist = ((lo + hi) / 2.0 - w.x) * w.direction
            if dist < -manhole.GAP_NEAR_MARGIN:
                continue
            if dist > 95:
                continue
            pos = ("UL" if w.bridge == 0 else "LL") if idx == 0 else ("UR" if w.bridge == 0 else "LR")
            if best is None or dist < best[0]:
                best = (dist, pos)
    return best[1] if best else None


def main():
    seconds = float(sys.argv[1]) if len(sys.argv) > 1 else 15.0
    fps = int(sys.argv[2]) if len(sys.argv) > 2 else 12
    warm = float(sys.argv[3]) if len(sys.argv) > 3 else 22.0

    import tkinter as tk

    root = tk.Tk()
    app = manhole.ManholeApp(root)
    if app.sound is not None:
        app.sound.enabled = False          # 錄影不需要音效 · no audio while recording
    root.attributes("-topmost", True)
    root.lift()
    root.update()

    hwnd = find_window("MANHOLE")
    if hwnd is None:
        print("[ERR] 找不到遊戲視窗 · game window not found", file=sys.stderr)
        root.destroy()
        sys.exit(1)

    frames = []
    stop = threading.Event()
    box_holder = {}

    def auto_play():
        if stop.is_set():
            return
        if app.logic.game_over:                 # 失誤 3 次就重開，保持畫面有動態
            app.logic.reset(app.logic.mode)
            app._render_lcd()
        pos = next_target(app.logic)
        if pos:
            app.logic.set_plank(pos)
            app._render_lcd()
        root.after(25, auto_play)

    def recorder():
        interval = 1.0 / fps
        if warm > 0:
            time.sleep(warm)                    # 先打一段熱身，錄影時已是 LV2-3
        deadline = time.monotonic() + seconds
        while not stop.is_set() and time.monotonic() < deadline:
            t0 = time.monotonic()
            img = grab_client(hwnd)
            if img is not None:
                if "box" not in box_holder:
                    box = lcd_bbox(img)
                    if box is None:
                        time.sleep(interval)
                        continue
                    box_holder["box"] = box
                frames.append(img.crop(box_holder["box"]).copy())
            dt = time.monotonic() - t0
            sleep_left = interval - dt
            if sleep_left > 0:
                time.sleep(sleep_left)
        stop.set()

    root.after(120, auto_play)
    th = threading.Thread(target=recorder, daemon=True)
    th.start()

    def watchdog():
        if not stop.is_set():
            root.after(50, watchdog)
        else:
            root.quit()

    root.after(50, watchdog)
    root.mainloop()

    try:
        root.destroy()
    except Exception:
        pass
    if app.sound is not None:
        try:
            app.sound.cleanup()
        except Exception:
            pass

    th.join(timeout=2)
    if not frames:
        print("[ERR] 沒有抓到任何影格 · no frames captured", file=sys.stderr)
        sys.exit(1)

    print(f"[i] frames={len(frames)} size={frames[0].size} score={app.logic.score} level={app.logic.level}")

    # 統一尺寸並轉調色盤，讓檔案小一點 · normalise and quantise
    w, h = frames[0].size
    pal_frames = [f.convert("P", palette=Image.ADAPTIVE, colors=48) for f in frames]
    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    pal_frames[0].save(
        OUT_PATH, save_all=True, append_images=pal_frames[1:],
        duration=int(round(1000 / fps)), loop=0, optimize=True, disposal=1,
    )
    print(f"[OK] {OUT_PATH}  {os.path.getsize(OUT_PATH)/1024/1024:.2f} MB  {w}x{h}  {1000//fps}ms/frame")


if __name__ == "__main__":
    main()
