"""写真をInstagram向け(4:5, 1080x1350)に整え、統一トーンを当てて images/ に保存する。

使い方: python scripts/prepare.py <入力画像> <出力名.jpg> [--tone film|minimal|none]
"""
import argparse
from pathlib import Path

from PIL import Image, ImageEnhance, ImageOps

W, H = 1080, 1350
OUT = Path(__file__).resolve().parent.parent / "images"


def tone(img, kind):
    if kind == "film":  # 暖色・やや低コントラスト・黒を持ち上げる
        img = ImageEnhance.Contrast(img).enhance(0.92)
        img = ImageEnhance.Color(img).enhance(0.88)
        r, g, b = img.split()
        r = r.point(lambda v: min(255, int(v * 1.04 + 6)))
        b = b.point(lambda v: int(v * 0.95 + 8))
        g = g.point(lambda v: int(v * 0.99 + 6))
        img = Image.merge("RGB", (r, g, b))
    elif kind == "minimal":  # 明るめ・低彩度・クリア
        img = ImageEnhance.Brightness(img).enhance(1.06)
        img = ImageEnhance.Color(img).enhance(0.8)
        img = ImageEnhance.Contrast(img).enhance(0.95)
    return img


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("src")
    ap.add_argument("name")
    ap.add_argument("--tone", default="none", choices=["film", "minimal", "none"])
    a = ap.parse_args()
    img = ImageOps.exif_transpose(Image.open(a.src)).convert("RGB")
    img = ImageOps.fit(img, (W, H), Image.LANCZOS, centering=(0.5, 0.45))
    img = tone(img, a.tone)
    OUT.mkdir(exist_ok=True)
    # 位置情報などのEXIFは保存しない（プライバシー保護）
    img.save(OUT / a.name, "JPEG", quality=92, optimize=True)
    print(OUT / a.name)


if __name__ == "__main__":
    main()
