# -*- coding: utf-8 -*-
"""截图取证：把一张截图（或一份 PDF）拉对比度、放大、切片，
方便人眼看清里面的字符水印码。

用法：
  python snapshot.py --file "截图.jpg"
  python snapshot.py --file "某个.pdf" --dpi 200
"""
import argparse
import os

import numpy as np
from PIL import Image, ImageFilter, ImageOps

try:
    from .app_paths import OUT_DIR
except ImportError:
    from app_paths import OUT_DIR

OUT = OUT_DIR


def load(path, dpi=200):
    """图片直接用，PDF 渲染第一页"""
    if path.lower().endswith(".pdf"):
        import pymupdf
        doc = pymupdf.open(path)
        pix = doc[0].get_pixmap(dpi=dpi)
        img = Image.frombytes("RGB", (pix.width, pix.height), pix.samples)
        doc.close()
        return img
    return Image.open(path).convert("RGB")


def enhance(img):
    """去色 → 轻微去噪 → 拉对比度"""
    g = ImageOps.grayscale(img)
    g = g.filter(ImageFilter.MedianFilter(3))
    # 用 1% 截断的自动对比度，比全量更稳，不会把噪点也拉满
    return ImageOps.autocontrast(g, cutoff=1)


def main():
    ap = argparse.ArgumentParser(description="截图取证：让截图里的码看得见")
    ap.add_argument("--file", required=True)
    ap.add_argument("--dpi", type=int, default=200, help="输入是 PDF 时用多少 DPI 渲染")
    ap.add_argument("--out", default=None, help="输出目录，默认 output")
    args = ap.parse_args()

    if not os.path.exists(args.file):
        print("文件不存在：", args.file)
        return

    outdir = args.out or OUT
    os.makedirs(outdir, exist_ok=True)
    stem = os.path.splitext(os.path.basename(args.file))[0]

    img = load(args.file, args.dpi)
    enh = enhance(img)

    full = os.path.join(outdir, "%s_增强.png" % stem)
    enh.save(full)
    print("增强图：", full)

    # 放大 2 倍后切成四块，方便逐块放大看
    big = enh.resize((enh.width * 2, enh.height * 2), Image.LANCZOS)
    tiles = []
    for r in range(2):
        for c in range(2):
            box = (c * enh.width, r * enh.height, (c + 1) * enh.width, (r + 1) * enh.height)
            t = big.crop(box)
            p = os.path.join(outdir, "%s_切片%d.png" % (stem, r * 2 + c + 1))
            t.save(p)
            tiles.append(p)

    print("切片：")
    for p in tiles:
        print("  ", p)
    print()
    print("看的时候注意：码形如 DB+10位大写字母数字，倾斜约 30 度，满页重复。")
    print("找到任意一处能看清的，就是这串码。")


if __name__ == "__main__":
    main()
