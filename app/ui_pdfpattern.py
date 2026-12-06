# -*- coding: utf-8 -*-
"""PDF 图案水印（备选方案）：uid → 模板编号 + 旋转角 + 偏移，离线可逆反查。"""

import os
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

import theme
from core import pattern_embed, pattern_identify
from core.app_paths import OUT_DIR

PDF_TYPES = [("PDF 文件", "*.pdf"), ("所有文件", "*.*")]
TEMPLATE_DIR = pattern_embed.TEMPLATE_DIR


class PatternSection(ttk.Frame):
    PAGES = ("图案打码", "图案反查")

    def __init__(self, master):
        super().__init__(master)
        self.mark_tab = ttk.Frame(self)
        self.find_tab = ttk.Frame(self)
        self.pages = [self.mark_tab, self.find_tab]
        self._build_mark_tab()
        self._build_find_tab()

    # ------------------------------------------------------------ 通用
    @staticmethod
    def _ask_open(var, title, types):
        p = filedialog.askopenfilename(title=title, filetypes=types)
        if p:
            var.set(p)

    @staticmethod
    def _ask_save(var, title, default_name):
        p = filedialog.asksaveasfilename(title=title, defaultextension=".pdf",
                                         initialfile=default_name, filetypes=PDF_TYPES)
        if p:
            var.set(p)

    @staticmethod
    def _log(widget, msg):
        widget.configure(state="normal")
        widget.insert("end", msg + "\n")
        widget.see("end")
        widget.configure(state="disabled")

    def _run_async(self, target, done):
        def worker():
            try:
                res, err = target(), None
            except Exception as e:  # noqa: BLE001
                res, err = None, "%s: %s" % (type(e).__name__, e)
            self.after(0, lambda: done(res, err))
        threading.Thread(target=worker, daemon=True).start()

    # ------------------------------------------------------------ 打码页
    def _build_mark_tab(self):
        f = self.mark_tab
        theme.page_title(
            f, "图案打码（备选方案）",
            "同一份文件打两层：图案由 uid 确定性派生（模板 / 角度 / 偏移），肉眼几乎不可见；"
            "反查靠像素比对，不需要码表。抗剥离强于字符版，但反查慢一些。"
        ).grid(row=0, column=0, columnspan=3, sticky="w", padx=12, pady=(12, 8))

        tk.Label(f, text="源 PDF：", bg=theme.CARD, font=theme.F_BODY).grid(
            row=1, column=0, sticky="e", padx=(12, 4), pady=6)
        self.p_src = tk.StringVar()
        ttk.Entry(f, textvariable=self.p_src, width=66).grid(row=1, column=1, sticky="w", pady=6)
        ttk.Button(f, text="浏览…",
                   command=lambda: self._ask_open(self.p_src, "选择 PDF", PDF_TYPES)).grid(
            row=1, column=2, padx=8)

        tk.Label(f, text="输出 PDF：", bg=theme.CARD, font=theme.F_BODY).grid(
            row=2, column=0, sticky="e", padx=(12, 4), pady=6)
        self.p_out = tk.StringVar()
        ttk.Entry(f, textvariable=self.p_out, width=66).grid(row=2, column=1, sticky="w", pady=6)
        ttk.Button(f, text="另存为…",
                   command=lambda: self._ask_save(self.p_out, "输出 PDF", "已加图案水印.pdf")).grid(
            row=2, column=2, padx=8)

        tk.Label(f, text="用户 uid：", bg=theme.CARD, font=theme.F_BODY).grid(
            row=3, column=0, sticky="e", padx=(12, 4), pady=6)
        self.p_uid = tk.StringVar()
        ttk.Entry(f, textvariable=self.p_uid, width=16).grid(row=3, column=1, sticky="w", pady=6)

        tk.Label(f, text="平铺块边长：", bg=theme.CARD, font=theme.F_BODY).grid(
            row=4, column=0, sticky="e", padx=(12, 4), pady=6)
        self.p_tile = tk.StringVar(value=str(pattern_embed.DEFAULT_TILE))
        ttk.Entry(f, textvariable=self.p_tile, width=10).grid(row=4, column=1, sticky="w", pady=6)
        tk.Label(f, text="pt，默认 150；改了以后反查必须填同一个值",
                 bg=theme.CARD, fg=theme.MUTED, font=theme.F_SMALL).grid(
            row=4, column=1, sticky="w", padx=(90, 0))

        ttk.Button(f, text="打图案水印", command=self._do_mark).grid(
            row=5, column=1, sticky="w", pady=(10, 6))

        self.p_log = tk.Text(f, width=1, height=12, wrap="word", relief="flat",
                             bg="#f7fbf9", fg=theme.TEXT, font=("", 10), padx=10, pady=8)
        self.p_log.grid(row=6, column=0, columnspan=3, sticky="nsew", padx=12, pady=(4, 12))
        self.p_log.configure(state="disabled")
        f.columnconfigure(1, weight=1)
        f.rowconfigure(6, weight=1)

    def _do_mark(self):
        src = self.p_src.get().strip().strip('"')
        if not src or not os.path.exists(src):
            messagebox.showwarning("提示", "请先选择有效的源 PDF")
            return
        uid_raw = self.p_uid.get().strip()
        if not uid_raw.isdigit():
            messagebox.showerror("参数有误", "uid 必须是纯数字，例如 1024")
            return
        uid = int(uid_raw)
        try:
            tile = int(self.p_tile.get().strip() or pattern_embed.DEFAULT_TILE)
        except ValueError:
            messagebox.showerror("参数有误", "平铺块边长必须是整数")
            return

        out = self.p_out.get().strip().strip('"')
        if not out:
            d = os.path.dirname(src)
            stem = os.path.splitext(os.path.basename(src))[0]
            out = os.path.join(d, "%s_图案水印_uid%d.pdf" % (stem, uid))

        self._log(self.p_log, "正在打图案水印：%s" % os.path.basename(src))

        def task():
            return pattern_embed.watermark_pdf(src, out, uid, TEMPLATE_DIR, tile)

        def done(res, err):
            if err:
                self._log(self.p_log, "❌ 出错：%s" % err)
                return
            self._log(self.p_log, "✅ 完成：%s" % res["out"])
            self._log(self.p_log, "   uid=%s  图案=%s(#%s)  角度=%.1f°  偏移=(%s, %s)"
                      % (res["uid"], res["template"], res["watermark_id"],
                         res["angle"], res["offset_x"], res["offset_y"]))
            self._log(self.p_log, "   页数 %d，跳过 %d，大小 %.1f KB"
                      % (res["pages"], res["skipped_pages"], res["size_after"] / 1024))

        self._run_async(task, done)

    # ------------------------------------------------------------ 反查页
    def _build_find_tab(self):
        f = self.find_tab
        theme.page_title(
            f, "图案反查",
            "读取 PDF 里残留的暗纹，按 uid 空间逐个比对，给出最可能的归属。"
            "搜索范围越大越慢：3000 个 uid 约 8~9 秒。"
        ).grid(row=0, column=0, columnspan=3, sticky="w", padx=12, pady=(12, 8))

        tk.Label(f, text="待查 PDF：", bg=theme.CARD, font=theme.F_BODY).grid(
            row=1, column=0, sticky="e", padx=(12, 4), pady=6)
        self.f_src = tk.StringVar()
        ttk.Entry(f, textvariable=self.f_src, width=66).grid(row=1, column=1, sticky="w", pady=6)
        ttk.Button(f, text="浏览…",
                   command=lambda: self._ask_open(self.f_src, "选择 PDF", PDF_TYPES)).grid(
            row=1, column=2, padx=8)

        tk.Label(f, text="最大 uid：", bg=theme.CARD, font=theme.F_BODY).grid(
            row=2, column=0, sticky="e", padx=(12, 4), pady=6)
        self.f_maxuid = tk.StringVar(value="3000")
        ttk.Entry(f, textvariable=self.f_maxuid, width=12).grid(row=2, column=1, sticky="w", pady=6)

        tk.Label(f, text="平铺块边长：", bg=theme.CARD, font=theme.F_BODY).grid(
            row=3, column=0, sticky="e", padx=(12, 4), pady=6)
        self.f_tile = tk.StringVar(value=str(pattern_embed.DEFAULT_TILE))
        ttk.Entry(f, textvariable=self.f_tile, width=10).grid(row=3, column=1, sticky="w", pady=6)

        bar = tk.Frame(f, bg=theme.CARD)
        bar.grid(row=4, column=1, sticky="w", pady=(10, 6))
        ttk.Button(bar, text="开始反查", command=self._do_find).pack(side="left")
        self.f_tip = tk.Label(bar, text="", bg=theme.CARD, fg=theme.SUBTEXT, font=theme.F_SMALL)
        self.f_tip.pack(side="left", padx=12)

        cols = ("rank", "uid", "score", "template", "angle", "offset")
        self.f_tree = ttk.Treeview(f, columns=cols, show="headings", height=7)
        for c, t, w in (("rank", "名次", 50), ("uid", "uid", 90), ("score", "匹配度", 90),
                        ("template", "图案", 90), ("angle", "角度", 90), ("offset", "偏移", 100)):
            self.f_tree.heading(c, text=t)
            self.f_tree.column(c, width=w, anchor="center")
        self.f_tree.grid(row=5, column=0, columnspan=3, sticky="we", padx=12, pady=(4, 6))

        self.f_log = tk.Text(f, width=1, height=8, wrap="word", relief="flat",
                             bg="#f7fbf9", fg=theme.TEXT, font=("", 10), padx=10, pady=8)
        self.f_log.grid(row=6, column=0, columnspan=3, sticky="nsew", padx=12, pady=(4, 12))
        self.f_log.configure(state="disabled")
        f.columnconfigure(1, weight=1)
        f.rowconfigure(6, weight=1)

    def _do_find(self):
        src = self.f_src.get().strip().strip('"')
        if not src or not os.path.exists(src):
            messagebox.showwarning("提示", "请先选择有效的 PDF")
            return
        try:
            max_uid = int(self.f_maxuid.get().strip() or 3000)
            tile = int(self.f_tile.get().strip() or pattern_embed.DEFAULT_TILE)
        except ValueError:
            messagebox.showerror("参数有误", "最大 uid 与平铺块边长必须是整数")
            return
        if max_uid <= 0 or max_uid > 50000:
            messagebox.showerror("参数有误", "最大 uid 建议在 1~50000 之间")
            return

        for i in self.f_tree.get_children():
            self.f_tree.delete(i)
        self.f_tip.configure(text="比对中，请稍候…")
        self._log(self.f_log, "开始反查：%s（搜索 1~%d）" % (os.path.basename(src), max_uid))

        def task():
            return pattern_identify.identify(src, max_uid=max_uid, tile=tile,
                                             wm_dir=TEMPLATE_DIR, top=5)

        def done(res, err):
            self.f_tip.configure(text="")
            if err:
                self._log(self.f_log, "❌ 出错：%s" % err)
                return
            if not res.get("ok"):
                self._log(self.f_log, "未识别：%s" % res.get("error", "未知原因"))
                return
            det = res["detected"]
            self._log(self.f_log, "检出图案 %s（相似 %.2f），候选 %d 个，置信度：%s"
                      % (det["template"], det["template_score"], det["searched"],
                         {"high": "高", "low": "低", "none": "无"}.get(res["confidence"], res["confidence"])))
            for i, c in enumerate(res["candidates"], 1):
                self.f_tree.insert("", "end", values=(
                    i, c["uid"], "%.3f" % c["score"], c["template"],
                    "%.1f°" % c["angle"], "(%d, %d)" % (c["offset_x"], c["offset_y"])))
            best = res["candidates"][0] if res["candidates"] else None
            if best:
                self._log(self.f_log, "最可能：uid=%s（匹配度 %.3f）" % (best["uid"], best["score"]))

        self._run_async(task, done)