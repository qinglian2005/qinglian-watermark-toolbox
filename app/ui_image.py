# -*- coding: utf-8 -*-
"""
图片盲水印工具（带图形界面）
功能：
  1. 文字水印：嵌入 / 提取（支持中文，无须原图）
  2. 图片水印：把 logo / 印章 / 二维码嵌入并提取还原
  3. 批量文字水印：给整个文件夹图片打同一文字盲水印
依赖：pip install blind-watermark opencv-python numpy pywavelets
"""
import os
import sys
import glob
import base64
import io
import csv
import json
import hashlib
import traceback
import webbrowser
from datetime import datetime
from difflib import SequenceMatcher

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

from blind_watermark import WaterMark, bw_notes
from blind_watermark.recover import estimate_crop_parameters, recover_crop

bw_notes.close()

IMG_TYPES = [("图片", "*.jpg *.jpeg *.png *.bmp *.webp"), ("所有文件", "*.*")]

# 鲁棒性档位：(d1, d2) 是 SVD 奇异值量化步长，越大水印嵌得越深、抗压缩越强，画面失真也越大。
# 实测（480×640 纹理图，文字水印）：
#   36/20（库默认）：JPEG70 可还原，JPEG40 起明显出错；PSNR≈37dB。
#   48/28（甜点）：  JPEG70/40/25 均可 100% 还原，JPEG15 仍失败；PSNR≈35dB，肉眼基本不可察。
#   再加大到 60/36、72/44 反而在中低压缩下变差，故不提供。
STRENGTH_MAP = {
    "隐蔽优先（库默认 36/20）": (36, 20),
    "均衡抗压缩（推荐 48/28）": (48, 28),
}
DEFAULT_STRENGTH_KEY = "均衡抗压缩（推荐 48/28）"

# 开源声明的开关键：换版本时改键名，可让老用户重新看到一次更新后的声明
ANNOUNCE_KEY = "announce_v2"


def _apply_strength(bwm, strength):
    d1, d2 = strength
    bwm.bwm_core.d1, bwm.bwm_core.d2 = d1, d2


def resource_path(name):
    """兼容开发目录与 PyInstaller 打包后的临时解压目录。"""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    for cand in (os.path.join(base, "app", "assets"), os.path.join(base, "assets")):
        p = os.path.join(cand, name)
        if os.path.exists(p):
            return p
    return os.path.join(base, "app", "assets", name)


# ====================== 后端：中文路径读写 ======================
def imread_unicode(path, flags=cv2.IMREAD_COLOR):
    data = np.fromfile(path, dtype=np.uint8)
    img = cv2.imdecode(data, flags)
    if img is None:
        raise FileNotFoundError(f"图片读取失败: {path}")
    return img


def imwrite_unicode(path, img, params=None):
    ext = os.path.splitext(path)[1]
    ok, buf = cv2.imencode(ext, img, params or [])
    if not ok:
        raise IOError(f"图片编码失败: {path}")
    buf.tofile(path)


# ====================== 后端：图片指纹哈希 ======================
def sha256_file(path):
    """对图片原始字节算 SHA256，用于文件完整性校验。"""
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def phash_img(img_arr, hash_size=8):
    """DCT 感知哈希（pHash），返回十六进制字符串；相似图哈希距离小。"""
    gray = cv2.cvtColor(img_arr, cv2.COLOR_BGR2GRAY)
    size = hash_size * 4
    resized = cv2.resize(gray, (size, size))
    d = cv2.dct(np.float32(resized))
    d = d[:hash_size, :hash_size]
    med = np.median(d[1:])  # 去掉直流分量后取中位数做阈值
    bits = (d > med).flatten()
    return "".join("1" if b else "0" for b in bits)


def phash_hex(bits):
    return f"{int(bits, 2):0{len(bits)//4}x}"


def hamming(h1, h2):
    return sum(a != b for a, b in zip(h1, h2))


def image_fingerprint(path):
    """返回 {sha256, phash}，读图失败时字段为空串。"""
    try:
        arr = imread_unicode(path)
        return {"sha256": sha256_file(path), "phash": phash_hex(phash_img(arr))}
    except Exception:
        return {"sha256": "", "phash": ""}


def fingerprint_arr(arr):
    """对内存图片数组算指纹（PNG 编码字节的 SHA256 + pHash）。"""
    ok, buf = cv2.imencode(".png", arr)
    return {"sha256": hashlib.sha256(buf.tobytes()).hexdigest(),
            "phash": phash_hex(phash_img(arr))}


# ====================== 后端：文字水印 ======================
def embed_text(img_path, wm_text, out_path, password_wm=1, password_img=1, strength=(36, 20)):
    bwm = WaterMark(password_wm=password_wm, password_img=password_img)
    _apply_strength(bwm, strength)
    bwm.read_img(img=imread_unicode(img_path))
    bwm.read_wm(wm_text, mode="str")
    bit_len = len(bwm.wm_bit)
    embed_img = bwm.embed()
    imwrite_unicode(out_path, embed_img)
    return bit_len


def extract_text(img_path, bit_len, password_wm=1, password_img=1, strength=(36, 20)):
    bwm = WaterMark(password_wm=password_wm, password_img=password_img)
    _apply_strength(bwm, strength)
    return bwm.extract(embed_img=imread_unicode(img_path), wm_shape=bit_len, mode="str")


# ====================== 后端：图片水印 ======================
def embed_image_wm(img_path, wm_img_path, out_path, password_wm=1, password_img=1, strength=(36, 20)):
    wm_gray = imread_unicode(wm_img_path, flags=cv2.IMREAD_GRAYSCALE)
    h, w = wm_gray.shape
    wm_bit = (wm_gray.flatten() > 128)  # 二值化，绕开库内不支持中文路径的 imread
    bwm = WaterMark(password_wm=password_wm, password_img=password_img)
    _apply_strength(bwm, strength)
    bwm.read_img(img=imread_unicode(img_path))
    bwm.read_wm(wm_bit, mode="bit")
    embed_img = bwm.embed()
    imwrite_unicode(out_path, embed_img)
    return h, w


def extract_image_wm(img_path, wm_shape, out_wm_path, password_wm=1, password_img=1, strength=(36, 20)):
    bwm = WaterMark(password_wm=password_wm, password_img=password_img)
    _apply_strength(bwm, strength)
    embed_img = imread_unicode(img_path)
    bwm.wm_size = int(np.array(wm_shape).prod())
    wm_avg = bwm.bwm_core.extract(img=embed_img, wm_shape=wm_shape)
    wm = bwm.extract_decrypt(wm_avg)
    wm_img = 255 * wm.reshape(wm_shape[0], wm_shape[1])
    imwrite_unicode(out_wm_path, wm_img)


# ====================== 后端：嵌入（返回内存数组） ======================
def embed_text_array(img_path, wm_text, password_wm=1, password_img=1, strength=(36, 20)):
    """嵌入文字水印，返回 (嵌入后图片数组, bit 长度)，不落盘。"""
    bwm = WaterMark(password_wm=password_wm, password_img=password_img)
    _apply_strength(bwm, strength)
    bwm.read_img(img=imread_unicode(img_path))
    bwm.read_wm(wm_text, mode="str")
    bit_len = len(bwm.wm_bit)
    embed_img = bwm.embed()
    return embed_img, bit_len


def extract_detail(embed_img, bit_len, password_wm=1, password_img=1, strength=(36, 20)):
    """提取文字水印，返回 {text, confidence, avg}。confidence 为 bit 平均确定度 0~1，越高越确定。"""
    bwm = WaterMark(password_wm=password_wm, password_img=password_img)
    _apply_strength(bwm, strength)
    try:
        text = bwm.extract(embed_img=embed_img, wm_shape=bit_len, mode="str")
    except Exception:
        text = "（无法解码）"
    try:
        avg = bwm.bwm_core.extract(img=embed_img, wm_shape=bit_len)
        avg_dec = bwm.extract_decrypt(avg)
        confidence = float(np.mean(np.abs(avg_dec - 0.5) * 2))
    except Exception:
        avg_dec = None
        confidence = 0.0
    return {"text": text, "confidence": round(confidence, 3), "avg": avg_dec}


def _extract_array(embed_img, bit_len, password_wm=1, password_img=1, strength=(36, 20)):
    return extract_detail(embed_img, bit_len, password_wm, password_img, strength)["text"]


# ====================== 后端：文本比对 ======================
def compare_text(original, extracted):
    """返回 {ratio, verdict, ok}。verdict: 通过 / 存疑 / 失败。"""
    if extracted is None:
        return {"ratio": 0.0, "verdict": "失败", "ok": False}
    ratio = SequenceMatcher(None, original, extracted).ratio()
    if extracted == original:
        verdict, ok = "通过", True
    elif ratio >= 0.8:
        verdict, ok = "存疑", False
    else:
        verdict, ok = "失败", False
    return {"ratio": round(ratio, 3), "verdict": verdict, "ok": ok}


# ====================== 后端：历史记录留存 ======================
def _history_path():
    base = os.path.join(os.path.expanduser("~"), ".qinglian_wm")
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, "history.json")


