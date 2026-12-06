# -*- coding: utf-8 -*-
"""
暗水印反查：拿到一份 PDF，反推它最可能是哪个 uid 下载的

策略（不依赖角度测量，避免同心圆这类旋转对称图案的歧义）：
  1. 认模板：把 5 套图案各转多个角度与文件里的暗纹比对，取分最高者
  2. 筛候选：模板由 uid % 5 决定，所以候选只剩「uid % 5 == 该模板序号」的人
  3. 逐个打分：对每个候选 uid 真实生成一次水印图案，与文件里的暗纹做相关匹配
  4. 分数最高的就是答案

全程离线，不需要查数据库。

用法：
    python identify.py --file 别人发来的.pdf --max-uid 500
"""
import argparse
import io
import json
import os
import sys
import tempfile

import cv2
import numpy as np
import pymupdf
from reportlab.pdfgen import canvas

try:
    from .app_paths import template_dir
except ImportError:
    from app_paths import template_dir

DEFAULT_DIR = os.path.dirname(os.path.abspath(__file__))
TEMPLATE_DIR = template_dir()
DPI = 200
DS = 3
TEXT_DARK = 175
WM_LOW = 236
WM_HIGH = 254
ANGLE_SCAN = np.arange(0.0, 90.0, 2.0)
CLIP_PT = 420.0            # 只渲染页面左下角 420×420pt 区域，速度提升约 5 倍
SLOT_TOL = 12              # 角度档位容差（±1.2°），覆盖模板识别时的角度误差


def _clip_rect(page_rect):
    w = min(CLIP_PT, float(page_rect.width))
    h = min(CLIP_PT, float(page_rect.height))
    # 左下角：PDF 坐标原点在左下
    return pymupdf.Rect(0, 0, w, h)


# ------------------------------------------------------------------ 证据
def load_evidence_mask(pdf_path, page_no=0):
    doc = pymupdf.open(pdf_path)
    if page_no >= len(doc):
        page_no = 0
    page = doc[page_no]
    clip = _clip_rect(page.rect)
    pix = page.get_pixmap(dpi=DPI, clip=clip)
    img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
    if pix.n == 4:
        img = cv2.cvtColor(img, cv2.COLOR_RGBA2RGB)
    gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
    gray = cv2.resize(gray, (gray.shape[1] // DS, gray.shape[0] // DS),
                      interpolation=cv2.INTER_AREA)

    text = (gray < TEXT_DARK).astype(np.uint8)
    text = cv2.dilate(text, np.ones((5, 5), np.uint8), 1)

    wm = ((gray >= WM_LOW) & (gray <= WM_HIGH) & (text == 0)).astype(np.uint8)
    return wm, page.rect.width, page.rect.height


# ------------------------------------------------------------------ 工具
def load_alpha(path):
    raw = np.fromfile(path, dtype=np.uint8)
    img = cv2.imdecode(raw, cv2.IMREAD_UNCHANGED)
    if img is None:
        return None
    if img.ndim == 3 and img.shape[2] == 4:
        return img[:, :, 3].astype(np.float32) / 255.0
    g = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY) if img.ndim == 3 else img
    return g.astype(np.float32) / 255.0


def rotate_expand(tile, deg):
    """把方块图案旋转任意角度，画布放大到 2 倍避免裁角"""
    h, w = tile.shape
    pad = int(max(h, w) * 1.42)
    canvas_img = np.zeros((pad, pad), np.float32)
    y0 = (pad - h) // 2
    x0 = (pad - w) // 2
    canvas_img[y0:y0 + h, x0:x0 + w] = tile
    M = cv2.getRotationMatrix2D((pad / 2, pad / 2), deg, 1.0)
    return cv2.warpAffine(canvas_img, M, (pad, pad), flags=cv2.INTER_LINEAR)


# ------------------------------------------------------------------ 1. 认模板
def _crop(tile, phi, tp):
    rot = rotate_expand(tile, phi)
    c = rot.shape[0] // 2
    half = tp // 2
    return rot[c - half:c - half + tp, c - half:c - half + tp]


def _match(ev, tpl):
    return float(cv2.matchTemplate(ev.astype(np.float32), tpl,
                                   cv2.TM_CCOEFF_NORMED).max())


def detect_template(ev, tile_pt, wm_dir, templates):
    """两段式：先用 3° 粗扫锁定最可能的两个模板，再对它们做 0.5° 细扫"""
    scale = DPI / 72.0 / DS
    tp = int(round(tile_pt * scale))

    tiles = {}
    for idx, name in enumerate(templates):
        alpha = load_alpha(os.path.join(wm_dir, name))
        if alpha is not None:
            tiles[idx] = cv2.resize(alpha, (tp, tp), interpolation=cv2.INTER_AREA)

    coarse = np.arange(-90.0, 90.0, 3.0)
    rough = {}
    for idx, t in tiles.items():
        best, phi0 = -1.0, 0.0
        for phi in coarse:
            v = _match(ev, _crop(t, phi, tp))
            if v > best:
                best, phi0 = v, float(phi)
        rough[idx] = (best, phi0)

    top2 = sorted(rough.items(), key=lambda kv: -kv[1][0])[:2]
    best_all = None
    for idx, (_, phi0) in top2:
        t = tiles[idx]
        best, best_phi = -1.0, phi0
        for phi in np.arange(phi0 - 4.0, phi0 + 4.0 + 0.01, 0.5):
            v = _match(ev, _crop(t, phi, tp))
            if v > best:
                best, best_phi = v, float(phi)
        if best_all is None or best > best_all["score"]:
            best_all = {"name": templates[idx], "index": idx,
                        "score": best, "phi": best_phi}

    return best_all


