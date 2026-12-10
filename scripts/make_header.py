#!/usr/bin/env python3
"""Pixel観測所 ヘッダーバナーの生成スクリプト。

モトローラ観測所のヘッダー（2240x1120、キャラ左＋タイトル右）に倣い、
社長選択のアイコンA案（Pixel Plushie灰色）から合成する。
素材は白背景のため、白い角丸カードに載せて青グラデーション背景へ置く。

出力: assets/header.webp.b64（base64形式）
再生成: python3 scripts/make_header.py
"""
import base64
import io
import os

from PIL import Image, ImageDraw, ImageFilter, ImageFont

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC_WEBP = os.path.join(BASE, "icon-candidates",
                        "candidate-a-pixel-plushie-gray.webp")
SRC_B64 = os.path.join(BASE, "icon-candidates", "icon-source-a.webp.b64")
OUT = os.path.join(BASE, "assets", "header.webp.b64")
PREVIEW = os.path.join(BASE, "icon-candidates", "header-preview.png")

W, H = 2240, 1120
FONT_PATH = "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"


def load_source():
    if os.path.exists(SRC_WEBP):
        return Image.open(SRC_WEBP).convert("RGB")
    with open(SRC_B64) as f:
        raw = base64.decodebytes(f.read().encode("ascii"))
    return Image.open(io.BytesIO(raw)).convert("RGB")


def gradient_bg():
    # 左上 #1a73e8 → 右下 #0a2a6b の対角グラデーション
    top = (26, 115, 232)
    bottom = (10, 42, 107)
    small = Image.new("RGB", (256, 256))
    px = small.load()
    for y in range(256):
        for x in range(256):
            t = (x + y) / 510
            px[x, y] = tuple(round(top[i] + (bottom[i] - top[i]) * t)
                             for i in range(3))
    return small.resize((W, H), Image.BILINEAR)


def main():
    src = load_source()
    img = gradient_bg()
    draw = ImageDraw.Draw(img, "RGBA")

    # 装飾: 淡い円を散らす（右側中心）
    for cx, cy, r, a in [(1980, 180, 260, 26), (2150, 880, 340, 20),
                         (1500, 1020, 200, 18), (1080, 120, 150, 16)]:
        draw.ellipse([cx - r, cy - r, cx + r, cy + r],
                     fill=(255, 255, 255, a))

    # 左: 白い角丸カード＋ぬいぐるみ全身
    card = (90, 70, 90 + 880, 70 + 980)
    shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    sd.rounded_rectangle([card[0] + 14, card[1] + 20, card[2] + 14,
                          card[3] + 20], radius=64, fill=(0, 0, 0, 110))
    img = Image.alpha_composite(img.convert("RGBA"),
                                shadow.filter(ImageFilter.GaussianBlur(18)))
    draw = ImageDraw.Draw(img, "RGBA")
    draw.rounded_rectangle(card, radius=64, fill=(255, 255, 255, 255))

    # ぬいぐるみをカード内に収める（素材は正方形、上下を少し切る）
    inner_w = card[2] - card[0] - 40
    inner_h = card[3] - card[1] - 40
    side = min(inner_w, inner_h)
    plush = src.resize((side, side), Image.LANCZOS)
    px = card[0] + (card[2] - card[0] - side) // 2
    py = card[1] + (card[3] - card[1] - side) // 2
    img.paste(plush, (px, py))

    # 右: タイトル
    draw = ImageDraw.Draw(img, "RGBA")
    tx = 1080
    max_w = W - tx - 70

    def fit_font(text, size):
        while size > 40:
            f = ImageFont.truetype(FONT_PATH, size)
            if draw.textlength(text, font=f) <= max_w:
                return f
            size -= 5
        return ImageFont.truetype(FONT_PATH, size)

    f1 = fit_font("Google Pixel", 215)
    f2 = fit_font("買取＆販売価格観測所", 150)
    draw.text((tx, 300), "Google Pixel", font=f1, fill=(255, 255, 255),
              stroke_width=6, stroke_fill=(8, 32, 84))
    # アンダーライン（Googleカラーの黄）
    draw.rounded_rectangle([tx + 6, 585, tx + 1040, 615], radius=15,
                           fill=(251, 188, 5, 255))
    draw.text((tx, 660), "買取＆販売価格観測所", font=f2,
              fill=(255, 255, 255), stroke_width=5,
              stroke_fill=(8, 32, 84))

    out = img.convert("RGB")
    out.save(PREVIEW)
    buf = io.BytesIO()
    out.save(buf, format="WEBP", quality=88)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w") as f:
        f.write(base64.encodebytes(buf.getvalue()).decode("ascii"))
    print(f"header written: {OUT} (webp {len(buf.getvalue())} bytes)")
    print(f"preview: {PREVIEW}")


if __name__ == "__main__":
    main()
