# -*- coding: utf-8 -*-
"""
青莲 · PDF 字符水印工具（图形界面）

功能：
  1. 打码：按 uid（自动分配/复用码）或直接指定码，把字符水印写进 PDF；
     可选两层都写 / 仅隐形反查层 / 仅可见防截图层，可调可见浓度。
  2. 反查：从 PDF 文本层 / 元数据读出码，映射到本地码表里的 uid。
  3. 截图取证：对截图或 PDF 去色、去噪、拉对比度、放大切片，方便人眼找码。
  4. 码表管理：查看本地码表、生成新码、为指定 uid 分配码。
  5. 自检 / 示例：生成示例 PDF，跑一遍打码→读回比对。

便携约定：codes.csv 放在 EXE 同级 data/，产物放在 EXE 同级 output/。
"""
import os
import sys
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox, simpledialog

from PIL import Image

from core import wmcode
from core import snapshot as snapshot_mod
from core import demo_make_pdf

# ---------- 主题配色 ----------
PRIMARY = "#1f6f5c"
BG = "#f4f8f7"
FG = "#23423c"
MUTED = "#6b8a82"
BORDER = "#dcebe7"

PDF_TYPES = [("PDF 文件", "*.pdf"), ("所有文件", "*.*")]
MEDIA_TYPES = [("图片 / PDF", "*.jpg *.jpeg *.png *.bmp *.webp *.pdf"), ("所有文件", "*.*")]

LAYER_SUFFIX = {"both": "已加水印", "hidden": "隐形层", "visible": "可见层"}


def resource_path(name):
    """兼容开发目录与 PyInstaller 打包后的临时解压目录。"""
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    for cand in (os.path.join(base, "app", "assets"), os.path.join(base, "assets")):
        p = os.path.join(cand, name)
        if os.path.exists(p):
            return p
    return os.path.join(base, "app", "assets", name)