# ------------------------------------------------------------------ 2. 生成候选水印
def build_overlay_pdf(uid, w_pt, h_pt, tile, wm_dir, templates):
    from .pattern_embed import derive_params, pick_template

    wm_file, _ = pick_template(uid, templates, "uid")
    angle, ox, oy = derive_params(uid)

    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(w_pt, h_pt))
    c.saveState()
    c.translate(ox, oy)
    c.rotate(angle)
    for x in range(-tile, int(w_pt) + tile, tile):
        for y in range(-tile, int(h_pt) + tile, tile):
            c.drawImage(os.path.join(wm_dir, wm_file), x, y,
                        width=tile, height=tile, mask="auto")
    c.restoreState()
    c.save()
    buf.seek(0)
    return buf


def overlay_to_mask(pdf_buf, clip_w, clip_h):
    tmp = tempfile.NamedTemporaryFile(suffix=".pdf", delete=False)
    try:
        tmp.write(pdf_buf.getvalue())
        tmp.close()
        doc = pymupdf.open(tmp.name)
        pix = doc[0].get_pixmap(dpi=DPI, clip=pymupdf.Rect(0, 0, clip_w, clip_h))
        img = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
        if pix.n == 4:
            img = cv2.cvtColor(img, cv2.COLOR_RGBA2RGB)
        gray = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY)
        gray = cv2.resize(gray, (gray.shape[1] // DS, gray.shape[0] // DS),
                          interpolation=cv2.INTER_AREA)
        return ((gray < 254) & (gray > 150)).astype(np.uint8)
    finally:
        try:
            os.unlink(tmp.name)
        except OSError:
            pass


def score(ev, cand):
    if cand.shape != ev.shape:
        cand = cv2.resize(cand, (ev.shape[1], ev.shape[0]), interpolation=cv2.INTER_NEAREST)
    if cand.sum() == 0:
        return -1.0
    res = cv2.matchTemplate(ev.astype(np.float32), cand.astype(np.float32),
                            cv2.TM_CCOEFF_NORMED)
    return float(res.max())


# ------------------------------------------------------------------ 主流程
def identify(pdf_path, max_uid=500, tile=150, wm_dir=None, top=5, debug=False):
    from .pattern_embed import list_templates, derive_params, pick_template

    wm_dir = wm_dir or TEMPLATE_DIR
    templates = list_templates(wm_dir)

    ev, w_pt, h_pt = load_evidence_mask(pdf_path)
    if ev.sum() < 800:
        return {"ok": False, "error": "文件里没有可识别的水印（未加水印或被处理过）"}

    tm = detect_template(ev, tile, wm_dir, templates)
    if tm["score"] < 0.25:
        return {"ok": False,
                "error": f"水印特征不明显（最高匹配 {tm['score']:.2f}），可能被压缩或重排过"}

    # 用测出的角度收窄候选：theta = phi 映射到 (-45,45]，正负两种可能都保留
    phi = tm["phi"]
    theta_hint = ((phi + 45.0) % 90.0) - 45.0
    slots = set()
    for sign in (1, -1):
        base = int(round((sign * theta_hint + 5.0) * 10))
        for d in range(-SLOT_TOL, SLOT_TOL + 1):
            slots.add(max(0, min(100, base + d)))

    clip_w = min(CLIP_PT, float(w_pt))
    clip_h = min(CLIP_PT, float(h_pt))

    cands_uids = [
        u for u in range(1, max_uid + 1)
        if u % len(templates) == tm["index"] and (u * 37) % 101 in slots
    ]

    results = []
    for uid in cands_uids:
        try:
            m = overlay_to_mask(build_overlay_pdf(uid, w_pt, h_pt, tile, wm_dir, templates),
                                clip_w, clip_h)
            s = score(ev, m)
        except Exception:
            continue
        angle, ox, oy = derive_params(uid)
        wm_file, wm_id = pick_template(uid, templates, "uid")
        results.append({
            "uid": uid, "score": round(s, 4), "watermark_id": wm_id,
            "template": wm_file, "angle": round(angle, 2),
            "offset_x": ox, "offset_y": oy,
        })

    results.sort(key=lambda x: -x["score"])
    best = results[0]["score"] if results else -1
    second = results[1]["score"] if len(results) > 1 else 0

    out = {
        "ok": True,
        "file": os.path.abspath(pdf_path),
        "detected": {
            "template": tm["name"],
            "template_id": tm["index"] + 1,
            "template_score": round(tm["score"], 3),
            "angle_hint": round(theta_hint, 1),
            "searched": len(cands_uids),
        },
        "confidence": "high" if best - second > 0.15 else ("low" if best > 0.3 else "none"),
        "candidates": results[:top],
    }
    if debug:
        out["debug"] = {"evidence_pixels": int(ev.sum()), "best_phi": tm["phi"]}
    return out


def main():
    ap = argparse.ArgumentParser(description="暗水印反查：PDF → 候选 uid")
    ap.add_argument("--file", required=True)
    ap.add_argument("--max-uid", type=int, default=500, help="站点最大 uid")
    ap.add_argument("--tile", type=int, default=150)
    ap.add_argument("--templates", default=None)
    ap.add_argument("--top", type=int, default=5)
    ap.add_argument("--debug", action="store_true")
    args = ap.parse_args()

    try:
        r = identify(args.file, args.max_uid, args.tile, args.templates,
                     args.top, args.debug)
        print(json.dumps(r, ensure_ascii=False, indent=2))
    except Exception as e:
        print(json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False))
        sys.exit(2)


if __name__ == "__main__":
    main()
