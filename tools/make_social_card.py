#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成 GitHub Social preview 分享卡（1280×640）· Build the 1280x640 social card.

GitHub 的 social preview 只能用網頁上傳，但圖可以先做好：
    py -3 tools/make_social_card.py
輸出 docs/social-card.png（同時被 docs/index.html 的 og:image 引用）。
"""

import os

from PIL import Image, ImageDraw, ImageFont

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SHOT = os.path.join(ROOT, "docs", "screenshot.png")
OUT = os.path.join(ROOT, "docs", "social-card.png")

W, H = 1280, 640
BG = (23, 20, 15)
CREAM = (230, 222, 200)
DIM = (140, 133, 120)
LCD = (159, 168, 143)
INK = (29, 34, 25)

F_UI = "C:/Windows/Fonts/msyh.ttc"
F_UI_B = "C:/Windows/Fonts/msyhbd.ttc"
F_MONO_B = "C:/Windows/Fonts/consolab.ttf"


def font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except OSError:
        return ImageFont.load_default()


def tracked(draw, xy, text, f, fill, tracking=0):
    """手動字距，模擬掌機印刷感 · manual letter-spacing."""
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=f, fill=fill)
        x += draw.textlength(ch, font=f) + tracking
    return x


def main():
    card = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(card)

    # 背景細格紋 · faint grid
    for x in range(0, W, 40):
        d.line([(x, 0), (x, H)], fill=(30, 26, 20))
    for y in range(0, H, 40):
        d.line([(0, y), (W, y)], fill=(30, 26, 20))

    # 右側機器圖 · device shot on the right
    shot = Image.open(SHOT).convert("RGB")
    box_w, box_h = 640, 375
    shot.thumbnail((box_w, box_h), Image.LANCZOS)
    sx = W - 60 - shot.width
    sy = (H - shot.height) // 2
    card.paste(shot, (sx, sy))

    # 左側文案 · left copy
    x = 70
    tracked(d, (x, 96), "GAME & WATCH", font(F_MONO_B, 24), DIM, tracking=4)
    d.text((x - 4, 130), "MANHOLE", font=font(F_MONO_B, 104), fill=CREAM)
    d.line([(x, 268), (x + 96, 268)], fill=LCD, width=4)
    d.text((x, 296), "火柴人過兩座小橋 · Python 復刻版", font=font(F_UI_B, 30), fill=LCD)
    d.text((x, 344), "Python / tkinter　＋　HTML5 網頁版", font=font(F_UI, 24), fill=DIM)
    d.text((x, 386), "點開即玩，免安裝 · Play in your browser",
           font=font(F_UI, 24), fill=(190, 182, 166))

    d.rounded_rectangle([x, 440, x + 300, 492], radius=26, outline=LCD, width=3)
    d.polygon([(x + 26, 456), (x + 26, 476), (x + 44, 466)], fill=LCD)   # ▶ 用畫的，避免缺字
    d.text((x + 56, 453), "即時開玩 · PLAY", font=font(F_UI_B, 24), fill=LCD)

    d.text((x, 528), "fifaba.github.io/game-and-watch-manhole",
           font=font(F_UI, 21), fill=DIM)

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    card.save(OUT, optimize=True)
    print(f"[OK] {OUT}  {os.path.getsize(OUT)/1024:.0f} KB  {W}x{H}")


if __name__ == "__main__":
    main()
