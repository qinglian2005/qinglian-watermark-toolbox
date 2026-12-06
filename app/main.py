# -*- coding: utf-8 -*-
"""青莲 · 水印工具箱 v2.0 —— 统一入口。

三个模块共用一个窗口：
  · 图片盲水印（基于 blind_watermark）
  · PDF 字符水印（码表反查，毫秒级）
  · PDF 图案水印（uid 派生图案，离线可逆，备选方案）

便携约定：EXE 同级 data/ 存码表，output/ 存产物。
"""
import os
import subprocess
import sys

APP = os.path.dirname(os.path.abspath(__file__))
CORE = os.path.join(APP, "core")
for _p in (APP, CORE):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from app_paths import APP_DIR, DATA_DIR, OUT_DIR  # noqa: E402

import tkinter as tk  # noqa: E402
from tkinter import messagebox, ttk  # noqa: E402

import theme  # noqa: E402
from ui_image import ImageSection, resource_path  # noqa: E402
from ui_pdfchar import PdfCharSection  # noqa: E402
from ui_pdfpattern import PatternSection  # noqa: E402

VERSION = "v2.0"

NAV = [
    ("图片盲水印", [
        ("文字水印", ("image", 0)),
        ("图片水印", ("image", 1)),
        ("批量文字水印", ("image", 2)),
        ("暴力测试 / 核验", ("image", 3)),
        ("批量核验 / 记录", ("image", 4)),
    ]),
    ("PDF 字符水印", [
        ("打码入水印", ("char", 0)),
        ("反查溯源", ("char", 1)),
        ("截图取证", ("char", 2)),
        ("码表管理", ("char", 3)),
        ("自检 / 示例", ("char", 4)),
    ]),
    ("PDF 图案水印（备选）", [
        ("图案打码", ("pattern", 0)),
        ("图案反查", ("pattern", 1)),
    ]),
    ("工具箱", [
        ("总览与路径", ("about", 0)),
    ]),
]