def load_history():
    try:
        with open(_history_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except Exception:
        return []


def append_history(record):
    history = load_history()
    history.append(record)
    history = history[-500:]  # 最多保留 500 条
    try:
        with open(_history_path(), "w", encoding="utf-8") as f:
            json.dump(history, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def clear_history():
    try:
        with open(_history_path(), "w", encoding="utf-8") as f:
            json.dump([], f)
    except Exception:
        pass


def _config_path():
    base = os.path.join(os.path.expanduser("~"), ".qinglian_wm")
    os.makedirs(base, exist_ok=True)
    return os.path.join(base, "config.json")


def load_config():
    try:
        with open(_config_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_config(cfg):
    try:
        with open(_config_path(), "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


# ====================== 后端：攻击矩阵 ======================
def _jpeg_compress(img, quality):
    ok, buf = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, quality])
    return cv2.imdecode(buf, cv2.IMREAD_COLOR)


def _resize_back(img, scale):
    h, w = img.shape[:2]
    small = cv2.resize(img, (max(1, round(w * scale)), max(1, round(h * scale))))
    return cv2.resize(small, (w, h))


def _crop_raw(img, ratio=0.6):
    """裁中间 ratio 区域，返回裁剪后的小图（不补全、不拉伸）。"""
    h, w = img.shape[:2]
    nw, nh = round(w * ratio), round(h * ratio)
    x1, y1 = (w - nw) // 2, (h - nh) // 2
    return img[y1:y1 + nh, x1:x1 + nw]


def _recover_crop(full, ratio=0.6):
    """裁剪后借助完整图做模板匹配，反裁剪填补回原尺寸（官方 recover 流程）。"""
    cropped = _crop_raw(full, ratio)
    loc, ori_shape, _, _ = estimate_crop_parameters(ori_img=full, tem_img=cropped)
    recovered = recover_crop(tem_img=cropped, loc=loc, image_o_shape=ori_shape)
    return recovered.astype(np.uint8)


def recover_and_extract(full_arr, cropped_arr, bit_len, password_wm=1, password_img=1, strength=(36, 20)):
    """用留存的完整原图做模板，把外部被裁图反裁剪补全后提取水印。
    返回 {text, confidence, loc, score, scale, recovered}。"""
    loc, ori_shape, score, scale = estimate_crop_parameters(ori_img=full_arr, tem_img=cropped_arr)
    recovered = recover_crop(tem_img=cropped_arr, loc=loc, image_o_shape=ori_shape)
    recovered = recovered.astype(np.uint8)
    detail = extract_detail(recovered, bit_len, password_wm, password_img, strength)
    return {"text": detail["text"], "confidence": detail["confidence"],
            "loc": loc, "score": score, "scale": scale, "recovered": recovered}


def rotate_recover_extract(img_arr, angle, bit_len, password_wm=1, password_img=1, strength=(36, 20)):
    """按已知角度反向回正后提取水印。angle 为原图被顺时针旋转的角度（度）。"""
    back = _rotate(img_arr, -angle)
    detail = extract_detail(back, bit_len, password_wm, password_img, strength)
    return {"text": detail["text"], "confidence": detail["confidence"],
            "back": back, "angle": angle}


def scan_rotate_extract(img_arr, wm_text, bit_len, password_wm=1, password_img=1,
                        strength=(36, 20), max_angle=45):
    """角度未知时，两级扫描 ±max_angle：先步长 3° 粗扫，再在最佳角 ±3° 内 1° 精扫。
    返回最佳结果 {angle, text, confidence, ratio, verdict, back}；全部失败返回 None。"""
    def _try(ang):
        back = _rotate(img_arr, -ang)
        detail = extract_detail(back, bit_len, password_wm, password_img, strength)
        cmp = compare_text(wm_text, detail["text"])
        return {"angle": ang, "text": detail["text"], "confidence": detail["confidence"],
                "ratio": cmp["ratio"], "verdict": cmp["verdict"], "back": back}

    best = None
    coarse = list(range(-max_angle, max_angle + 1, 3))
    for ang in coarse:
        try:
            cand = _try(ang)
            if best is None or (cand["ratio"], cand["confidence"]) > (best["ratio"], best["confidence"]):
                best = cand
        except Exception:
            continue
    if best is not None:
        center = best["angle"]
        fine = [a for a in range(center - 3, center + 4) if -max_angle <= a <= max_angle]
        for ang in fine:
            try:
                cand = _try(ang)
                if (cand["ratio"], cand["confidence"]) > (best["ratio"], best["confidence"]):
                    best = cand
            except Exception:
                continue
    return best


def _bright(img, ratio):
    out = np.clip(img * ratio, 0, 255).astype(np.uint8)
    return out


def _salt_pepper(img, ratio):
    out = img.copy()
    h, w = out.shape[:2]
    mask = np.random.rand(h, w) < ratio
    out[mask] = 255
    return out


def _rotate(img, angle):
    h, w = img.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2, h / 2), angle, 1)
    return cv2.warpAffine(img, m, (w, h), borderValue=(255, 255, 255))


def _rotate_recover(img, angle):
    """旋转 angle 后再按 -angle 反向回正（官方还原口径），返回可提取的还原图。"""
    return _rotate(_rotate(img, angle), -angle)


def _shelter(img, ratio, n=2):
    out = img.copy()
    h, w = out.shape[:2]
    for _ in range(n):
        y = np.random.randint(0, max(1, h - int(h * ratio)))
        x = np.random.randint(0, max(1, w - int(w * ratio)))
        out[y:y + int(h * ratio), x:x + int(w * ratio)] = 255
    return out


def attack_items(embed_img):
    """返回 [(攻击名, 参数描述, 处理函数 fn(完整水印图)->待提取图), ...]。"""
    return [
        ("基准（无攻击）", "原图直接提取", lambda f: f),
        ("JPEG 压缩", "质量 70", lambda f: _jpeg_compress(f, 70)),
        ("JPEG 压缩", "质量 40", lambda f: _jpeg_compress(f, 40)),
        ("缩放攻击", "缩小 0.5 再放回", lambda f: _resize_back(f, 0.5)),
        ("裁剪（裸图）", "裁中间 60%，未补全", lambda f: _crop_raw(f, 0.6)),
        ("裁剪 + 反裁剪恢复", "裁中间 60%，模板定位补全", lambda f: _recover_crop(f, 0.6)),
        ("亮度降低", "亮度 ×0.7", lambda f: _bright(f, 0.7)),
        ("亮度升高", "亮度 ×1.3", lambda f: _bright(f, 1.3)),
        ("椒盐噪声", "噪声密度 1%", lambda f: _salt_pepper(f, 0.01)),
        ("旋转（裸图）", "旋转 15°，未还原", lambda f: _rotate(f, 15)),
        ("旋转 + 反旋转恢复", "旋转 15° 后反向回正", lambda f: _rotate_recover(f, 15)),
        ("局部遮挡", "2 块各 12%", lambda f: _shelter(f, 0.12, 2)),
    ]


def run_stress_test(embed_img, wm_text, bit_len, password_wm, password_img, strength=(36, 20)):
    """对攻击矩阵逐项提取并比对，返回结果列表。"""
    results = []
    for name, param, fn in attack_items(embed_img):
        try:
            attacked = fn(embed_img)
            detail = extract_detail(attacked, bit_len, password_wm, password_img, strength)
            cmp = compare_text(wm_text, detail["text"])
            results.append({
                "attack": name, "param": param, "extracted": detail["text"],
                "ratio": cmp["ratio"], "verdict": cmp["verdict"],
                "confidence": detail["confidence"],
            })
        except Exception as e:
            results.append({
                "attack": name, "param": param,
                "extracted": f"提取失败：{type(e).__name__}",
                "ratio": 0.0, "verdict": "失败", "confidence": 0.0,
            })
    return results


def batch_verify(folder, wm_text, bit_len, password_wm, password_img, strength=(36, 20)):
    """批量核验文件夹内图片，返回汇总列表（含相似度、判定、置信度、指纹哈希）。"""
    files = []
    for ext in ("*.jpg", "*.jpeg", "*.png", "*.bmp", "*.webp"):
        files += glob.glob(os.path.join(folder, ext))
    files.sort()
    results = []
    for img_path in files:
        name = os.path.basename(img_path)
        try:
            arr = imread_unicode(img_path)
            detail = extract_detail(arr, bit_len, password_wm, password_img, strength)
            cmp = compare_text(wm_text, detail["text"])
            fp = image_fingerprint(img_path)
            results.append({
                "file": name, "path": img_path,
                "extracted": detail["text"], "ratio": cmp["ratio"],
                "verdict": cmp["verdict"], "confidence": detail["confidence"],
                "sha256": fp["sha256"], "phash": fp["phash"],
            })
        except Exception as e:
            results.append({
                "file": name, "path": img_path, "extracted": f"提取失败：{type(e).__name__}",
                "ratio": 0.0, "verdict": "失败", "confidence": 0.0,
                "sha256": "", "phash": "",
            })
    return results


def export_batch_csv(results, out_path):
    """批量核验结果导出 CSV（UTF-8 BOM，Excel 直接打开不乱码）。"""
    with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["文件名", "提取结果", "相似度", "判定", "置信度", "SHA256", "pHash"])
        for r in results:
            w.writerow([r["file"], r["extracted"], f"{r['ratio']*100:.1f}%",
                         r["verdict"], f"{r['confidence']*100:.1f}%",
                         r["sha256"], r["phash"]])


# ====================== 后端：HTML 核验报告 ======================
def _img_to_b64(img):
    ok, buf = cv2.imencode(".png", img)
    return base64.b64encode(buf.tobytes()).decode("ascii")


