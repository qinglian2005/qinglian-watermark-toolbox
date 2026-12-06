# -*- coding: utf-8 -*-
"""字符水印（Code Watermark）

核心思路：每个用户注册时分配一串固定随机码（如 DB7K2QX9M3PY），
下载时把这串码写进 PDF（隐形文本层 + 极淡可见文字），
反查时直接从 PDF 里把码读出来 → 对应 uid。
不用角度、不用偏移、不用图像比对。

用法：
  python wmcode.py new                                     生成一个新码
  python wmcode.py mark --src a.pdf --out b.pdf --uid 12    按 uid 打码（该 uid 没码就自动生成）
  python wmcode.py mark --src a.pdf --out b.pdf --code DB7K2QX9M3PY
  python wmcode.py find --file b.pdf                        读出文件里的码，并给出对应 uid
  python wmcode.py list                                     列出本地码表
"""
import argparse
import csv
import datetime as _dt
import io
import json
import os
import re
import secrets
import sys

try:
    from .app_paths import APP_DIR, DATA_DIR, OUT_DIR   # 作为 core 包导入
except ImportError:                                     # 直接运行本文件时
    from app_paths import APP_DIR, DATA_DIR, OUT_DIR

CODES = os.path.join(DATA_DIR, "codes.csv")

# 去掉容易看错的 0/O/1/I，剩 32 个字符
CHARS = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
PREFIX = "DB"
CODE_LEN = 10
CODE_RE = re.compile(PREFIX + "[" + CHARS + "]{%d}" % CODE_LEN)

# 视觉参数（不影响身份识别，只影响观感）
ALPHA = 0.06          # 可见文字的浓度：0.02 极隐蔽但截图后读不出；0.06~0.08 截图后能看清
FONT_SIZE = 10.5
ANGLE = 30            # 平铺文字倾斜角度，纯装饰
GAP_X = 170
GAP_Y = 120


# ---------------------------------------------------------------- 码的生成与存取

def new_code():
    """生成一串形如 DB7K2QX9M3PY 的随机码"""
    return PREFIX + "".join(secrets.choice(CHARS) for _ in range(CODE_LEN))


def _read_rows():
    rows = []
    if not os.path.exists(CODES):
        return rows
    with open(CODES, "r", encoding="utf-8-sig", newline="") as f:
        for r in csv.DictReader(f):
            if r.get("uid") and r.get("code"):
                rows.append(r)
    return rows


def _ensure_trailing_newline(path):
    """追加前确保文件以换行结尾。

    否则（例如用记事本手改过、或表头是用 echo 写进去的）新记录会直接拼在最后一行末尾，
    整张表读不出来 —— 表现为「刚生成的码，反查却查不到 uid」。
    """
    if not os.path.exists(path):
        return
    size = os.path.getsize(path)
    if size == 0:
        return
    with open(path, "rb") as f:
        f.seek(-1, os.SEEK_END)
        if f.read(1) in (b"\n", b"\r"):
            return
    with open(path, "ab") as f:
        f.write(b"\n")