class AboutPage(tk.Frame):
    """总览页：三个模块的分工、目录约定与注意事项。"""

    def __init__(self, master):
        super().__init__(master, bg=theme.CARD)
        self.on_open_notice = None

        head = tk.Frame(self, bg=theme.CARD)
        head.pack(fill="x", padx=theme.PAD, pady=(16, 6))
        tk.Label(head, text="青莲 · 水印工具箱", bg=theme.CARD, fg=theme.PRIMARY_DARK,
                 font=(theme.FONT, 17, "bold")).pack(anchor="w")
        tk.Label(head, text="图片盲水印 + PDF 字符水印 + PDF 图案水印，一个程序管完。",
                 bg=theme.CARD, fg=theme.SUBTEXT, font=theme.F_SMALL).pack(anchor="w", pady=(2, 0))

        cards = tk.Frame(self, bg=theme.CARD)
        cards.pack(fill="x", padx=theme.PAD, pady=10)
        items = [
            ("图片盲水印", "把文字或 logo 藏进图片像素，肉眼看不出来，不用原图就能提取。"
                           "适合图片外发溯源、版权核验，带暴力测试与批量核验报告。"),
            ("PDF 字符水印", "每个用户一串固定码（DB 开头），写进 PDF 的隐形文字层 + 极淡可见层。"
                             "反查毫秒级、不会认错，是站点下载的主方案。"),
            ("PDF 图案水印", "uid 直接派生图案/角度/偏移，反查靠像素比对，不需要码表。"
                             "抗剥离更强，但反查慢（3000 uid 约 8~9 秒），作为备选。"),
        ]
        for i, (name, desc) in enumerate(items):
            c = theme.card(cards)
            c.grid(row=0, column=i, sticky="nsew", padx=(0 if i == 0 else 8, 0))
            tk.Label(c, text="0%d" % (i + 1), bg=theme.CARD, fg=theme.ACCENT,
                     font=(theme.FONT, 15, "bold")).pack(anchor="w", padx=12, pady=(10, 0))
            tk.Label(c, text=name, bg=theme.CARD, fg=theme.PRIMARY_DARK, font=theme.F_H1).pack(
                anchor="w", padx=12)
            tk.Label(c, text=desc, bg=theme.CARD, fg=theme.SUBTEXT, font=theme.F_SMALL,
                     wraplength=300, justify="left").pack(anchor="w", padx=12, pady=(4, 12))
        for i in range(3):
            cards.columnconfigure(i, weight=1, uniform="c")

        paths = theme.card(self)
        paths.pack(fill="x", padx=theme.PAD, pady=(4, 10))
        tk.Label(paths, text="目录约定", bg=theme.CARD, fg=theme.PRIMARY_DARK,
                 font=theme.F_H1).pack(anchor="w", padx=12, pady=(10, 4))
        rows = [
            ("data/", "码表 codes.csv（敏感，别公开、记得备份）"),
            ("output/", "取证增强图、示例 PDF、自检结果"),
            ("web/", "PDF 下载站（PHP）与纯前端演示站"),
            ("docs/", "各模块详细说明与网站部署文档"),
            ("_archive/", "旧版本与重复副本，确认无用后可整个删掉"),
        ]
        for k, v in rows:
            line = tk.Frame(paths, bg=theme.CARD)
            line.pack(fill="x", padx=12, pady=1)
            tk.Label(line, text=k, bg=theme.CARD, fg=theme.PRIMARY, width=10, anchor="w",
                     font=theme.F_MONO).pack(side="left")
            tk.Label(line, text=v, bg=theme.CARD, fg=theme.SUBTEXT, font=theme.F_SMALL,
                     anchor="w").pack(side="left")

        warn = tk.Frame(paths, bg=theme.CARD)
        warn.pack(fill="x", padx=12, pady=(8, 12))
        tk.Label(warn, text="字符版的码能被专业工具删掉，图案版怕重排与扫描；两者都是“威慑 + 抓大意”，"
                            "不是绝对防得住。重要的文件建议两层一起上。",
                 bg=theme.CARD, fg=theme.DANGER, font=theme.F_SMALL,
                 wraplength=820, justify="left").pack(anchor="w")

        lic = theme.card(self)
        lic.pack(fill="x", padx=theme.PAD, pady=(0, 12))
        row = tk.Frame(lic, bg=theme.CARD)
        row.pack(fill="x", padx=12, pady=10)
        tk.Label(row, text="开源声明与许可", bg=theme.CARD, fg=theme.PRIMARY_DARK,
                 font=theme.F_H1).pack(side="left")
        tk.Label(row, text="本软件以 AGPL-3.0 发布 · 图片盲水印基于 MIT 项目 blind_watermark（guofei9987）二次开发",
                 bg=theme.CARD, fg=theme.SUBTEXT, font=theme.F_SMALL).pack(side="left", padx=12)
        ttk.Button(row, text="重新查看声明", command=lambda: self.on_open_notice and self.on_open_notice()) \
            .pack(side="right")