def build_html_report(meta, results, embed_img=None):
    verdict_color = {"通过": "#1e9e6a", "存疑": "#e8923a", "失败": "#d9534f"}
    rows = []
    counts = {"通过": 0, "存疑": 0, "失败": 0}
    for r in results:
        counts[r["verdict"]] += 1
        color = verdict_color[r["verdict"]]
        conf = r.get("confidence")
        conf_txt = f"{conf * 100:.1f}%" if isinstance(conf, (int, float)) else "—"
        rows.append(
            f"<tr>"
            f"<td>{r['attack']}</td><td>{r['param']}</td>"
            f"<td class='wm'>{str(r['extracted'])}</td>"
            f"<td>{r['ratio'] * 100:.1f}%</td>"
            f"<td>{conf_txt}</td>"
            f"<td style='color:{color};font-weight:600'>{r['verdict']}</td>"
            f"</tr>"
        )
    img_html = ""
    if embed_img is not None:
        img_html = f"<div class='img-box'><span>嵌入水印后的图片</span><img src='data:image/png;base64,{_img_to_b64(embed_img)}' /></div>"

    sha = meta.get("sha256", "")
    ph = meta.get("phash", "")
    recover = meta.get("recover")
    recover_html = ""
    if recover:
        loc = recover.get("loc")
        recover_html = (
            f"<div><b>反裁剪定位：</b>位置 {loc}　匹配分 {recover.get('score', 0):.3f}　"
            f"缩放 {recover.get('scale', 1):.2f}×</div>"
        )
    rotate = meta.get("rotate")
    rotate_html = ""
    if rotate:
        auto = "（自动扫描）" if rotate.get("auto") else ""
        rotate_html = f"<div><b>反旋转回正：</b>角度 {rotate.get('angle', 0):g}°{auto}</div>"

    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8">