class PdfCharSection(ttk.Frame):
    """PDF 字符水印模块（原独立 GUI 的五个页签，整体嵌入统一工具箱）。"""

    PAGES = ("打码入水印", "反查溯源", "截图取证", "码表管理", "自检 / 示例")

    def __init__(self, master):
        super().__init__(master)

        self.mark_tab = ttk.Frame(self)
        self.find_tab = ttk.Frame(self)
        self.ev_tab = ttk.Frame(self)
        self.code_tab = ttk.Frame(self)
        self.check_tab = ttk.Frame(self)
        self.pages = [self.mark_tab, self.find_tab, self.ev_tab,
                      self.code_tab, self.check_tab]

        self._build_mark_tab()
        self._build_find_tab()
        self._build_evidence_tab()
        self._build_code_tab()
        self._build_check_tab()

    # ============================================================ 通用工具
    @staticmethod
    def _ask_open(var, title, types):
        p = filedialog.askopenfilename(title=title, filetypes=types)
        if p:
            var.set(p)

    @staticmethod
    def _ask_save(var, title, default_name):
        p = filedialog.asksaveasfilename(title=title, defaultextension=".pdf",
                                          initialfile=default_name,
                                          filetypes=PDF_TYPES)
        if p:
            var.set(p)

    @staticmethod
    def _log(widget, msg):
        widget.configure(state="normal")
        widget.insert("end", msg + "\n")
        widget.see("end")
        widget.configure(state="disabled")

    def _run_async(self, target, done):
        """后台线程跑后端，完成后回主线程更新界面。"""
        def worker():
            try:
                res = target()
                err = None
            except Exception as e:  # noqa: BLE001
                res, err = None, str(e)
            self.after(0, lambda: done(res, err))
        threading.Thread(target=worker, daemon=True).start()

    # ------------------------------------------------------------ 打码页
    def _build_mark_tab(self):
        f = self.mark_tab
        f.columnconfigure(0, weight=1)
        f.rowconfigure(15, weight=1)

        ttk.Label(f, text="① 选择要打码的 PDF", foreground=PRIMARY,
                  font=("", 11, "bold")).grid(row=0, column=0, columnspan=2,
                                              sticky="w", pady=(2, 4))
        self.mark_src = tk.StringVar()
        ttk.Entry(f, textvariable=self.mark_src).grid(row=1, column=0, sticky="we", pady=2)
        ttk.Button(f, text="浏览…", command=lambda: self._ask_open(self.mark_src, "选择 PDF", PDF_TYPES)) \
            .grid(row=1, column=1, sticky="w", padx=(10, 0), pady=2)

        # 身份方式
        ttk.Label(f, text="② 身份方式", foreground=PRIMARY, font=("", 11, "bold")) \
            .grid(row=2, column=0, columnspan=2, sticky="w", pady=(16, 4))
        self.mark_mode = tk.StringVar(value="uid")
        ttk.Radiobutton(f, text="按用户 uid（没码就自动分配并记入码表）",
                        variable=self.mark_mode, value="uid",
                        command=self._toggle_mark_mode).grid(row=3, column=0, columnspan=2,
                                                             sticky="w", pady=1)
        ttk.Radiobutton(f, text="直接指定一串码（形如 DB7K2QX9M3PY）",
                        variable=self.mark_mode, value="code",
                        command=self._toggle_mark_mode).grid(row=4, column=0, columnspan=2,
                                                             sticky="w", pady=1)

        self.mark_uid = tk.StringVar()
        self.mark_code = tk.StringVar()
        idrow = ttk.Frame(f)
        idrow.grid(row=5, column=0, columnspan=2, sticky="w", padx=24, pady=(8, 2))
        ttk.Label(idrow, text="uid：").pack(side="left")
        self.uid_entry = ttk.Entry(idrow, textvariable=self.mark_uid, width=14)
        self.uid_entry.pack(side="left")
        ttk.Label(idrow, text="码：").pack(side="left", padx=(24, 4))
        self.code_entry = ttk.Entry(idrow, textvariable=self.mark_code, width=20)
        self.code_entry.pack(side="left")
        self._toggle_mark_mode()

        # 写入层
        ttk.Label(f, text="③ 写入层级", foreground=PRIMARY, font=("", 11, "bold")) \
            .grid(row=6, column=0, columnspan=2, sticky="w", pady=(16, 4))
        self.mark_layer = tk.StringVar(value="both")
        layers = [("两层都写（隐形反查层 + 可见防截图层，推荐）", "both"),
                  ("仅隐形反查层（肉眼完全看不出变化）", "hidden"),
                  ("仅可见防截图层（能看到那层淡字）", "visible")]
        for i, (txt, val) in enumerate(layers):
            ttk.Radiobutton(f, text=txt, variable=self.mark_layer, value=val,
                            command=self._toggle_layer).grid(row=7 + i, column=0, columnspan=2,
                                                             sticky="w", pady=1)

        # 浓度
        arow = ttk.Frame(f)
        arow.grid(row=10, column=0, columnspan=2, sticky="w", pady=(10, 2))
        ttk.Label(arow, text="④ 可见文字浓度").pack(side="left")
        self.mark_alpha = tk.StringVar(value="0.06")
        self.alpha_entry = ttk.Entry(arow, textvariable=self.mark_alpha, width=8)
        self.alpha_entry.pack(side="left", padx=8)
        ttk.Label(arow, text="0.02 极隐蔽但截图读不出 / 0.06 淡而不碍读（默认）/ 0.08 更抗截图",
                  foreground=MUTED).pack(side="left")

        # 输出
        ttk.Label(f, text="⑤ 输出文件（留空则存到源文件旁边）", foreground=PRIMARY,
                  font=("", 11, "bold")).grid(row=11, column=0, columnspan=2,
                                              sticky="w", pady=(16, 4))
        self.mark_out = tk.StringVar()
        ttk.Entry(f, textvariable=self.mark_out).grid(row=12, column=0, sticky="we", pady=2)
        ttk.Button(f, text="另存为…", command=lambda: self._ask_save(self.mark_out, "输出 PDF", "已加水印.pdf")) \
            .grid(row=12, column=1, sticky="w", padx=(10, 0), pady=2)

        ttk.Button(f, text="打码并自动反查一遍", command=self._do_mark) \
            .grid(row=13, column=0, sticky="w", pady=(14, 6))

        self.mark_log = tk.Text(f, width=1, height=10, wrap="word", relief="flat",
                                bg=BG, fg=FG, font=("", 10), padx=10, pady=8)
        self.mark_log.grid(row=15, column=0, columnspan=2, sticky="nsew", pady=(2, 0))
        self.mark_log.configure(state="disabled")
        self._toggle_layer()

    def _toggle_mark_mode(self):
        is_uid = self.mark_mode.get() == "uid"
        self.uid_entry.configure(state="normal" if is_uid else "disabled")
        self.code_entry.configure(state="disabled" if is_uid else "normal")

    def _toggle_layer(self):
        # 仅隐形层没有可见文字，浓度项禁用
        state = "disabled" if self.mark_layer.get() == "hidden" else "normal"
        self.alpha_entry.configure(state=state)

    def _do_mark(self):
        src = self.mark_src.get().strip().strip('"')
        if not src or not os.path.exists(src):
            messagebox.showwarning("提示", "请先选择有效的源 PDF 文件")
            return

        mode = self.mark_mode.get()
        layer = self.mark_layer.get()
        alpha_raw = self.mark_alpha.get().strip()
        try:
            alpha = float(alpha_raw) if alpha_raw else None
        except ValueError:
            messagebox.showerror("参数有误", "浓度必须是数字，例如 0.06")
            return

        try:
            uid = None
            if mode == "uid":
                uid_raw = self.mark_uid.get().strip()
                if not uid_raw.isdigit():
                    raise ValueError("uid 必须是纯数字，例如 1024")
                uid = int(uid_raw)
                code = wmcode.ensure_code(uid)
            else:
                code = self.mark_code.get().strip().upper()
                if not wmcode.CODE_RE.fullmatch(code):
                    raise ValueError("码格式不对，应形如 DB7K2QX9M3PY（DB + 10 位）")
        except ValueError as e:
            messagebox.showerror("参数有误", str(e))
            return

        out = self.mark_out.get().strip().strip('"')
        if not out:
            d = os.path.dirname(src)
            stem = os.path.splitext(os.path.basename(src))[0]
            tag = "_uid%d" % uid if uid is not None else ""
            out = os.path.join(d, "%s_%s%s.pdf" % (stem, LAYER_SUFFIX[layer], tag))

        self._log(self.mark_log, "正在打码：%s" % os.path.basename(src))
        self._mark_busy(True)

        def task():
            r1 = wmcode.mark(src, out, code, alpha=alpha, layer=layer)
            r2 = wmcode.find(out)
            return r1, r2

        def done(res, err):
            self._mark_busy(False)
            if err:
                self._log(self.mark_log, "❌ 出错：%s" % err)
                return
            r1, r2 = res
            self._log(self.mark_log, "✅ 打码完成：%s" % r1["out"])
            self._log(self.mark_log, "   写入页数 %d，跳过页数 %d，大小 %.1f KB"
                      % (r1["pages"], r1["skipped_pages"], r1["size_after"] / 1024))
            self._format_find(self.mark_log, r2, prefix="   反查回读：")

        self._run_async(task, done)

    def _mark_busy(self, busy):
        self.mark_log.configure(state="normal")
        if busy:
            self.mark_log.delete("1.0", "end")

    # ------------------------------------------------------------ 反查页
    def _build_find_tab(self):
        f = self.find_tab
        f.columnconfigure(0, weight=1)
        f.rowconfigure(3, weight=1)

        ttk.Label(f, text="选择要溯源的 PDF", foreground=PRIMARY,
                  font=("", 11, "bold")).grid(row=0, column=0, columnspan=2,
                                              sticky="w", pady=(2, 4))
        self.find_src = tk.StringVar()
        ttk.Entry(f, textvariable=self.find_src).grid(row=1, column=0, sticky="we", pady=2)
        ttk.Button(f, text="浏览…", command=lambda: self._ask_open(self.find_src, "选择 PDF", PDF_TYPES)) \
            .grid(row=1, column=1, sticky="w", padx=(10, 0), pady=2)
        ttk.Button(f, text="读取水印码", command=self._do_find) \
            .grid(row=2, column=0, sticky="w", pady=(12, 8))

        self.find_log = tk.Text(f, width=1, height=14, wrap="word", relief="flat",
                                bg=BG, fg=FG, font=("", 10), padx=10, pady=8)
        self.find_log.grid(row=3, column=0, columnspan=2, sticky="nsew")
        self.find_log.configure(state="disabled")

    def _do_find(self):
        src = self.find_src.get().strip().strip('"')
        if not src or not os.path.exists(src):
            messagebox.showwarning("提示", "请先选择有效的 PDF 文件")
            return
        self._log(self.find_log, "正在读码：%s" % os.path.basename(src))

        def task():
            return wmcode.find(src)

        def done(res, err):
            if err:
                self._log(self.find_log, "❌ 出错：%s" % err)
                return
            self.find_log.configure(state="normal")
            self.find_log.delete("1.0", "end")
            self._format_find(self.find_log, res, prefix="")
            self.find_log.configure(state="disabled")

        self._run_async(task, done)

    def _format_find(self, widget, r, prefix=""):
        if not r or not r.get("ok"):
            self._log(widget, prefix + "未读到水印码：文件可能没打过码，或码已被彻底清除。")
            return
        uid_txt = str(r["uid"]) if r["uid"] is not None else "本地码表未登记"
        self._log(widget, prefix + "码：%s" % r["code"])
        self._log(widget, prefix + "归属 uid：%s" % uid_txt)
        self._log(widget, prefix + "来源：%s；出现 %d 次；命中页码 %s"
                  % ({"text": "正文文本层", "metadata": "PDF 元数据"}.get(r["from"], r["from"]),
                     r["occurrences"], r["pages"]))

    # ------------------------------------------------------------ 取证页
    def _build_evidence_tab(self):
        f = self.ev_tab
        f.columnconfigure(0, weight=1)
        f.rowconfigure(4, weight=1)

        ttk.Label(f, text="选择截图（JPG/PNG）或 PDF", foreground=PRIMARY,
                  font=("", 11, "bold")).grid(row=0, column=0, columnspan=2,
                                              sticky="w", pady=(2, 4))
        self.ev_src = tk.StringVar()
        ttk.Entry(f, textvariable=self.ev_src).grid(row=1, column=0, sticky="we", pady=2)
        ttk.Button(f, text="浏览…", command=lambda: self._ask_open(self.ev_src, "选择图片或 PDF", MEDIA_TYPES)) \
            .grid(row=1, column=1, sticky="w", padx=(10, 0), pady=2)

        drow = ttk.Frame(f)
        drow.grid(row=2, column=0, columnspan=2, sticky="w", pady=(12, 2))
        ttk.Label(drow, text="渲染 DPI：").pack(side="left")
        self.ev_dpi = tk.StringVar(value="200")
        ttk.Entry(drow, textvariable=self.ev_dpi, width=8).pack(side="left")
        ttk.Label(drow, text="（仅 PDF 生效，截图可忽略）", foreground=MUTED).pack(side="left", padx=6)

        bar = ttk.Frame(f)
        bar.grid(row=3, column=0, columnspan=2, sticky="w", pady=(8, 8))
        ttk.Button(bar, text="增强并切片取证", command=self._do_evidence).pack(side="left")
        self.ev_open_btn = ttk.Button(bar, text="打开增强图", command=self._open_evidence, state="disabled")
        self.ev_open_btn.pack(side="left", padx=10)

        self.ev_log = tk.Text(f, width=1, height=12, wrap="word", relief="flat",
                              bg=BG, fg=FG, font=("", 10), padx=10, pady=8)
        self.ev_log.grid(row=4, column=0, columnspan=2, sticky="nsew")
        self.ev_log.configure(state="disabled")
        self._ev_full = None

    def _do_evidence(self):
        src = self.ev_src.get().strip().strip('"')
        if not src or not os.path.exists(src):
            messagebox.showwarning("提示", "请先选择有效的图片或 PDF 文件")
            return
        try:
            dpi = int(self.ev_dpi.get().strip() or 200)
        except ValueError:
            messagebox.showerror("参数有误", "DPI 必须是数字，例如 200")
            return

        self._log(self.ev_log, "正在增强：%s" % os.path.basename(src))

        def task():
            img = snapshot_mod.load(src, dpi)
            enh = snapshot_mod.enhance(img)
            outdir = wmcode.OUT_DIR
            os.makedirs(outdir, exist_ok=True)
            stem = os.path.splitext(os.path.basename(src))[0]
            full = os.path.join(outdir, "%s_增强.png" % stem)
            enh.save(full)
            big = enh.resize((enh.width * 2, enh.height * 2), Image.LANCZOS)
            tiles = []
            for rr in range(2):
                for cc in range(2):
                    box = (cc * enh.width, rr * enh.height,
                           (cc + 1) * enh.width, (rr + 1) * enh.height)
                    t = big.crop(box)
                    p = os.path.join(outdir, "%s_切片%d.png" % (stem, rr * 2 + cc + 1))
                    t.save(p)
                    tiles.append(p)
            return full, tiles

        def done(res, err):
            if err:
                self._log(self.ev_log, "❌ 出错：%s" % err)
                return
            full, tiles = res
            self._ev_full = full
            self.ev_open_btn.configure(state="normal")
            self._log(self.ev_log, "✅ 增强图：%s" % full)
            for t in tiles:
                self._log(self.ev_log, "   切片：%s" % t)
            self._log(self.ev_log, "提示：码形如 DB + 10 位大写字母数字，倾斜约 30° 满页重复；"
                                   "任意一处能看清即为该串码。")

        self._run_async(task, done)

    def _open_evidence(self):
        if self._ev_full and os.path.exists(self._ev_full):
            os.startfile(self._ev_full)

    # ------------------------------------------------------------ 码表页
    def _build_code_tab(self):
        f = self.code_tab
        top = ttk.Frame(f)
        top.pack(fill="x", padx=8, pady=8)
        ttk.Label(top, text="本地码表（data/codes.csv，属敏感数据，请勿公开）",
                  foreground=PRIMARY, font=("", 11, "bold")).pack(side="left")

        btns = ttk.Frame(f)
        btns.pack(fill="x", padx=8, pady=(0, 6))
        for txt, cmd in (("导入码表…", self._import_codes),
                         ("导出码表…", self._export_codes),
                         ("生成新码（仅展示）", self._gen_code),
                         ("为指定 uid 分配码", self._assign_code),
                         ("刷新", self._refresh_codes)):
            ttk.Button(btns, text=txt, command=cmd).pack(side="left", padx=(0, 8))

        cols = ("uid", "code", "created_at")
        self.code_tree = ttk.Treeview(f, columns=cols, show="headings", height=14)
        self.code_tree.heading("uid", text="uid")
        self.code_tree.heading("code", text="码")
        self.code_tree.heading("created_at", text="分配时间")
        self.code_tree.column("uid", width=120, anchor="center")
        self.code_tree.column("code", width=200, anchor="center")
        self.code_tree.column("created_at", width=220, anchor="center")
        self.code_tree.pack(fill="both", expand=True, padx=8, pady=6)

        bottom = ttk.Frame(f)
        bottom.pack(fill="x", padx=8, pady=6)
        ttk.Button(bottom, text="打开 data 目录", command=lambda: os.startfile(wmcode.DATA_DIR)) \
            .pack(side="left")
        self.code_tip = ttk.Label(bottom, text="", foreground=MUTED)
        self.code_tip.pack(side="left", padx=12)

        ttk.Label(f, text="导出用于备份或交接给对方；导入按「同 uid 保留本地原码」合并，"
                          "不会改动已发出文件对应的码。",
                  foreground=MUTED, wraplength=860).pack(anchor="w", padx=8, pady=(0, 6))

        self._refresh_codes()

    # ---------- 码表导出 / 导入
    def _export_codes(self):
        import datetime
        rows = wmcode._read_rows()
        if not rows:
            messagebox.showinfo("提示", "当前码表是空的，没有可导出的内容。")
            return
        path = filedialog.asksaveasfilename(
            title="导出码表", defaultextension=".csv",
            initialfile="码表_备份_%s.csv" % datetime.datetime.now().strftime("%Y%m%d_%H%M"),
            filetypes=[("CSV 表格", "*.csv"), ("所有文件", "*.*")])
        if not path:
            return
        try:
            n = wmcode.export_codes(path)
            messagebox.showinfo(
                "导出成功",
                "已导出 %d 条记录：\n%s\n\n这份文件就是身份表，请勿上传网盘公开区或发给无关的人。" % (n, path))
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("导出失败", "%s: %s" % (type(e).__name__, e))

    def _import_codes(self):
        path = filedialog.askopenfilename(
            title="选择要合并的码表 CSV",
            filetypes=[("CSV 表格", "*.csv"), ("所有文件", "*.*")])
        if not path:
            return
        if not messagebox.askyesno(
                "确认合并",
                "将把 %s 里的记录合并进本地码表。\n\n"
                "· uid 相同且码相同 → 跳过\n"
                "· uid 相同但码不同 → 保留本地原码（不改动已发出文件）\n"
                "· 全新记录 → 追加\n\n"
                "继续吗？" % os.path.basename(path)):
            return
        try:
            r = wmcode.import_codes(path)
        except Exception as e:  # noqa: BLE001
            messagebox.showerror("导入失败", "%s: %s" % (type(e).__name__, e))
            return

        self._refresh_codes()
        lines = ["新增 %d 条，重复跳过 %d 条，冲突 %d 条，格式错误 %d 条。"
                 % (len(r["added"]), len(r["dup"]), len(r["conflict"]), len(r["invalid"]))]
        if r["conflict_samples"]:
            lines.append("")
            lines.append("冲突样例（本地码已保留）：")
            for uid, code, keep in r["conflict_samples"]:
                lines.append("  uid %s：导入 %s ／ 本地 %s" % (uid, code, keep))
        if r["invalid"]:
            lines.append("")
            lines.append("格式错误的行已跳过（uid 必须纯数字，码必须形如 DB7K2QX9M3PY）。")
        messagebox.showinfo("导入完成", "\n".join(lines))

    def _refresh_codes(self):
        for i in self.code_tree.get_children():
            self.code_tree.delete(i)
        rows = wmcode._read_rows()
        for r in rows:
            self.code_tree.insert("", "end", values=(r.get("uid"), r.get("code"), r.get("created_at")))
        self.code_tip.configure(text="共 %d 条" % len(rows))

    def _gen_code(self):
        code = wmcode.new_code()
        messagebox.showinfo("新码（未记入码表）", "生成的码：%s\n\n如需绑定到某个 uid，用「为指定 uid 分配码」。" % code)

    def _assign_code(self):
        uid = simpledialog.askstring("分配码", "输入用户 uid（纯数字）：", parent=self)
        if uid is None:
            return
        uid = uid.strip()
        if not uid.isdigit():
            messagebox.showerror("参数有误", "uid 必须是纯数字")
            return
        code = wmcode.ensure_code(int(uid))
        self._refresh_codes()
        messagebox.showinfo("分配完成", "uid %s 的码：%s" % (uid, code))

    # ------------------------------------------------------------ 自检页
    def _build_check_tab(self):
        f = self.check_tab
        ttk.Label(f, text="生成示例 PDF 并跑一遍「打码 → 读回 → 比对」自检",
                  foreground=PRIMARY, font=("", 11, "bold")).pack(anchor="w", padx=8, pady=8)
        bar = ttk.Frame(f)
        bar.pack(fill="x", padx=8)
        ttk.Button(bar, text="生成示例 PDF", command=self._make_demo).pack(side="left", padx=4)
        ttk.Button(bar, text="运行自检", command=self._run_selfcheck).pack(side="left", padx=4)

        self.check_log = tk.Text(f, width=1, height=14, wrap="word", relief="flat",
                                 bg=BG, fg=FG, font=("", 10), padx=10, pady=8)
        self.check_log.pack(fill="both", expand=True, padx=8, pady=6)
        self.check_log.configure(state="disabled")

        note = ("说明：自检会把 1024 / 777 / 2001 三个示例 uid 写入本地码表；"
                "干净文件必须读不出码。字符水印在截图、打印扫描、转图片拼回 PDF 后会失效。")
        ttk.Label(f, text=note, foreground=MUTED, wraplength=820).pack(anchor="w", padx=8, pady=4)

    def _make_demo(self):
        try:
            out = demo_make_pdf.make_demo()
            self._log(self.check_log, "✅ 示例 PDF：%s" % out)
        except Exception as e:  # noqa: BLE001
            self._log(self.check_log, "❌ 出错：%s" % e)

    def _run_selfcheck(self):
        self._log(self.check_log, "开始自检…")

        def task():
            if not os.path.exists(demo_make_pdf.OUT):
                demo_make_pdf.make_demo()
            src = demo_make_pdf.OUT
            lines, ok_all = [], True
            for uid in (1024, 777, 2001):
                code = wmcode.ensure_code(uid)
                dst = os.path.join(wmcode.OUT_DIR, "t_%d.pdf" % uid)
                r1 = wmcode.mark(src, dst, code)
                r2 = wmcode.find(dst)
                same = r2["uid"] == uid
                ok_all = ok_all and same and r1["ok"]
                lines.append("uid=%-6s 码=%-13s 页=%s 读回=%-13s 归属=%-6s %s"
                             % (uid, code, r1["pages"], r2["code"], r2["uid"],
                                "✅" if same else "❌"))
                if os.path.exists(dst):
                    os.remove(dst)
            r3 = wmcode.find(src)
            clean_ok = r3["code"] is None
            ok_all = ok_all and clean_ok
            lines.append("干净文件      读出码=%-13s %s"
                         % (r3["code"], "✅ 正确拒绝" if clean_ok else "❌ 误报"))
            lines.append("全部通过 ✅" if ok_all else "有失败项 ❌")
            return lines, ok_all

        def done(res, err):
            if err:
                self._log(self.check_log, "❌ 出错：%s" % err)
                return
            lines, ok_all = res
            self.check_log.configure(state="normal")
            self.check_log.delete("1.0", "end")
            for ln in lines:
                self._log(self.check_log, ln)
            self.check_log.configure(state="disabled")

        self._run_async(task, done)


