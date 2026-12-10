#!/usr/bin/env python3
"""Pixel観測所 サイトアイコンの生成スクリプト。

モチーフ: Pixel Plushie（灰色）。社長が A案を選択して確定（2026-12-10）。

手順:
  1. 生成画像（1600x1600）からクロップする。通常版は顔（カメラバー＋
     耳＋笑顔）が大きく入る構図、maskable 版は全面で顔がセーフゾーン
     （中央 80%）に収まるようにする。
  2. 角丸マスクは OS 側が付けるので、画像は正方形いっぱいに描く。

出力: assets/icon/ に base64 形式 (*.b64) で置く。
再生成: python3 scripts/make_icon.py
"""
import base64
import io
import os

from PIL import Image

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT_DIR = os.path.join(BASE, "assets", "icon")
SRC_DIR = os.path.join(BASE, "icon-candidates")
SRC_WEBP = os.path.join(SRC_DIR, "candidate-a-pixel-plushie-gray.webp")
SRC_B64 = os.path.join(SRC_DIR, "icon-source-a.webp.b64")

# クロップ範囲（素材 1600x1600 座標、目視実測）。
# カメラバーはおよそ x 420-1180 / y 640-920、耳は y 250-540、
# 笑顔は y 990-1070、リングは x 680-920 / y 40-360。
CROP_NORMAL = (240, 180, 1360, 1300)   # 顔中心。耳・カメラバー・笑顔が入る
CROP_MASKABLE = (0, 0, 1600, 1600)     # 全面。顔が中央80%に収まる

L = 1024  # 論理サイズ


def load_source():
    if os.path.exists(SRC_WEBP):
        return Image.open(SRC_WEBP).convert("RGB")
    with open(SRC_B64) as f:
        raw = base64.decodebytes(f.read().encode("ascii"))
    return Image.open(io.BytesIO(raw)).convert("RGB")


def render(src_im, crop):
    return src_im.crop(crop).resize((L, L), Image.LANCZOS)


def save_b64(img, name, size=None, fmt="PNG"):
    if size is not None:
        img = img.resize((size, size), Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, format=fmt)
    b64 = base64.encodebytes(buf.getvalue()).decode("ascii")
    with open(os.path.join(OUT_DIR, name + ".b64"), "w") as f:
        f.write(b64)
    return len(buf.getvalue())


def main():
    os.makedirs(OUT_DIR, exist_ok=True)
    src = load_source()

    if os.path.exists(SRC_WEBP) and not os.path.exists(SRC_B64):
        with open(SRC_WEBP, "rb") as f:
            raw = f.read()
        with open(SRC_B64, "w") as f:
            f.write(base64.encodebytes(raw).decode("ascii"))
        print(f"source archived: {SRC_B64}")

    normal = render(src, CROP_NORMAL)
    maskable = render(src, CROP_MASKABLE)

    preview = os.path.join(SRC_DIR, "icon-preview-512.png")
    normal.resize((512, 512), Image.LANCZOS).save(preview)
    normal.resize((48, 48), Image.LANCZOS).save(
        os.path.join(SRC_DIR, "icon-preview-48.png"))

    total = 0
    total += save_b64(normal, "favicon.png", 512)
    total += save_b64(normal, "apple-touch-icon.png", 180)
    total += save_b64(normal, "icon-192.png", 192)
    total += save_b64(normal, "icon-512.png", 512)
    total += save_b64(maskable, "icon-maskable-512.png", 512)

    ico_buf = io.BytesIO()
    normal.resize((256, 256), Image.LANCZOS).save(
        ico_buf, format="ICO", sizes=[(16, 16), (32, 32), (48, 48)])
    with open(os.path.join(OUT_DIR, "favicon.ico.b64"), "w") as f:
        f.write(base64.encodebytes(ico_buf.getvalue()).decode("ascii"))
    total += len(ico_buf.getvalue())

    print(f"icons written to {OUT_DIR} (raw total {total} bytes)")
    print(f"preview: {preview}")


if __name__ == "__main__":
    main()