class Toolbox(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("青莲 · 水印工具箱  %s" % VERSION)
        self.geometry("1240x900")
        self.minsize(1120, 780)
        self.configure(bg=theme.BG)
        try:
            self.iconbitmap(resource_path("qinglian.ico"))
        except Exception:
            pass
        theme.style_ttk(self)

        self._build_header()

        body = tk.Frame(self, bg=theme.BG)
        body.pack(fill="both", expand=True)
        self._build_sidebar(body)

        self.content = tk.Frame(body, bg=theme.CARD, highlightbackground=theme.BORDER,
                                highlightthickness=1)
        self.content.pack(side="left", fill="both", expand=True, padx=(0, 12), pady=(0, 8))

        crumb = tk.Frame(self.content, bg=theme.CARD)
        crumb.pack(fill="x", padx=18, pady=(12, 0))
        self.crumb_group = tk.Label(crumb, text="", bg=theme.CARD, fg=theme.MUTED,
                                    font=theme.F_SMALL)
        self.crumb_group.pack(side="left")
        self.crumb_item = tk.Label(crumb, text="", bg=theme.CARD, fg=theme.PRIMARY_DARK,
                                   font=(theme.FONT, 11, "bold"))
        self.crumb_item.pack(side="left", padx=(8, 0))
        self.crumb_hint = tk.Label(crumb, text="", bg=theme.CARD, fg=theme.MUTED,
                                   font=theme.F_SMALL)
        self.crumb_hint.pack(side="right")
        tk.Frame(self.content, bg=theme.BORDER, height=1).pack(fill="x", padx=18, pady=(8, 0))

        self.host = tk.Frame(self.content, bg=theme.CARD)
        self.host.pack(fill="both", expand=True)

        self.image = ImageSection(self.host)
        self.pdfchar = PdfCharSection(self.host)
        self.pattern = PatternSection(self.host)
        self.about = AboutPage(self.host)
        self.about.on_open_notice = self.show_notice

        self.sections = {"image": self.image, "char": self.pdfchar,
                         "pattern": self.pattern, "about": self.about}
        self.placeholders = {}

        self._build_footer()
        self.show("image", 0)
        self.after(600, self.image.show_announcement)

    def show_notice(self):
        """总览页的入口：强制重看开源声明（不受「不再显示」影响）。"""
        self.image.show_announcement(force=True)

    # ------------------------------------------------------------ 头部
    def _build_header(self):
        h = tk.Frame(self, bg=theme.CARD, height=68)
        h.pack(fill="x")
        h.pack_propagate(False)

        try:
            from PIL import Image, ImageTk
            img = Image.open(resource_path("qinglian_256.png")).convert("RGBA")
            img = img.resize((40, 40), Image.LANCZOS)
            self._logo = ImageTk.PhotoImage(img)
            tk.Label(h, image=self._logo, bg=theme.CARD).pack(side="left", padx=(16, 8))
        except Exception:
            pass

        box = tk.Frame(h, bg=theme.CARD)
        box.pack(side="left", pady=12)
        tk.Label(box, text="青莲水印工具箱", bg=theme.CARD, fg=theme.PRIMARY_DARK,
                 font=theme.F_TITLE).pack(anchor="w")
        tk.Label(box, text="图片盲水印 · PDF 字符水印 · PDF 图案水印", bg=theme.CARD,
                 fg=theme.MUTED, font=theme.F_SUB).pack(anchor="w")

        ver = tk.Label(h, text=VERSION, bg=theme.PRIMARY_SOFT, fg=theme.PRIMARY,
                       font=(theme.FONT, 9, "bold"), padx=8, pady=2)
        ver.pack(side="left", padx=10, pady=20)

        btns = tk.Frame(h, bg=theme.CARD)
        btns.pack(side="right", padx=14)
        for text, cmd in (("数据目录", lambda: self._open(DATA_DIR)),
                          ("输出目录", lambda: self._open(OUT_DIR)),
                          ("使用说明", self._open_docs)):
            tk.Button(btns, text=text, command=cmd, relief="flat", bd=0,
                      bg=theme.PRIMARY_SOFT, fg=theme.PRIMARY_DARK, font=theme.F_SMALL,
                      padx=10, pady=4, cursor="hand2",
                      activebackground="#d5e8e0").pack(side="left", padx=4)

        tk.Frame(self, bg=theme.BORDER, height=1).pack(fill="x")

    def _open(self, path):
        try:
            os.startfile(path)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("打不开", str(e))

    def _open_docs(self):
        doc = os.path.join(APP_DIR, "docs", "使用说明.md")
        if os.path.exists(doc):
            os.startfile(doc)
        else:
            self._open(os.path.join(APP_DIR, "docs"))

    # ------------------------------------------------------------ 侧栏
    def _build_sidebar(self, parent):
        side = tk.Frame(parent, bg=theme.SIDEBAR, width=208)
        side.pack(side="left", fill="y")
        side.pack_propagate(False)

        self.nav_buttons = {}
        pad_top = 12
        for gi, (group, items) in enumerate(NAV):
            theme.GroupLabel(side, group).pack(fill="x", pady=(pad_top if gi else 14, 4))
            pad_top = 14
            for label, key in items:
                btn = theme.NavButton(side, label, lambda k=key: self.show(*k))
                btn.pack(fill="x")
                self.nav_buttons[key] = btn

    # ------------------------------------------------------------ 底部
    def _build_footer(self):
        bar = tk.Frame(self, bg=theme.SIDEBAR)
        bar.pack(side="bottom", fill="x")
        tk.Label(bar, text="数据目录：%s" % DATA_DIR, bg=theme.SIDEBAR, fg=theme.MUTED,
                 font=(theme.FONT, 8), anchor="w").pack(side="left", padx=12, pady=4)
        tk.Label(bar, text="青莲水印工具箱 %s" % VERSION, bg=theme.SIDEBAR, fg=theme.MUTED,
                 font=(theme.FONT, 8)).pack(side="right", padx=12)

    # ------------------------------------------------------------ 切换
    def show(self, section_key, index):
        for key, sec in self.sections.items():
            if key == section_key:
                sec.pack(fill="both", expand=True)
            else:
                sec.pack_forget()

        sec = self.sections[section_key]
        if section_key != "about":
            for page in sec.pages:
                page.pack_forget()
            page = sec.pages[index]
            page.configure(padding=(18, 14, 18, 14))
            page.pack(fill="both", expand=True)

        for key, btn in self.nav_buttons.items():
            btn.set_selected(key == (section_key, index))

        for group, items in NAV:
            for label, key in items:
                if key == (section_key, index):
                    self.crumb_group.configure(text=group)
                    self.crumb_item.configure(text=label)


def selftest():
    """打包后自检：字符版 / 图案版 / 图片版各跑一轮，结果写入 output/selftest_result.txt。"""
    import traceback

    lines, ok_all = [], True

    def step(name, fn):
        nonlocal ok_all
        try:
            ok, detail = fn()
        except Exception:
            ok, detail = False, traceback.format_exc()
        ok_all = ok_all and ok
        lines.append("[%s] %s  %s" % ("PASS" if ok else "FAIL", name, detail))

    def char_test():
        from core import wmcode, demo_make_pdf
        src = demo_make_pdf.make_demo()
        detail = []
        for uid in (1024, 777, 2001):
            code = wmcode.ensure_code(uid)
            dst = os.path.join(OUT_DIR, "st_%d.pdf" % uid)
            r1 = wmcode.mark(src, dst, code)
            r2 = wmcode.find(dst)
            good = r2["uid"] == uid and r1["pages"] > 0
            detail.append("uid=%s 码=%s 读回=%s" % (uid, code, r2["uid"]))
            if os.path.exists(dst):
                os.remove(dst)
            if not good:
                return False, "；".join(detail)
        clean = wmcode.find(src)
        detail.append("干净文件=%s" % ("正确拒绝" if clean["code"] is None else "误报"))
        return clean["code"] is None, "；".join(detail)

    def pattern_test():
        from core import demo_make_pdf
        from core import pattern_embed, pattern_identify
        src = demo_make_pdf.make_demo()
        dst = os.path.join(OUT_DIR, "st_pattern.pdf")
        tdir = pattern_embed.TEMPLATE_DIR
        r1 = pattern_embed.watermark_pdf(src, dst, 1024, tdir)
        r2 = pattern_identify.identify(dst, max_uid=1200, wm_dir=tdir)
        best = r2.get("candidates", [{}])[0].get("uid") if r2.get("ok") else None
        ok = bool(r1.get("ok")) and best == 1024
        return ok, "打码 uid=1024，反查最可能=%s，置信度=%s" % (
            best, r2.get("confidence") if r2.get("ok") else r2.get("error"))

    def image_test():
        import numpy as np
        from PIL import Image
        import ui_image
        src = os.path.join(OUT_DIR, "st_image_src.png")
        dst = os.path.join(OUT_DIR, "st_image_wm.png")
        w, h = 720, 540
        arr = np.zeros((h, w, 3), np.uint8)
        for y in range(h):
            arr[y, :] = (40 + y % 90, 90 + (y * 2) % 90, 120 + (y * 3) % 90)
        arr[100:300, 120:520] = (200, 210, 205)
        arr[320:420, 200:600] = (60, 90, 80)
        Image.fromarray(arr).save(src)

        text = "青莲-图片盲水印-自检"
        bit_len = ui_image.embed_text(src, text, dst)
        got_text = ui_image.extract_text(dst, bit_len)
        ok = text == got_text
        return ok, "嵌入「%s」→ 提取「%s」" % (text, got_text)

    step("字符水印（3 个 uid 打码读回 + 干净文件拒绝）", char_test)
    step("图案水印（uid=1024 打码后反查）", pattern_test)
    step("图片盲水印（文字嵌入后免原图提取）", image_test)

    lines.append("=" * 40)
    lines.append("PASS" if ok_all else "FAIL")
    out = os.path.join(OUT_DIR, "selftest_result.txt")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    try:
        print("\n".join(lines))
    except Exception:
        pass          # 窗口模式（无控制台）下 sys.stdout 为 None，忽略即可
    return 0 if ok_all else 1


def main():
    if "--selftest" in sys.argv:
        sys.exit(selftest())
    Toolbox().mainloop()


if __name__ == "__main__":
    main()