def _append_row(uid, code):
    new_file = not os.path.exists(CODES)
    if not new_file:
        _ensure_trailing_newline(CODES)
    with open(CODES, "a", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        if new_file:
            w.writerow(["uid", "code", "created_at"])
        w.writerow([uid, code, _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")])


def load_codes():
    """返回 (uid -> code, code -> uid)"""
    by_uid, by_code = {}, {}
    for r in _read_rows():
        by_uid[int(r["uid"])] = r["code"]
        by_code[r["code"]] = int(r["uid"])
    return by_uid, by_code


def ensure_code(uid):
    """取该 uid 的码；没有就生成一个并写进码表（生产环境这一步改为查/写数据库）"""
    by_uid, by_code = load_codes()
    uid = int(uid)
    if uid in by_uid:
        return by_uid[uid]
    while True:
        code = new_code()
        if code not in by_code:
            break
    _append_row(uid, code)
    return code


def uid_of(code):
    """码 → uid，找不到返回 None"""
    _, by_code = load_codes()
    return by_code.get(code)


# ---------------------------------------------------------------- 码表导出 / 导入

def export_codes(out_path):
    """把本地码表导出成 CSV（UTF-8 带 BOM，Excel/WPS 直接双击不乱码）。返回导出行数。"""
    rows = _read_rows()
    with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
        w = csv.writer(f)
        w.writerow(["uid", "code", "created_at"])
        for r in rows:
            w.writerow([r.get("uid", ""), r.get("code", ""), r.get("created_at", "")])
    return len(rows)


def import_codes(src_path):
    """把另一份码表合并进本地码表。

    合并原则（保护已发出的文件）：
      * uid 与码都相同        → 跳过（重复）
      * uid 相同但码不同      → 冲突，保留本地原码（改码会让已发文件反查错乱）
      * 码已被别的 uid 占用   → 冲突，跳过（一码不能对两人）
      * 全新记录              → 追加，保留原始 created_at
    返回 {added, dup, conflict, invalid, conflict_samples}。
    """
    by_uid, by_code = load_codes()
    added, dup, conflict, invalid = [], [], [], []
    new_rows = []

    with open(src_path, "r", encoding="utf-8-sig", newline="") as f:
        # 用 DictReader 读；列名不标准时退回按位置读前两列
        reader = csv.reader(f)
        header = next(reader, None) or []
        looks_header = any("uid" in str(c).lower() for c in header)
        if looks_header:
            rest = reader
        else:
            rest = [header] if header else []
        for row in rest:
            if not row or len(row) < 2:
                invalid.append(row)
                continue
            uid_raw, code_raw = str(row[0]).strip(), str(row[1]).strip().upper()
            created = str(row[2]).strip() if len(row) > 2 else ""
            if not uid_raw.isdigit() or not CODE_RE.fullmatch(code_raw):
                invalid.append(row)
                continue
            uid = int(uid_raw)
            if uid in by_uid and by_uid[uid] == code_raw:
                dup.append(uid)
                continue
            if uid in by_uid and by_uid[uid] != code_raw:
                conflict.append((uid, code_raw, by_uid[uid]))
                continue
            if code_raw in by_code:
                conflict.append((uid, code_raw, "码已被 uid %s 占用" % by_code[code_raw]))
                continue
            # 通过校验：立即登记，避免同一文件内部重复行互相通过
            by_uid[uid] = code_raw
            by_code[code_raw] = uid
            new_rows.append((uid, code_raw, created))
            added.append(uid)

    if new_rows:
        new_file = not os.path.exists(CODES)
        if not new_file:
            _ensure_trailing_newline(CODES)
        with open(CODES, "a", encoding="utf-8", newline="") as f:
            w = csv.writer(f)
            if new_file:
                w.writerow(["uid", "code", "created_at"])
            for uid, code, created in new_rows:
                w.writerow([uid, code, created or _dt.datetime.now().strftime("%Y-%m-%d %H:%M:%S")])

    return {
        "added": added,
        "dup": dup,
        "conflict": conflict,
        "invalid": invalid,
        "conflict_samples": conflict[:5],
    }


# ---------------------------------------------------------------- 往 PDF 里写码

def build_overlay(width, height, code, alpha=None, layer="both"):
    """生成一页覆盖层

    layer="both"    两层都写（网站正式用的就是这个）
    layer="hidden"  只写 A 层：隐形反查层，肉眼绝对看不见
    layer="visible" 只写 B 层：可见防截图层，能看见那层淡字
    """
    from reportlab.pdfgen import canvas
    from reportlab.lib.colors import Color

    if alpha is None:
        alpha = ALPHA
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=(width, height))

    # 1) 满页平铺的极淡文字（给人看、起威慑作用，也能被复制出来）
    if layer in ("both", "visible"):
        c.setFillColor(Color(0, 0, 0, alpha=alpha))
        c.setFont("Helvetica", FONT_SIZE)
        y = -GAP_Y
        while y < height + GAP_Y:
            x = -GAP_X
            while x < width + GAP_X:
                c.saveState()
                c.translate(x, y)
                c.rotate(ANGLE)
                c.drawString(0, 0, code)
                c.restoreState()
                x += GAP_X
            y += GAP_Y

    # 2) 不可见文字层：完全透明（alpha=0 + render mode 3），肉眼看不到，但能从 PDF 里读出
    #    这是"反查层"，专门用来查人；放 8 处、写两遍，裁掉一块还有别处
    if layer in ("both", "hidden"):
        spots = [
            (36, 34, 7),
            (width - 140, 26, 6),
            (36, height - 42, 6),
            (width - 140, height - 42, 6),
            (width * 0.5 - 40, height * 0.5, 7),
            (width * 0.5 - 40, 30, 6),
            (30, height * 0.5, 6),
            (width - 130, height * 0.5, 6),
        ]
        for sx, sy, fs in spots:
            c.saveState()
            c.setFillColor(Color(0, 0, 0, alpha=0))  # 完全透明
            t = c.beginText()
            t.setTextOrigin(sx, sy)
            t.setFont("Helvetica", fs)
            try:
                t.setTextRenderMode(3)  # PDF 的"不可见文字"渲染模式，双保险
            except Exception:
                pass
            t.textLine("%s %s" % (code, code))  # 写两遍，防止被截断
            c.drawText(t)
            c.restoreState()

    c.showPage()
    c.save()
    buf.seek(0)
    return buf


def mark(src, out, code, add_meta=True, alpha=None, layer="both"):
    """把码打进 PDF"""
    from pypdf import PdfReader, PdfWriter

    reader = PdfReader(src)
    writer = PdfWriter(clone_from=reader)

    pages, skipped = 0, []
    for i, page in enumerate(writer.pages):
        try:
            w = float(page.mediabox.width)
            h = float(page.mediabox.height)
            ov = build_overlay(w, h, code, alpha, layer)
            ov_reader = PdfReader(ov)
            page.merge_page(ov_reader.pages[0], over=True)
            pages += 1
        except Exception as e:  # 个别异常页跳过，不整体失败
            skipped.append({"page": i + 1, "error": str(e)})

    if add_meta:
        try:
            writer.add_metadata({"/Subject": "WM:%s" % code})
        except Exception:
            pass

    os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
    with open(out, "wb") as f:
        writer.write(f)

    return {
        "ok": pages > 0,
        "code": code,
        "pages": pages,
        "skipped_pages": len(skipped),
        "skipped": skipped,
        "out": os.path.abspath(out),
        "size_after": os.path.getsize(out),
    }


# ---------------------------------------------------------------- 从 PDF 里读码

def find(path):
    """读出一份 PDF 里的码"""
    import pymupdf

    doc = pymupdf.open(path)
    hits, pages, first_page = [], set(), None
    for i, page in enumerate(doc):
        txt = page.get_text("text") or ""
        for m in CODE_RE.findall(txt):
            hits.append(m)
            pages.add(i + 1)
            if first_page is None:
                first_page = i + 1

    meta_hit = None
    try:
        subj = (doc.metadata or {}).get("subject") or ""
        mm = CODE_RE.search(subj)
        if mm:
            meta_hit = mm.group(0)
    except Exception:
        pass
    doc.close()

    # 选出现次数最多的那个（防止同页有别的码干扰）
    code = None
    if hits:
        counts = {}
        for h in hits:
            counts[h] = counts.get(h, 0) + 1
        code = max(counts, key=lambda k: counts[k])
    elif meta_hit:
        code = meta_hit

    return {
        "ok": bool(code),
        "file": os.path.abspath(path),
        "code": code,
        "from": "text" if hits else ("metadata" if meta_hit else None),
        "occurrences": len(hits),
        "pages": sorted(pages),
        "uid": uid_of(code) if code else None,
    }


# ---------------------------------------------------------------- 命令行

def main():
    ap = argparse.ArgumentParser(description="字符水印：打码 / 读码")
    sub = ap.add_subparsers(dest="cmd")

    p_new = sub.add_parser("new", help="生成一个新码")

    p_mark = sub.add_parser("mark", help="给 PDF 打码")
    p_mark.add_argument("--src", required=True)
    p_mark.add_argument("--out", required=True)
    p_mark.add_argument("--uid", type=int, default=None, help="按用户 uid 打码（自动分配/复用码）")
    p_mark.add_argument("--code", default=None, help="直接指定码")
    p_mark.add_argument("--alpha", type=float, default=None,
                        help="可见文字浓度，默认 0.06；0.02 极隐蔽但截图后读不出，0.08 截图后很清楚")
    p_mark.add_argument("--layer", default="both", choices=["both", "hidden", "visible"],
                        help="写哪一层：both 两层都写（默认）；hidden 只写隐形反查层；visible 只写可见防截图层")

    p_find = sub.add_parser("find", help="从 PDF 读码")
    p_find.add_argument("--file", required=True)

    sub.add_parser("list", help="列出本地码表")

    args = ap.parse_args()

    if args.cmd == "new":
        print(json.dumps({"code": new_code()}, ensure_ascii=False))
        return

    if args.cmd == "list":
        rows = _read_rows()
        print(json.dumps({"count": len(rows), "rows": rows[-20:]}, ensure_ascii=False, indent=2))
        return

    if args.cmd == "mark":
        code = args.code
        if not code:
            if args.uid is None:
                print(json.dumps({"ok": False, "error": "要么给 --uid，要么给 --code"}, ensure_ascii=False))
                sys.exit(2)
            code = ensure_code(args.uid)
        if not CODE_RE.fullmatch(code):
            print(json.dumps({"ok": False, "error": "码格式不对，应形如 DB7K2QX9M3PY"}, ensure_ascii=False))
            sys.exit(2)
        if not os.path.exists(args.src):
            print(json.dumps({"ok": False, "error": "源文件不存在：%s" % args.src}, ensure_ascii=False))
            sys.exit(2)
        print(json.dumps(mark(args.src, args.out, code, alpha=args.alpha, layer=args.layer), ensure_ascii=False))
        return

    if args.cmd == "find":
        if not os.path.exists(args.file):
            print(json.dumps({"ok": False, "error": "文件不存在：%s" % args.file}, ensure_ascii=False))
            sys.exit(2)
        print(json.dumps(find(args.file), ensure_ascii=False, indent=2))
        return

    ap.print_help()


if __name__ == "__main__":
    main()