<title>盲水印核验报告 - {meta.get('wm_text', '')}</title>
<style>
  body{{font-family:"Microsoft YaHei",sans-serif;background:#f4f8f7;color:#23423c;margin:0;padding:28px}}
  .wrap{{max-width:960px;margin:0 auto}}
  h1{{color:#1f6f5c;font-size:24px;margin:0 0 6px}}
  .sub{{color:#6b8a82;font-size:13px;margin-bottom:20px}}
  .meta{{background:#fff;border:1px solid #dcebe7;border-radius:12px;padding:16px 20px;margin-bottom:18px;display:grid;grid-template-columns:1fr 1fr;gap:8px 24px}}
  .meta b{{color:#1f6f5c;margin-right:6px}}
  table{{width:100%;border-collapse:collapse;background:#fff;border-radius:12px;overflow:hidden}}
  th,td{{padding:10px 12px;border-bottom:1px solid #e7f0ee;font-size:13px;text-align:left}}
  th{{background:#1f6f5c;color:#fff}}
  td.wm{{font-family:Consolas,monospace}}
  .summary{{display:flex;gap:14px;margin:16px 0}}
  .card{{flex:1;background:#fff;border:1px solid #dcebe7;border-radius:12px;padding:14px;text-align:center}}
  .card .num{{font-size:26px;font-weight:700}}
  .img-box{{margin-top:18px;background:#fff;border:1px solid #dcebe7;border-radius:12px;padding:16px}}
  .img-box span{{font-size:13px;color:#6b8a82;display:block;margin-bottom:8px}}
  .img-box img{{max-width:320px;border-radius:8px}}
  .hash{{font-family:Consolas,monospace;font-size:12px}}
</style></head>
<body><div class="wrap">
  <h1>🌸 盲水印核验报告</h1>
  <div class="sub">生成时间：{meta.get('time', '')}　·　程序版本 {meta.get('version', '')}</div>
  <div class="meta">
    <div><b>原图：</b>{meta.get('origin', '—')}</div>
    <div><b>水印文字：</b>{meta.get('wm_text', '—')}</div>
    <div><b>bit 长度：</b>{meta.get('bit_len', '—')}</div>
    <div><b>水印密码 / 分块密码：</b>{meta.get('pwd', '—')}</div>
    <div><b>鲁棒性档位：</b>{meta.get('strength', '—')}</div>
    <div class="hash"><b>SHA256：</b>{sha or '—'}</div>
    <div class="hash"><b>pHash：</b>{ph or '—'}</div>
    {recover_html}
    {rotate_html}
  </div>
  <div class="summary">
    <div class="card"><div class="num" style="color:#1e9e6a">{counts['通过']}</div><div>通过</div></div>
    <div class="card"><div class="num" style="color:#e8923a">{counts['存疑']}</div><div>存疑</div></div>
    <div class="card"><div class="num" style="color:#d9534f">{counts['失败']}</div><div>失败</div></div>
  </div>
  <table><thead><tr><th>攻击类型</th><th>参数</th><th>提取结果</th><th>相似度</th><th>置信度</th><th>判定</th></tr></thead>
  <tbody>{''.join(rows)}</tbody></table>
  {img_html}
</div></body></html>"""


# ====================== 后端：报告长图 / PDF ======================
REPORT_FONT_CANDIDATES_BD = (
    r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\msyh.ttc",
    r"C:\Windows\Fonts\simhei.ttf", r"C:\Windows\Fonts\simsun.ttc",
)
REPORT_FONT_CANDIDATES_RG = (
    r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf",
    r"C:\Windows\Fonts\simsun.ttc", r"C:\Windows\Fonts\Deng.ttf",
)
REPORT_VERDICT_COLOR = {"通过": (30, 158, 106), "存疑": (232, 146, 58), "失败": (217, 83, 79)}


def _first_existing(paths):
    for p in paths:
        if os.path.exists(p):
            return p
    return None


REPORT_FONT_BD = _first_existing(REPORT_FONT_CANDIDATES_BD)
REPORT_FONT_RG = _first_existing(REPORT_FONT_CANDIDATES_RG)


def _report_font(size, bold=False):
    """取中文字体；目标机器没有雅黑时退回黑体/宋体/系统默认，保证报告能导出。"""
    path = REPORT_FONT_BD if bold else REPORT_FONT_RG
    if path:
        try:
            return ImageFont.truetype(path, size)
        except Exception:  # noqa: BLE001
            pass
    try:
        return ImageFont.load_default(size)      # Pillow >= 10.1
    except TypeError:
        return ImageFont.load_default()


def render_report_image(meta, results, embed_img=None):
    W = 1000
    row_h, header_h = 36, 42
    n = len(results)
    thumb_h = 280 if embed_img is not None else 0
    meta_y = 110
    meta_rows = 7  # 5 条 meta + 哈希两行 + 可选定位/回正行
    sy = meta_y + meta_rows * 26 + 16
    H = sy + 80 + n * row_h + 50 + thumb_h
    canvas = Image.new("RGB", (W, H), (244, 248, 247))
    d = ImageDraw.Draw(canvas)

    # 标题
    d.text((30, 28), "盲水印核验报告", font=_report_font(30, True), fill=(31, 111, 92))
    d.text((30, 76), f"生成时间：{meta.get('time', '')}　·　程序版本 {meta.get('version', '')}",
           font=_report_font(16), fill=(107, 138, 130))

    # 元信息两列
    meta_lines = [
        ("原图", meta.get("origin", "—")), ("水印文字", meta.get("wm_text", "—")),
        ("bit 长度", str(meta.get("bit_len", "—"))), ("密码 / 分块密码", meta.get("pwd", "—")),
        ("鲁棒性档位", meta.get("strength", "—")),
    ]
    y = meta_y
    for i, (k, v) in enumerate(meta_lines):
        col = i % 2
        row = i // 2
        x = 30 + col * 480
        label = f"{k}："
        lw = d.textlength(label, font=_report_font(16, True))
        d.text((x, y + row * 26), label, font=_report_font(16, True), fill=(31, 111, 92))
        d.text((x + lw + 8, y + row * 26), str(v), font=_report_font(16), fill=(35, 66, 60))
    # 哈希
    sha, ph = meta.get("sha256", ""), meta.get("phash", "")
    d.text((30, y + 3 * 26), "SHA256：", font=_report_font(15, True), fill=(31, 111, 92))
    d.text((150, y + 3 * 26), sha or "—", font=_report_font(13), fill=(35, 66, 60))
    d.text((30, y + 4 * 26), "pHash：", font=_report_font(15, True), fill=(31, 111, 92))
    d.text((150, y + 4 * 26), ph or "—", font=_report_font(13), fill=(35, 66, 60))
    recover = meta.get("recover")
    if recover:
        d.text((30, y + 5 * 26), "反裁剪定位：", font=_report_font(15, True), fill=(31, 111, 92))
        d.text((150, y + 5 * 26),
               f"位置 {recover.get('loc')}　匹配分 {recover.get('score', 0):.3f}　缩放 {recover.get('scale', 1):.2f}×",
               font=_report_font(13), fill=(35, 66, 60))
    rotate = meta.get("rotate")
    if rotate:
        auto = "（自动扫描）" if rotate.get("auto") else ""
        d.text((30, y + 6 * 26), "反旋转回正：", font=_report_font(15, True), fill=(31, 111, 92))
        d.text((150, y + 6 * 26), f"角度 {rotate.get('angle', 0):g}°{auto}",
               font=_report_font(13), fill=(35, 66, 60))

    # 汇总
    counts = {"通过": 0, "存疑": 0, "失败": 0}
    for r in results:
        counts[r["verdict"]] += 1
    cards = [("通过", counts["通过"], (30, 158, 106)), ("存疑", counts["存疑"], (232, 146, 58)),
             ("失败", counts["失败"], (217, 83, 79))]
    for i, (label, num, color) in enumerate(cards):
        cx = 30 + i * 300
        d.rounded_rectangle((cx, sy, cx + 280, sy + 64), radius=12, fill=(255, 255, 255), outline=(220, 235, 231))
        d.text((cx + 20, sy + 12), str(num), font=_report_font(26, True), fill=color)
        d.text((cx + 100, sy + 22), label, font=_report_font(16), fill=(35, 66, 60))

    # 表格
    cols = [("攻击类型", 160), ("参数", 170), ("提取结果", 290), ("相似度", 110), ("置信度", 110), ("判定", 110)]
    ty = sy + 80
    x = 30
    d.rectangle((30, ty, W - 30, ty + header_h), fill=(31, 111, 92))
    cx = x
    for name, cw in cols:
        d.text((cx + 10, ty + 11), name, font=_report_font(15, True), fill=(255, 255, 255))
        cx += cw
    ty += header_h
    for idx, r in enumerate(results):
        bg = (255, 255, 255) if idx % 2 == 0 else (238, 246, 243)
        d.rectangle((30, ty, W - 30, ty + row_h), fill=bg)
        conf = r.get("confidence")
        conf_txt = f"{conf * 100:.1f}%" if isinstance(conf, (int, float)) else "—"
        cells = [r["attack"], r["param"], str(r["extracted"]),
                 f"{r['ratio'] * 100:.1f}%", conf_txt, r["verdict"]]
        cx = x
        for (name, cw), val, ci in zip(cols, cells, range(len(cells))):
            fill = REPORT_VERDICT_COLOR.get(r["verdict"], (35, 66, 60)) if ci == 5 else (35, 66, 60)
            d.text((cx + 10, ty + 10), str(val)[:24], font=_report_font(13), fill=fill)
            cx += cw
        ty += row_h

    # 嵌入图缩略
    if embed_img is not None:
        thumb = Image.fromarray(cv2.cvtColor(embed_img.astype(np.uint8), cv2.COLOR_BGR2RGB))
        thumb.thumbnail((360, thumb_h))
        iy = ty + 20
        canvas.paste(thumb, (30, iy))
        d.text((420, iy + 20), "嵌入水印后的图片", font=_report_font(16), fill=(107, 138, 130))

    return canvas


def export_report(meta, results, embed_img, out_path):
    """按扩展名导出报告：.html / .png / .pdf。"""
    ext = os.path.splitext(out_path)[1].lower()
    if ext == ".html":
        with open(out_path, "w", encoding="utf-8") as f:
            f.write(build_html_report(meta, results, embed_img))
    elif ext == ".pdf":
        image = render_report_image(meta, results, embed_img)
        image.save(out_path, "PDF", resolution=110.0)
    else:
        render_report_image(meta, results, embed_img).save(out_path, quality=95)


# ====================== 图形界面 ======================
class ImageSection(ttk.Frame):
    """图片盲水印模块（原独立 GUI 的五个页签，整体嵌入统一工具箱）。"""

    PAGES = ("文字水印", "图片水印", "批量文字水印", "暴力测试 / 核验", "批量核验 / 记录")

    def __init__(self, master):
        super().__init__(master)

        # 暴力测试 / 核验结果缓存
        self.stress_results = []
        self.stress_img = None
        self.stress_meta = {}

        # 五个页面互为兄弟、同父容器，由主窗口切换 pack
        self.tab_text = ttk.Frame(self)
        self.tab_img = ttk.Frame(self)
        self.tab_batch = ttk.Frame(self)
        self.tab_stress = ttk.Frame(self)
        self.tab_verify = ttk.Frame(self)
        self.pages = [self.tab_text, self.tab_img, self.tab_batch,
                      self.tab_stress, self.tab_verify]

        self._build_text_tab()
        self._build_img_tab()
        self._build_batch_tab()
        self._build_stress_tab()
        self._build_verify_tab()

    def show_announcement(self, force=False):
        """进软件时的开源声明；force=True 时忽略「不再显示」，供总览页手动查看。"""
        if not force and load_config().get(ANNOUNCE_KEY):
            return
        self._show_announcement(force)

    def _show_announcement(self, force=False):
        """启动声明：明确「这是基于开源项目的修改版」，并给出上游归属、本地改动与许可全文。"""
        repo_url = "https://github.com/guofei9987/blind_watermark"
        lic_dir = os.path.dirname(resource_path("licenses/NOTICE.txt"))

        top = self.winfo_toplevel()
        win = tk.Toplevel(top)
        win.title("开源声明与许可")
        win.geometry("700x640")
        win.resizable(False, False)
        win.transient(top)
        win.grab_set()

        ttk.Label(win, text="关于本软件的来源", font=("", 16, "bold"),
                  foreground="#1f6f5c").pack(pady=(18, 2))
        ttk.Label(win, text="本软件是开源项目的修改版，不是原作者发布的官方版本",
                  foreground="#b8894a", font=("", 11, "bold")).pack(pady=(0, 8))

        body = (
            "【上游项目】\n"
            "本软件的图片盲水印功能（文字水印、图片水印、批量嵌入、核验报告、反裁剪/反旋转恢复）"
            "基于 MIT 协议开源项目 blind_watermark 二次开发。\n"
            "本项目未复制其源码，而是通过 pip 依赖 blind-watermark==0.4.4 调用其算法能力。\n"
            "\n"
            "  项目名   blind_watermark\n"
            "  作者     guofei9987 及贡献者\n"
            "  地址     " + repo_url + "\n"
            "  版本     0.4.4\n"
            "  许可     MIT　Copyright (c) 2019 guofei9987\n"
            "\n"
            "【本地做了什么修改】\n"
            "· 把上游的命令行用法改成 Tkinter 桌面程序，并接入本工具箱的统一界面；\n"
            "· 新增批量嵌入、12 项攻击矩阵暴力测试、单图/批量核验；\n"
            "· 新增 HTML / 长图 PNG / PDF 核验报告，含 SHA256 与 pHash 指纹；\n"
            "· 新增历史记录（最多 500 条）、鲁棒性档位（36/20、48/28）、反裁剪与反旋转恢复；\n"
            "· 新增中文路径读写、免原图提取封装。\n"
            "\n"
            "【许可与义务】\n"
            "· 上游 MIT 许可要求：分发本软件时须保留其版权声明与许可声明。本包内 licenses\\ 目录"
            "已附上游许可全文（NOTICE.txt）。\n"
            "· 本软件整体以 AGPL-3.0 发布（licenses\\LICENSE-QingLian.txt 为全文）：可自由使用、"
            "修改、再分发；但若你把修改后的版本对外分发，或部署成网络服务供他人使用，"
            "须以同一许可公开对应源码。本机自用或团队内部使用不产生额外义务。\n"
            "· PDF 字符水印、PDF 图案水印、下载站为本地原创实现，随本软件一并以 AGPL-3.0 发布。\n"
            "· 其余第三方组件（PyMuPDF、pypdf、reportlab、OpenCV 等）的许可见 "
            "licenses\\THIRD-PARTY.md。其中 PyMuPDF 同为 AGPL-3.0，与本软件许可一致，"
            "对外分发时随源码一并提供即已满足其要求。\n"
            "\n"
            "【使用须知】\n"
            "1. 提取水印时，两个密码、bit 长度、鲁棒性档位必须与嵌入时完全一致。\n"
            "2. 仅可用于你拥有版权或已获授权的文件之溯源、保护与核验。\n"
            "3. 本软件按「现状」提供，不作任何明示或默示担保。"
        )
        text = tk.Text(win, width=76, height=19, wrap="word", relief="flat",
                       bg="#f4f8f7", fg="#23423c", font=("", 10), padx=14, pady=10)
        text.pack(padx=18, pady=(0, 6), fill="both", expand=True)
        text.insert("1.0", body)
        text.configure(state="disabled")

        bar = ttk.Frame(win)
        bar.pack(fill="x", padx=18)

        def open_lic():
            try:
                os.startfile(lic_dir)
            except Exception as e:  # noqa: BLE001
                messagebox.showwarning("打不开目录", "许可文件位于：\n%s\n\n(%s)" % (lic_dir, e),
                                       parent=win)

        ttk.Button(bar, text="查看许可全文", command=open_lic).pack(side="left")
        link = ttk.Label(bar, text="打开上游 GitHub 项目", foreground="#1f6f5c", cursor="hand2",
                         font=("", 10, "underline"))
        link.pack(side="left", padx=12)
        link.bind("<Button-1>", lambda e: webbrowser.open(repo_url))

        dismiss = tk.BooleanVar(value=False)
        ttk.Checkbutton(bar, text="下次启动不再显示", variable=dismiss).pack(side="right")

        def on_ok():
            if dismiss.get():
                cfg = load_config()
                cfg[ANNOUNCE_KEY] = True
                save_config(cfg)
            win.destroy()

        ttk.Button(win, text="我知道了", command=on_ok).pack(pady=10)
        self.wait_window(win)

    # ---------- 通用小部件 ----------
    @staticmethod
    def _label(frame, row, text, col=0):
        ttk.Label(frame, text=text).grid(row=row, column=col, sticky="e", padx=6, pady=6)

    def _file_row(self, frame, row, var, label, save=False):
        self._label(frame, row, label)
        ent = ttk.Entry(frame, textvariable=var)
        ent.grid(row=row, column=1, columnspan=2, sticky="we", padx=4, pady=6)

        def browse():
            if save:
                path = filedialog.asksaveasfilename(
                    defaultextension=".png",
                    filetypes=[("PNG", "*.png"), ("JPEG", "*.jpg"), ("所有", "*.*")])
            else:
                path = filedialog.askopenfilename(filetypes=IMG_TYPES)
            if path:
                var.set(path)

        ttk.Button(frame, text="浏览…", command=browse).grid(row=row, column=3, padx=6, pady=6)

    @staticmethod
    def _pwd(pwd_str, default=1):
        try:
            return int(pwd_str.strip()) if pwd_str.strip() else default
        except ValueError:
            return default

    @staticmethod
    def _strength_tuple(key):
        return STRENGTH_MAP.get(key, STRENGTH_MAP[DEFAULT_STRENGTH_KEY])

    # ---------- Tab1：文字水印 ----------
    def _build_text_tab(self):
        f = self.tab_text
        self.t_origin = tk.StringVar()
        self.t_text = tk.StringVar()
        self.t_out = tk.StringVar()
        self.t_pwd_wm = tk.StringVar(value="123456")
        self.t_pwd_img = tk.StringVar(value="1")
        self.t_wm_img = tk.StringVar()
        self.t_bitlen = tk.StringVar()
        self.t_strength = tk.StringVar(value=DEFAULT_STRENGTH_KEY)
        f.columnconfigure(1, weight=1)
        f.rowconfigure(8, weight=1)

        self._file_row(f, 0, self.t_origin, "原图：")
        self._label(f, 1, "水印文字：")
        ttk.Entry(f, textvariable=self.t_text).grid(row=1, column=1, columnspan=2, sticky="we", padx=4, pady=6)
        self._file_row(f, 2, self.t_out, "输出图：", save=True)

        self._label(f, 3, "水印密码：")
        ttk.Entry(f, textvariable=self.t_pwd_wm, width=14).grid(row=3, column=1, sticky="w", padx=4)
        self._label(f, 3, "分块密码：", col=2)
        ttk.Entry(f, textvariable=self.t_pwd_img, width=14).grid(row=3, column=3, sticky="w", padx=4)

        self._label(f, 4, "鲁棒性档位：")
        ttk.Combobox(f, textvariable=self.t_strength, values=list(STRENGTH_MAP.keys()),
                      state="readonly", width=24).grid(row=4, column=1, sticky="w", padx=4)
        ttk.Button(f, text="① 嵌入文字水印", command=self._do_embed_text).grid(row=4, column=2, sticky="w", padx=6, pady=10)

        ttk.Separator(f, orient="horizontal").grid(row=5, column=0, columnspan=4, sticky="ew", pady=8)

        self._file_row(f, 6, self.t_wm_img, "待提取图：")
        self._label(f, 7, "bit 长度：")
        ttk.Entry(f, textvariable=self.t_bitlen, width=14).grid(row=7, column=1, sticky="w", padx=4)
        ttk.Button(f, text="② 提取文字水印", command=self._do_extract_text).grid(row=7, column=2, sticky="w", padx=6)

        ttk.Label(f, text="提取结果：").grid(row=8, column=0, sticky="ne", padx=6, pady=6)
        self.t_result = tk.Text(f, height=6, width=1, wrap="word", relief="flat",
                                bg="#f7fbf9", padx=10, pady=8)
        self.t_result.grid(row=8, column=1, columnspan=3, sticky="nsew", padx=4, pady=6)

    def _do_embed_text(self):
        try:
            strength = self._strength_tuple(self.t_strength.get())
            bit_len = embed_text(
                img_path=self.t_origin.get(),
                wm_text=self.t_text.get(),
                out_path=self.t_out.get(),
                password_wm=self._pwd(self.t_pwd_wm.get()),
                password_img=self._pwd(self.t_pwd_img.get()),
                strength=strength,
            )
            self.t_bitlen.set(str(bit_len))
            fp = image_fingerprint(self.t_out.get())
            append_history({
                "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "action": "嵌入文字",
                "image": os.path.basename(self.t_out.get()), "wm_text": self.t_text.get(), "bit_len": bit_len,
                "pwd": f"{self._pwd(self.t_pwd_wm.get())} / {self._pwd(self.t_pwd_img.get())}",
                "strength": self.t_strength.get(), "sha256": fp["sha256"], "phash": fp["phash"],
                "extracted": "—", "ratio": None, "verdict": "—", "confidence": None,
            })
            messagebox.showinfo("成功", f"嵌入完成！\n输出：{self.t_out.get()}\n水印 bit 长度 = {bit_len}")
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("嵌入失败", f"{type(e).__name__}: {e}")

    def _do_extract_text(self):
        try:
            bit_len = int(self.t_bitlen.get().strip())
            strength = self._strength_tuple(self.t_strength.get())
            wm = extract_text(
                img_path=self.t_wm_img.get(),
                bit_len=bit_len,
                password_wm=self._pwd(self.t_pwd_wm.get()),
                password_img=self._pwd(self.t_pwd_img.get()),
                strength=strength,
            )
            self.t_result.delete("1.0", "end")
            self.t_result.insert("1.0", wm)
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("提取失败", f"{type(e).__name__}: {e}\n\n提示：bit 长度、两个密码、鲁棒性档位都要与嵌入时一致。")

    # ---------- Tab2：图片水印 ----------
    def _build_img_tab(self):
        f = self.tab_img
        self.i_origin = tk.StringVar()
        self.i_wm = tk.StringVar()
        self.i_out = tk.StringVar()
        self.i_pwd_wm = tk.StringVar(value="123456")
        self.i_pwd_img = tk.StringVar(value="1")
        self.i_wm_img = tk.StringVar()
        self.i_shape = tk.StringVar()
        self.i_extract = tk.StringVar()
        self.i_strength = tk.StringVar(value=DEFAULT_STRENGTH_KEY)
        f.columnconfigure(1, weight=1)

        self._file_row(f, 0, self.i_origin, "原图：")
        self._file_row(f, 1, self.i_wm, "水印图：")
        self._file_row(f, 2, self.i_out, "输出图：", save=True)

        self._label(f, 3, "水印密码：")
        ttk.Entry(f, textvariable=self.i_pwd_wm, width=14).grid(row=3, column=1, sticky="w", padx=4)
        self._label(f, 3, "分块密码：", col=2)
        ttk.Entry(f, textvariable=self.i_pwd_img, width=14).grid(row=3, column=3, sticky="w", padx=4)

        self._label(f, 4, "鲁棒性档位：")
        ttk.Combobox(f, textvariable=self.i_strength, values=list(STRENGTH_MAP.keys()),
                      state="readonly", width=24).grid(row=4, column=1, sticky="w", padx=4)
        ttk.Button(f, text="① 嵌入图片水印", command=self._do_embed_img).grid(row=4, column=2, sticky="w", padx=6, pady=10)
        ttk.Separator(f, orient="horizontal").grid(row=5, column=0, columnspan=4, sticky="ew", pady=8)

        self._file_row(f, 6, self.i_wm_img, "待提取图：")
        self._label(f, 7, "水印尺寸(高,宽)：")
        ttk.Entry(f, textvariable=self.i_shape, width=18).grid(row=7, column=1, sticky="w", padx=4)
        self._file_row(f, 8, self.i_extract, "提取保存为：", save=True)
        ttk.Button(f, text="② 提取图片水印", command=self._do_extract_img).grid(row=9, column=1, sticky="w", pady=8)

    def _do_embed_img(self):
        try:
            strength = self._strength_tuple(self.i_strength.get())
            h, w = embed_image_wm(
                img_path=self.i_origin.get(),
                wm_img_path=self.i_wm.get(),
                out_path=self.i_out.get(),
                password_wm=self._pwd(self.i_pwd_wm.get()),
                password_img=self._pwd(self.i_pwd_img.get()),
                strength=strength,
            )
            self.i_shape.set(f"{h},{w}")
            fp = image_fingerprint(self.i_out.get())
            append_history({
                "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "action": "嵌入图片",
                "image": os.path.basename(self.i_out.get()), "wm_text": os.path.basename(self.i_wm.get()),
                "bit_len": h * w, "pwd": f"{self._pwd(self.i_pwd_wm.get())} / {self._pwd(self.i_pwd_img.get())}",
                "strength": self.i_strength.get(), "sha256": fp["sha256"], "phash": fp["phash"],
                "extracted": "—", "ratio": None, "verdict": "—", "confidence": None,
            })
            messagebox.showinfo("成功", f"嵌入完成！\n输出：{self.i_out.get()}\n水印尺寸 (高,宽) = ({h}, {w})")
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("嵌入失败", f"{type(e).__name__}: {e}")

    def _do_extract_img(self):
        try:
            h_str, w_str = [x.strip() for x in self.i_shape.get().split(",")]
            shape = (int(h_str), int(w_str))
            strength = self._strength_tuple(self.i_strength.get())
            extract_image_wm(
                img_path=self.i_wm_img.get(),
                wm_shape=shape,
                out_wm_path=self.i_extract.get(),
                password_wm=self._pwd(self.i_pwd_wm.get()),
                password_img=self._pwd(self.i_pwd_img.get()),
                strength=strength,
            )
            messagebox.showinfo("成功", f"提取完成！\n还原图片：{self.i_extract.get()}")
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("提取失败", f"{type(e).__name__}: {e}")

    # ---------- Tab3：批量文字水印 ----------
    def _build_batch_tab(self):
        f = self.tab_batch
        self.b_in = tk.StringVar()
        self.b_out = tk.StringVar()
        self.b_text = tk.StringVar()
        self.b_pwd_wm = tk.StringVar(value="123456")
        self.b_pwd_img = tk.StringVar(value="1")
        self.b_strength = tk.StringVar(value=DEFAULT_STRENGTH_KEY)
        f.columnconfigure(1, weight=1)
        f.rowconfigure(5, weight=1)

        self._label(f, 0, "输入目录：")
        ttk.Entry(f, textvariable=self.b_in).grid(row=0, column=1, columnspan=2, sticky="we", padx=4, pady=6)
        ttk.Button(f, text="浏览…", command=lambda: self.b_in.set(filedialog.askdirectory())).grid(row=0, column=3, padx=6)

        self._label(f, 1, "输出目录：")
        ttk.Entry(f, textvariable=self.b_out).grid(row=1, column=1, columnspan=2, sticky="we", padx=4, pady=6)
        ttk.Button(f, text="浏览…", command=lambda: self.b_out.set(filedialog.askdirectory())).grid(row=1, column=3, padx=6)

        self._label(f, 2, "水印文字：")
        ttk.Entry(f, textvariable=self.b_text).grid(row=2, column=1, columnspan=2, sticky="we", padx=4, pady=6)

        self._label(f, 3, "水印密码：")
        ttk.Entry(f, textvariable=self.b_pwd_wm, width=14).grid(row=3, column=1, sticky="w", padx=4)
        self._label(f, 3, "分块密码：", col=2)
        ttk.Entry(f, textvariable=self.b_pwd_img, width=14).grid(row=3, column=3, sticky="w", padx=4)

        self._label(f, 4, "鲁棒性档位：")
        ttk.Combobox(f, textvariable=self.b_strength, values=list(STRENGTH_MAP.keys()),
                      state="readonly", width=24).grid(row=4, column=1, sticky="w", padx=4)
        ttk.Button(f, text="开始批量嵌入", command=self._do_batch).grid(row=4, column=2, sticky="w", padx=6, pady=10)

        ttk.Label(f, text="处理日志：").grid(row=5, column=0, sticky="ne", padx=6, pady=6)
        self.b_log = tk.Text(f, height=14, width=1, wrap="word", relief="flat", bg="#f7fbf9", padx=10, pady=8)
        self.b_log.grid(row=5, column=1, columnspan=3, sticky="nsew", padx=4, pady=6)

    def _log(self, msg):
        self.b_log.insert("end", msg + "\n")
        self.b_log.see("end")
        self.update_idletasks()

    def _do_batch(self):
        try:
            in_dir, out_dir = self.b_in.get(), self.b_out.get()
            wm_text = self.b_text.get()
            if not in_dir or not out_dir or not wm_text:
                messagebox.showwarning("提示", "请填写输入目录、输出目录和水印文字。")
                return
            os.makedirs(out_dir, exist_ok=True)

            files = []
            for ext in ("*.jpg", "*.jpeg", "*.png", "*.bmp", "*.webp"):
                files += glob.glob(os.path.join(in_dir, ext))
            if not files:
                messagebox.showwarning("提示", "输入目录里没有找到图片。")
                return

            pwd_wm = self._pwd(self.b_pwd_wm.get())
            pwd_img = self._pwd(self.b_pwd_img.get())
            strength = self._strength_tuple(self.b_strength.get())
            bit_len = None
            self.b_log.delete("1.0", "end")

            for idx, img_path in enumerate(files, 1):
                name = os.path.basename(img_path)
                out_path = os.path.join(out_dir, name)
                bit_len = embed_text(img_path, wm_text, out_path, pwd_wm, pwd_img, strength)
                self._log(f"[{idx}/{len(files)}] {name}  ->  {out_path}")

            self._log(f"\n全部完成。水印 bit 长度 = {bit_len}（提取核验时填回）")
            append_history({
                "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "action": "批量嵌入",
                "image": f"{len(files)} 张 → {os.path.basename(out_dir)}", "wm_text": wm_text,
                "bit_len": bit_len, "pwd": f"{pwd_wm} / {pwd_img}", "strength": self.b_strength.get(),
                "sha256": "", "phash": "", "extracted": "—", "ratio": None, "verdict": "—", "confidence": None,
            })
            messagebox.showinfo("完成", f"共处理 {len(files)} 张图片。\nbit 长度 = {bit_len}")
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("批量处理失败", f"{type(e).__name__}: {e}")

    # ---------- Tab4：暴力测试 / 核验 ----------
    def _build_stress_tab(self):
        f = self.tab_stress
        self.s_origin = tk.StringVar()
        self.s_text = tk.StringVar()
        self.s_pwd_wm = tk.StringVar(value="123456")
        self.s_pwd_img = tk.StringVar(value="1")
        self.s_bitlen = tk.StringVar()
        self.s_verify_img = tk.StringVar()
        self.s_ref_img = tk.StringVar()
        self.s_rotate_angle = tk.StringVar()
        self.s_strength = tk.StringVar(value=DEFAULT_STRENGTH_KEY)

        self._file_row(f, 0, self.s_origin, "原图：")
        self._label(f, 1, "水印文字：")
        ttk.Entry(f, textvariable=self.s_text, width=58).grid(row=1, column=1, columnspan=2, sticky="w", padx=4, pady=6)

        self._label(f, 2, "水印密码：")
        ttk.Entry(f, textvariable=self.s_pwd_wm, width=14).grid(row=2, column=1, sticky="w", padx=4)
        self._label(f, 2, "分块密码：", col=2)
        ttk.Entry(f, textvariable=self.s_pwd_img, width=14).grid(row=2, column=3, sticky="w", padx=4)

        self._label(f, 3, "鲁棒性档位：")
        ttk.Combobox(f, textvariable=self.s_strength, values=list(STRENGTH_MAP.keys()),
                      state="readonly", width=22).grid(row=3, column=1, sticky="w", padx=4)
        ttk.Button(f, text="① 嵌入并跑暴力测试", command=self._do_stress_test).grid(row=3, column=2, sticky="w", padx=6)
        self.s_summary = ttk.Label(f, text="尚未测试", foreground="#1f6f5c")
        self.s_summary.grid(row=3, column=3, sticky="w", padx=10)

        # 结果表格
        cols = ("attack", "param", "extracted", "ratio", "confidence", "verdict")
        self.s_tree = ttk.Treeview(f, columns=cols, show="headings", height=10)
        headings = {"attack": "攻击类型", "param": "参数", "extracted": "提取结果",
                    "ratio": "相似度", "confidence": "置信度", "verdict": "判定"}
        widths = {"attack": 120, "param": 140, "extracted": 230, "ratio": 75, "confidence": 75, "verdict": 65}
        for c in cols:
            self.s_tree.heading(c, text=headings[c])
            self.s_tree.column(c, width=widths[c], anchor="center" if c in ("ratio", "confidence", "verdict") else "w")
        vsb = ttk.Scrollbar(f, orient="vertical", command=self.s_tree.yview)
        self.s_tree.configure(yscrollcommand=vsb.set)
        self.s_tree.grid(row=4, column=0, columnspan=4, sticky="nsew", padx=6, pady=6)
        vsb.grid(row=4, column=4, sticky="ns", pady=6)
        f.rowconfigure(4, weight=1)

        ttk.Separator(f, orient="horizontal").grid(row=5, column=0, columnspan=4, sticky="ew", pady=8)

        self._file_row(f, 6, self.s_verify_img, "待核验图：")
        self._label(f, 7, "bit 长度：")
        ttk.Entry(f, textvariable=self.s_bitlen, width=14).grid(row=7, column=1, sticky="w", padx=4)
        ttk.Button(f, text="② 核验此图", command=self._do_verify_one).grid(row=7, column=2, sticky="w", padx=6)
        ttk.Button(f, text="③ 导出核验报告(HTML/PNG/PDF)", command=self._do_export_report).grid(row=7, column=3, sticky="w", padx=6)

        ttk.Separator(f, orient="horizontal").grid(row=8, column=0, columnspan=4, sticky="ew", pady=8)

        self._file_row(f, 9, self.s_ref_img, "留存原图(模板)：")
        ttk.Label(f, text="反裁剪恢复需选一张完整原图做模板，用来把被裁图补全回原尺寸。",
                  foreground="#6b8a82", wraplength=520).grid(row=10, column=1, columnspan=3, sticky="w", padx=4)
        ttk.Button(f, text="④ 反裁剪恢复并提取", command=self._do_verify_recover).grid(row=11, column=1, sticky="w", pady=6)

        ttk.Separator(f, orient="horizontal").grid(row=12, column=0, columnspan=4, sticky="ew", pady=8)

        self._label(f, 13, "旋转角度：")
        ttk.Entry(f, textvariable=self.s_rotate_angle, width=14).grid(row=13, column=1, sticky="w", padx=4)
        ttk.Label(f, text="填已知角度（如 15）；留空则自动扫描 ±45° 找最佳角度。",
                  foreground="#6b8a82", wraplength=420).grid(row=13, column=2, columnspan=2, sticky="w", padx=4)
        ttk.Button(f, text="⑤ 反旋转恢复并提取", command=self._do_verify_rotate).grid(row=14, column=1, sticky="w", pady=6)

    def _fill_tree(self, results):
        self.s_tree.delete(*self.s_tree.get_children())
        for r in results:
            conf = r.get("confidence")
            conf_txt = f"{conf * 100:.1f}%" if isinstance(conf, (int, float)) else "—"
            self.s_tree.insert("", "end", values=(
                r["attack"], r["param"], r["extracted"],
                f"{r['ratio'] * 100:.1f}%", conf_txt, r["verdict"]))

    def _update_summary(self, results):
        counts = {"通过": 0, "存疑": 0, "失败": 0}
        for r in results:
            counts[r["verdict"]] += 1
        self.s_summary.config(
            text=f"通过 {counts['通过']}　存疑 {counts['存疑']}　失败 {counts['失败']}")

    def _sync_meta(self, origin, wm_text, bit_len, pwd_wm, pwd_img, fp):
        """把本次核验的参数与指纹写进报告元信息，避免报告顶部信息为空。"""
        meta = self.stress_meta if self.stress_meta else {}
        meta.setdefault("time", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        meta.setdefault("version", "0.4.4")
        meta["origin"] = origin
        meta["wm_text"] = wm_text
        meta["bit_len"] = bit_len
        meta["pwd"] = f"{pwd_wm} / {pwd_img}"
        meta["strength"] = self.s_strength.get()
        meta["sha256"] = fp["sha256"]
        meta["phash"] = fp["phash"]
        self.stress_meta = meta

    def _do_stress_test(self):
        try:
            origin, wm_text = self.s_origin.get(), self.s_text.get()
            if not origin or not wm_text:
                messagebox.showwarning("提示", "请选择原图并填写水印文字。")
                return
            pwd_wm = self._pwd(self.s_pwd_wm.get())
            pwd_img = self._pwd(self.s_pwd_img.get())
            strength = self._strength_tuple(self.s_strength.get())

            embed_img, bit_len = embed_text_array(origin, wm_text, pwd_wm, pwd_img, strength)
            results = run_stress_test(embed_img, wm_text, bit_len, pwd_wm, pwd_img, strength)
            fp = fingerprint_arr(embed_img)

            self.stress_img = embed_img
            self.stress_results = results
            self.s_bitlen.set(str(bit_len))
            self.stress_meta = {
                "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                "version": "0.4.4",
                "origin": os.path.basename(origin),
                "wm_text": wm_text,
                "bit_len": bit_len,
                "pwd": f"{pwd_wm} / {pwd_img}",
                "strength": self.s_strength.get(),
                "sha256": fp["sha256"], "phash": fp["phash"],
            }
            self._fill_tree(results)
            self._update_summary(results)
            append_history({
                "time": self.stress_meta["time"], "action": "暴力测试",
                "image": os.path.basename(origin), "wm_text": wm_text, "bit_len": bit_len,
                "pwd": f"{pwd_wm} / {pwd_img}", "strength": self.s_strength.get(),
                "sha256": fp["sha256"], "phash": fp["phash"],
                "extracted": "—", "ratio": 1.0, "verdict": "通过", "confidence": 1.0,
            })
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("暴力测试失败", f"{type(e).__name__}: {e}")

    def _do_verify_one(self):
        try:
            verify_img = self.s_verify_img.get()
            wm_text = self.s_text.get()
            bit_len = int(self.s_bitlen.get().strip())
            if not verify_img or not wm_text:
                messagebox.showwarning("提示", "请填写待核验图和水印文字。")
                return
            pwd_wm = self._pwd(self.s_pwd_wm.get())
            pwd_img = self._pwd(self.s_pwd_img.get())
            strength = self._strength_tuple(self.s_strength.get())

            img_arr = imread_unicode(verify_img)
            detail = extract_detail(img_arr, bit_len, pwd_wm, pwd_img, strength)
            extracted = detail["text"]
            cmp = compare_text(wm_text, extracted)
            fp = image_fingerprint(verify_img)
            self._sync_meta(os.path.basename(verify_img), wm_text, bit_len, pwd_wm, pwd_img, fp)
            item = {
                "attack": "单图核验", "param": os.path.basename(verify_img),
                "extracted": extracted, "ratio": cmp["ratio"], "verdict": cmp["verdict"],
                "confidence": detail["confidence"], "sha256": fp["sha256"], "phash": fp["phash"],
            }
            self.stress_results.append(item)
            self._fill_tree(self.stress_results)
            self._update_summary(self.stress_results)
            append_history({
                "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "action": "单图核验",
                "image": os.path.basename(verify_img), "wm_text": wm_text, "bit_len": bit_len,
                "pwd": f"{pwd_wm} / {pwd_img}", "strength": self.s_strength.get(),
                "sha256": fp["sha256"], "phash": fp["phash"],
                "extracted": extracted, "ratio": cmp["ratio"], "verdict": cmp["verdict"],
                "confidence": detail["confidence"],
            })
            messagebox.showinfo("核验完成", f"判定：{cmp['verdict']}　相似度 {cmp['ratio'] * 100:.1f}%　置信度 {detail['confidence']*100:.1f}%")
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("核验失败", f"{type(e).__name__}: {e}")

    def _do_verify_recover(self):
        try:
            verify_img = self.s_verify_img.get()
            ref_img = self.s_ref_img.get()
            wm_text = self.s_text.get()
            bit_len = int(self.s_bitlen.get().strip())
            if not verify_img or not ref_img or not wm_text:
                messagebox.showwarning("提示", "请填写待核验图、留存原图（模板）和水印文字。")
                return
            pwd_wm = self._pwd(self.s_pwd_wm.get())
            pwd_img = self._pwd(self.s_pwd_img.get())
            strength = self._strength_tuple(self.s_strength.get())

            full_arr = imread_unicode(ref_img)
            cropped_arr = imread_unicode(verify_img)
            res = recover_and_extract(full_arr, cropped_arr, bit_len, pwd_wm, pwd_img, strength)
            extracted = res["text"]
            cmp = compare_text(wm_text, extracted)
            fp = image_fingerprint(verify_img)
            self._sync_meta(os.path.basename(verify_img), wm_text, bit_len, pwd_wm, pwd_img, fp)
            item = {
                "attack": "反裁剪恢复", "param": f"{os.path.basename(verify_img)} ← 模板 {os.path.basename(ref_img)}",
                "extracted": extracted, "ratio": cmp["ratio"], "verdict": cmp["verdict"],
                "confidence": res["confidence"], "sha256": fp["sha256"], "phash": fp["phash"],
            }
            self.stress_results.append(item)
            self._fill_tree(self.stress_results)
            self._update_summary(self.stress_results)
            self.stress_meta["recover"] = {"loc": res["loc"], "score": res["score"], "scale": res["scale"]}
            append_history({
                "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "action": "反裁剪恢复",
                "image": os.path.basename(verify_img), "wm_text": wm_text, "bit_len": bit_len,
                "pwd": f"{pwd_wm} / {pwd_img}", "strength": self.s_strength.get(),
                "sha256": fp["sha256"], "phash": fp["phash"],
                "extracted": extracted, "ratio": cmp["ratio"], "verdict": cmp["verdict"],
                "confidence": res["confidence"],
            })
            messagebox.showinfo("反裁剪恢复完成", f"判定：{cmp['verdict']}　相似度 {cmp['ratio'] * 100:.1f}%　置信度 {res['confidence']*100:.1f}%")
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("反裁剪恢复失败",
                                 f"{type(e).__name__}: {e}\n\n请确认：留存原图确实是完整未裁图、待核验图是从它裁出的局部，bit 长度和密码一致。")

    def _do_verify_rotate(self):
        try:
            verify_img = self.s_verify_img.get()
            wm_text = self.s_text.get()
            bit_len = int(self.s_bitlen.get().strip())
            if not verify_img or not wm_text:
                messagebox.showwarning("提示", "请填写待核验图和水印文字。")
                return
            pwd_wm = self._pwd(self.s_pwd_wm.get())
            pwd_img = self._pwd(self.s_pwd_img.get())
            strength = self._strength_tuple(self.s_strength.get())
            img_arr = imread_unicode(verify_img)

            angle_raw = self.s_rotate_angle.get().strip()
            auto = not angle_raw
            if auto:
                res = scan_rotate_extract(img_arr, wm_text, bit_len, pwd_wm, pwd_img, strength)
                if res is None:
                    messagebox.showwarning("未提取到水印", "自动扫描各角度均未能提取，请检查密码、bit 长度、档位是否一致。")
                    return
                extracted, confidence = res["text"], res["confidence"]
                ratio, verdict = res["ratio"], res["verdict"]
                used_angle = res["angle"]
            else:
                angle = float(angle_raw)
                res = rotate_recover_extract(img_arr, angle, bit_len, pwd_wm, pwd_img, strength)
                extracted, confidence = res["text"], res["confidence"]
                cmp = compare_text(wm_text, extracted)
                ratio, verdict = cmp["ratio"], cmp["verdict"]
                used_angle = angle

            fp = image_fingerprint(verify_img)
            self._sync_meta(os.path.basename(verify_img), wm_text, bit_len, pwd_wm, pwd_img, fp)
            angle_txt = f"{used_angle:g}°" + ("（自动扫描）" if auto else "")
            item = {
                "attack": "反旋转恢复", "param": f"{os.path.basename(verify_img)} ← 回正 {angle_txt}",
                "extracted": extracted, "ratio": ratio, "verdict": verdict,
                "confidence": confidence, "sha256": fp["sha256"], "phash": fp["phash"],
            }
            self.stress_results.append(item)
            self._fill_tree(self.stress_results)
            self._update_summary(self.stress_results)
            self.stress_meta["rotate"] = {"angle": used_angle, "auto": auto}
            append_history({
                "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "action": "反旋转恢复",
                "image": os.path.basename(verify_img), "wm_text": wm_text, "bit_len": bit_len,
                "pwd": f"{pwd_wm} / {pwd_img}", "strength": self.s_strength.get(),
                "sha256": fp["sha256"], "phash": fp["phash"],
                "extracted": extracted, "ratio": ratio, "verdict": verdict, "confidence": confidence,
            })
            messagebox.showinfo("反旋转恢复完成",
                                 f"回正角度 {angle_txt}\n判定：{verdict}　相似度 {ratio * 100:.1f}%　置信度 {confidence * 100:.1f}%")
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("反旋转恢复失败",
                                 f"{type(e).__name__}: {e}\n\n请确认 bit 长度、密码、档位一致；角度留空时将自动扫描。")

    # ---------- Tab5：批量核验 / 记录 ----------
    def _build_verify_tab(self):
        f = self.tab_verify
        self.v_dir = tk.StringVar()
        self.v_text = tk.StringVar()
        self.v_bitlen = tk.StringVar()
        self.v_pwd_wm = tk.StringVar(value="123456")
        self.v_pwd_img = tk.StringVar(value="1")
        self.v_strength = tk.StringVar(value=DEFAULT_STRENGTH_KEY)
        self.batch_results = []

        self._label(f, 0, "核验目录：")
        ttk.Entry(f, textvariable=self.v_dir, width=58).grid(row=0, column=1, columnspan=2, sticky="w", padx=4, pady=6)
        ttk.Button(f, text="浏览…", command=lambda: self.v_dir.set(filedialog.askdirectory())).grid(row=0, column=3, padx=6)

        self._label(f, 1, "水印文字：")
        ttk.Entry(f, textvariable=self.v_text, width=30).grid(row=1, column=1, sticky="w", padx=4)
        self._label(f, 1, "bit 长度：", col=2)
        ttk.Entry(f, textvariable=self.v_bitlen, width=12).grid(row=1, column=3, sticky="w", padx=4)

        self._label(f, 2, "水印密码：")
        ttk.Entry(f, textvariable=self.v_pwd_wm, width=14).grid(row=2, column=1, sticky="w", padx=4)
        self._label(f, 2, "分块密码：", col=2)
        ttk.Entry(f, textvariable=self.v_pwd_img, width=14).grid(row=2, column=3, sticky="w", padx=4)

        self._label(f, 3, "鲁棒性档位：")
        ttk.Combobox(f, textvariable=self.v_strength, values=list(STRENGTH_MAP.keys()),
                     state="readonly", width=22).grid(row=3, column=1, sticky="w", padx=4)
        ttk.Button(f, text="① 开始批量核验", command=self._do_batch_verify).grid(row=3, column=2, sticky="w", padx=6)
        ttk.Button(f, text="② 导出 CSV", command=self._export_batch_csv).grid(row=3, column=3, sticky="w", padx=6)
        ttk.Button(f, text="③ 导出报告(HTML/PNG/PDF)", command=self._do_export_batch_report).grid(row=4, column=2, sticky="w", padx=6)

        # 汇总表
        vcols = ("file", "extracted", "ratio", "verdict", "confidence", "phash")
        self.v_tree = ttk.Treeview(f, columns=vcols, show="headings", height=8)
        vhead = {"file": "文件名", "extracted": "提取结果", "ratio": "相似度",
                 "verdict": "判定", "confidence": "置信度", "phash": "pHash"}
        vwidth = {"file": 180, "extracted": 220, "ratio": 80, "verdict": 70, "confidence": 80, "phash": 150}
        for c in vcols:
            self.v_tree.heading(c, text=vhead[c])
            self.v_tree.column(c, width=vwidth[c], anchor="center" if c in ("ratio", "verdict", "confidence") else "w")
        vsb = ttk.Scrollbar(f, orient="vertical", command=self.v_tree.yview)
        self.v_tree.configure(yscrollcommand=vsb.set)
        self.v_tree.grid(row=5, column=0, columnspan=4, sticky="nsew", padx=6, pady=6)
        vsb.grid(row=5, column=4, sticky="ns", pady=6)
        f.rowconfigure(5, weight=1)

        ttk.Separator(f, orient="horizontal").grid(row=6, column=0, columnspan=4, sticky="ew", pady=8)

        ttk.Label(f, text="历史记录：").grid(row=7, column=0, sticky="w", padx=6)
        ttk.Button(f, text="刷新", command=self._refresh_history).grid(row=7, column=2, sticky="e", padx=4)
        ttk.Button(f, text="清空记录", command=self._clear_history).grid(row=7, column=3, sticky="e", padx=6)

        hcols = ("time", "action", "image", "wm_text", "verdict", "confidence", "phash")
        self.h_tree = ttk.Treeview(f, columns=hcols, show="headings", height=7)
        hhead = {"time": "时间", "action": "动作", "image": "图片", "wm_text": "水印文字",
                 "verdict": "判定", "confidence": "置信度", "phash": "pHash"}
        hwidth = {"time": 150, "action": 90, "image": 160, "wm_text": 140, "verdict": 70, "confidence": 80, "phash": 150}
        for c in hcols:
            self.h_tree.heading(c, text=hhead[c])
            self.h_tree.column(c, width=hwidth[c], anchor="center" if c in ("verdict", "confidence") else "w")
        hsb = ttk.Scrollbar(f, orient="vertical", command=self.h_tree.yview)
        self.h_tree.configure(yscrollcommand=hsb.set)
        self.h_tree.grid(row=8, column=0, columnspan=4, sticky="nsew", padx=6, pady=6)
        hsb.grid(row=8, column=4, sticky="ns", pady=6)
        f.rowconfigure(8, weight=1)

        self._refresh_history()

    def _do_batch_verify(self):
        try:
            folder, wm_text = self.v_dir.get(), self.v_text.get()
            bit_len = int(self.v_bitlen.get().strip())
            if not folder or not wm_text:
                messagebox.showwarning("提示", "请选择核验目录并填写水印文字。")
                return
            pwd_wm = self._pwd(self.v_pwd_wm.get())
            pwd_img = self._pwd(self.v_pwd_img.get())
            strength = self._strength_tuple(self.v_strength.get())

            results = batch_verify(folder, wm_text, bit_len, pwd_wm, pwd_img, strength)
            self.batch_results = results

            self.v_tree.delete(*self.v_tree.get_children())
            for r in results:
                self.v_tree.insert("", "end", values=(
                    r["file"], r["extracted"], f"{r['ratio']*100:.1f}%", r["verdict"],
                    f"{r['confidence']*100:.1f}%", r["phash"]))

            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            for r in results:
                append_history({
                    "time": now, "action": "批量核验", "image": r["file"], "wm_text": wm_text,
                    "bit_len": bit_len, "pwd": f"{pwd_wm} / {pwd_img}", "strength": self.v_strength.get(),
                    "sha256": r["sha256"], "phash": r["phash"], "extracted": r["extracted"],
                    "ratio": r["ratio"], "verdict": r["verdict"], "confidence": r["confidence"],
                })
            self._refresh_history()
            passed = sum(1 for r in results if r["verdict"] == "通过")
            messagebox.showinfo("批量核验完成", f"共核验 {len(results)} 张，通过 {passed} 张。")
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("批量核验失败", f"{type(e).__name__}: {e}")

    def _export_batch_csv(self):
        if not self.batch_results:
            messagebox.showwarning("提示", "暂无可导出的结果，请先执行批量核验。")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv", initialfile="批量核验结果.csv",
            filetypes=[("CSV 表格", "*.csv"), ("所有", "*.*")])
        if not path:
            return
        try:
            export_batch_csv(self.batch_results, path)
            messagebox.showinfo("导出成功", f"结果已保存：\n{path}")
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("导出失败", f"{type(e).__name__}: {e}")

    def _do_export_batch_report(self):
        if not self.batch_results:
            messagebox.showwarning("提示", "暂无可导出的结果，请先执行批量核验。")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".html", initialfile="批量核验报告",
            filetypes=[("HTML 报告", "*.html"), ("长图 PNG", "*.png"), ("PDF 报告", "*.pdf"), ("所有", "*.*")])
        if not path:
            return
        meta = {
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"), "version": "0.4.4",
            "origin": os.path.basename(self.v_dir.get().rstrip("\\/")) or self.v_dir.get(),
            "wm_text": self.v_text.get(),
            "bit_len": self.v_bitlen.get(),
            "pwd": f"{self._pwd(self.v_pwd_wm.get())} / {self._pwd(self.v_pwd_img.get())}",
            "strength": self.v_strength.get(), "sha256": "", "phash": "",
        }
        rows = [{"attack": r["file"], "param": "批量核验", "extracted": r["extracted"],
                 "ratio": r["ratio"], "verdict": r["verdict"], "confidence": r["confidence"]}
                for r in self.batch_results]
        try:
            export_report(meta, rows, None, path)
            messagebox.showinfo("导出成功", f"核验报告已保存：\n{path}")
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("导出失败", f"{type(e).__name__}: {e}")

    def _refresh_history(self):
        history = load_history()
        self.h_tree.delete(*self.h_tree.get_children())
        for h in reversed(history):  # 最新在上
            conf = h.get("confidence")
            conf_txt = f"{conf*100:.1f}%" if isinstance(conf, (int, float)) else "—"
            self.h_tree.insert("", "end", values=(
                h.get("time", ""), h.get("action", ""), h.get("image", ""),
                h.get("wm_text", ""), h.get("verdict", ""), conf_txt, h.get("phash", "")))

    def _clear_history(self):
        if not load_history():
            messagebox.showinfo("提示", "当前没有历史记录。")
            return
        if messagebox.askyesno("确认", "确定清空全部历史记录吗？此操作不可恢复。"):
            clear_history()
            self._refresh_history()

    def _do_export_report(self):
        if not self.stress_results:
            messagebox.showwarning("提示", "暂无可导出的结果，请先跑暴力测试或核验。")
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".html", initialfile="盲水印核验报告",
            filetypes=[("HTML 报告", "*.html"), ("长图 PNG", "*.png"), ("PDF 报告", "*.pdf"), ("所有", "*.*")])
        if not path:
            return
        try:
            export_report(self.stress_meta, self.stress_results, self.stress_img, path)
            messagebox.showinfo("导出成功", f"核验报告已保存：\n{path}")
        except Exception as e:
            traceback.print_exc()
            messagebox.showerror("导出失败", f"{type(e).__name__}: {e}")


if __name__ == "__main__":
    _root = tk.Tk()
    _root.title("青莲 · 图片盲水印工具  v0.4.4")
    _root.geometry("860x720")
    _sec = ImageSection(_root)
    _sec.pack(fill="both", expand=True)
    _sec.tab_text.pack(fill="both", expand=True)
    _root.mainloop()