def _cli_selftest():
    """打包后自检：生成示例 PDF → 三 uid 打码读回 → 干净文件拒绝 → 取证增强。

    结果写入 output/selftest_result.txt，退出码 0=通过，1=失败。
    用法：PDFWatermark.exe --selftest
    """
    import traceback
    lines, ok_all = [], True
    try:
        demo_make_pdf.make_demo()
        src = demo_make_pdf.OUT
        for uid in (1024, 777, 2001):
            code = wmcode.ensure_code(uid)
            dst = os.path.join(wmcode.OUT_DIR, "t_%d.pdf" % uid)
            r1 = wmcode.mark(src, dst, code)
            r2 = wmcode.find(dst)
            same = r2["uid"] == uid
            ok_all = ok_all and same and r1["ok"]
            lines.append("uid=%-6s 码=%-13s 页=%s 读回=%-13s 归属=%-6s %s"
                         % (uid, code, r1["pages"], r2["code"], r2["uid"],
                            "✅" if same else "❌"))
            if os.path.exists(dst):
                os.remove(dst)
        r3 = wmcode.find(src)
        clean_ok = r3["code"] is None
        ok_all = ok_all and clean_ok
        lines.append("干净文件 读出码=%-13s %s"
                     % (r3["code"], "✅ 正确拒绝" if clean_ok else "❌ 误报"))
        img = snapshot_mod.load(src, 150)
        enh = snapshot_mod.enhance(img)
        ep = os.path.join(wmcode.OUT_DIR, "selftest_evidence.png")
        enh.save(ep)
        lines.append("取证增强图：%s" % ep)
    except Exception:
        ok_all = False
        lines.append(traceback.format_exc())

    lines.append("=" * 40)
    lines.append("PASS" if ok_all else "FAIL")
    out = os.path.join(wmcode.OUT_DIR, "selftest_result.txt")
    with open(out, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")
    sys.exit(0 if ok_all else 1)


if __name__ == "__main__":
    _root = tk.Tk()
    _root.title("青莲 · PDF 字符水印工具  v1.0")
    _root.geometry("900x760")
    _sec = PdfCharSection(_root)
    _sec.pack(fill="both", expand=True)
    _sec.mark_tab.pack(fill="both", expand=True)
    _root.mainloop()
