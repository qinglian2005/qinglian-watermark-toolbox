# -*- coding: utf-8 -*-
"""
PDF 下载暗水印核心组件（生产版）

设计：uid → 模板编号 / 旋转角 / 偏移量 三者全部确定性派生
      因此"拿到一份文件 → 反推出是哪个人"不需要查数据库（见 identify.py）

用法：
    python watermark.py --src 原文件.pdf --out 输出.pdf --uid 1024
    python watermark.py --src 原文件.pdf --out 输出.pdf --uid 1024 --random   # 恢复随机图案

输出一行 JSON（给后端入库）：
    {"ok":true,"uid":1024,"watermark_id":5,"template":"wm_05.png",
     "angle":-3.7,"offset_x":32,"offset_y":16,"pages":3,"skipped_pages":0,...}
"""
import argparse
import io
import json
import os
import random
import sys

from pypdf import PdfReader, PdfWriter
from reportlab.pdfgen import canvas

DEFAULT_TILE = 150          # 平铺块边长（pt）。同时决定图案周期
MAX_PAGES = 3000            # 防止超大文件拖垮服务
try:
    from .app_paths import template_dir
except ImportError:
    from app_paths import template_dir

DEFAULT_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_DIR = template_dir()


# ------------------------------------------------------------------ 模板
def list_templates(wm_dir=None):
    wm_dir = wm_dir or TEMPLATE_DIR
    if not os.path.isdir(wm_dir):
        raise FileNotFoundError(f"模板目录不存在：{wm_dir}")
    files = sorted(f for f in os.listdir(wm_dir) if f.lower().endswith(".png"))
    if not files:
        raise FileNotFoundError(f"模板目录里没有 PNG：{wm_dir}")
    return files


def derive_params(uid):
    """uid → 角度 / 偏移。identify.py 的反推就是这里的逆运算"""
    uid = abs(int(uid))
    angle_step = (uid * 37) % 101            # 0~100 → -5.0°~+5.0°
    angle = angle_step / 10.0 - 5.0
    ox = (uid * 13) % 40                     # 0~39 pt
    oy = (uid * 29) % 40                     # 0~39 pt
    return angle, ox, oy


def pick_template(uid, templates, policy="uid", seed=None):
    """policy=uid：图案也由 uid 决定（可离线反查，唯一性最高）
       policy=random：每次随机（用户看不出规律，但只能靠查表追查）"""
    if policy == "random":
        rnd = random.Random(seed) if seed is not None else random.SystemRandom()
        name = rnd.choice(templates)
    else:
        name = templates[abs(int(uid)) % len(templates)]
    return name, templates.index(name) + 1


# ------------------------------------------------------------------ 覆盖层
def build_overlay(width, height, png_path, angle, ox, oy, tile=DEFAULT_TILE):
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(width, height))

    c.saveState()
    c.translate(ox, oy)
    c.rotate(angle)
    # 多画一圈，旋转后四角不留白
    for x in range(-tile, int(width) + tile, tile):
        for y in range(-tile, int(height) + tile, tile):
            c.drawImage(png_path, x, y, width=tile, height=tile, mask="auto")
    c.restoreState()

    c.save()
    buf.seek(0)
    return PdfReader(buf).pages[0]


# ------------------------------------------------------------------ 主流程
def watermark_pdf(src_path, out_path, uid, wm_dir=None, tile=DEFAULT_TILE,
                  policy="uid", seed=None, verbose=False):
    wm_dir = wm_dir or TEMPLATE_DIR
    templates = list_templates(wm_dir)
    wm_file, wm_id = pick_template(uid, templates, policy, seed)
    angle, ox, oy = derive_params(uid)

    reader = PdfReader(src_path)
    if reader.is_encrypted and not reader.decrypt(""):
        raise ValueError("PDF 已加密且需要密码，无法加水印")
    if len(reader.pages) > MAX_PAGES:
        raise ValueError(f"页数超过 {MAX_PAGES}，拒绝处理")

    # pypdf 7 起页面必须先挂到 writer 才能 merge_page
    writer = PdfWriter(clone_from=reader)
    done = 0
    skipped = 0

    for page in writer.pages:
        w = float(page.mediabox.width)
        h = float(page.mediabox.height)
        rot = (page.rotation or 0) % 360
        ow, oh = (h, w) if rot in (90, 270) else (w, h)

        try:
            overlay = build_overlay(ow, oh, os.path.join(wm_dir, wm_file),
                                    angle, ox, oy, tile)
            if rot:
                overlay.rotate(rot)
            page.merge_page(overlay)
            done += 1
        except Exception as e:
            skipped += 1
            if verbose:
                print(f"  跳过一页：{e}", file=sys.stderr)

    writer.add_metadata({
        "/Author": f"uid:{uid}",
        "/Subject": f"wm:{wm_id} {wm_file} angle:{angle} offset:({ox},{oy})",
        "/Producer": "PDF-Watermark",
    })

    os.makedirs(os.path.dirname(os.path.abspath(out_path)), exist_ok=True)
    with open(out_path, "wb") as f:
        writer.write(f)

    return {
        "ok": True,
        "uid": int(uid),
        "watermark_id": wm_id,
        "template": wm_file,
        "angle": round(angle, 2),
        "offset_x": ox,
        "offset_y": oy,
        "pages": done,
        "skipped_pages": skipped,
        "out": os.path.abspath(out_path),
        "size_before": os.path.getsize(src_path),
        "size_after": os.path.getsize(out_path),
    }


# ------------------------------------------------------------------ CLI
def main():
    ap = argparse.ArgumentParser(description="PDF 暗水印（uid 派生，可离线反查）")
    ap.add_argument("--src", required=True, help="原 PDF 路径")
    ap.add_argument("--out", required=True, help="输出 PDF 路径")
    ap.add_argument("--uid", type=int, required=True, help="用户 ID")
    ap.add_argument("--templates", default=None, help="模板目录")
    ap.add_argument("--tile", type=int, default=DEFAULT_TILE, help="平铺块边长 pt")
    ap.add_argument("--random", action="store_true", help="图案改为随机（默认由 uid 决定）")
    ap.add_argument("--seed", type=int, default=None, help="随机种子（测试用）")
    args = ap.parse_args()

    try:
        info = watermark_pdf(
            args.src, args.out, args.uid,
            wm_dir=args.templates, tile=args.tile,
            policy="random" if args.random else "uid",
            seed=args.seed, verbose=True,
        )
        print(json.dumps(info, ensure_ascii=False))
    except Exception as e:
        print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False))
        sys.exit(2)


if __name__ == "__main__":
    main()
