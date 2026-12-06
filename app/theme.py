# -*- coding: utf-8 -*-
"""统一视觉样式：配色、字体、常用控件。"""

import tkinter as tk
from tkinter import ttk

# ---------------------------------------------------------------- 配色
PRIMARY = "#1f6f5c"        # 青莲绿
PRIMARY_DARK = "#155445"
PRIMARY_SOFT = "#e3efe9"
ACCENT = "#b8894a"         # 旧金
BG = "#f2f6f4"             # 页面底色
SIDEBAR = "#e8f1ed"        # 侧栏
SIDEBAR_HOVER = "#dbe9e3"
CARD = "#ffffff"
TEXT = "#20302b"
SUBTEXT = "#5f7d74"
MUTED = "#8aa39b"
BORDER = "#d7e6e0"
DANGER = "#b1453b"

# ---------------------------------------------------------------- 字体
FONT = "Microsoft YaHei UI"
F_TITLE = (FONT, 15, "bold")
F_SUB = (FONT, 9)
F_H1 = (FONT, 12, "bold")
F_BODY = (FONT, 10)
F_SMALL = (FONT, 9)
F_NAV = (FONT, 10)
F_NAV_ACTIVE = (FONT, 10, "bold")
F_MONO = ("Consolas", 10)

PAD = 14


def style_ttk(root):
    """统一 ttk 控件外观（Treeview / Notebook / Combobox 等）。"""
    st = ttk.Style(root)
    try:
        st.theme_use("clam")
    except tk.TclError:
        pass
    st.configure(".", font=F_BODY, background=CARD, foreground=TEXT)
    st.configure("TFrame", background=CARD)
    st.configure("TLabel", background=CARD, foreground=TEXT, font=F_BODY)
    st.configure("TCheckbutton", background=CARD, foreground=TEXT, font=F_BODY)
    st.configure("TRadiobutton", background=CARD, foreground=TEXT, font=F_BODY)
    st.configure("TButton", font=F_BODY, padding=(10, 5))
    st.configure("TEntry", fieldbackground="#ffffff", padding=3)
    st.configure("TCombobox", padding=3)
    st.configure("Treeview", font=F_BODY, rowheight=26, fieldbackground="#ffffff",
                 background="#ffffff", bordercolor=BORDER)
    st.configure("Treeview.Heading", font=(FONT, 10, "bold"), background=PRIMARY_SOFT,
                 foreground=PRIMARY_DARK, relief="flat")
    st.map("Treeview", background=[("selected", PRIMARY_SOFT)],
           foreground=[("selected", PRIMARY_DARK)])
    st.configure("TSeparator", background=BORDER)
    st.configure("Vertical.TScrollbar", background="#dfeae6",
                 troughcolor="#f7faf9", bordercolor="#f7faf9", arrowcolor=SUBTEXT)


class NavButton(tk.Frame):
    """侧栏导航项：左侧色条 + 文字，选中/悬停有反馈。"""

    def __init__(self, master, text, command):
        super().__init__(master, bg=SIDEBAR, cursor="hand2")
        self.command = command
        self.selected = False

        self.bar = tk.Frame(self, bg=SIDEBAR, width=3)
        self.bar.pack(side="left", fill="y")
        self.label = tk.Label(self, text=text, bg=SIDEBAR, fg=TEXT, anchor="w",
                              font=F_NAV, padx=12, pady=7)
        self.label.pack(side="left", fill="both", expand=True)

        for w in (self, self.label, self.bar):
            w.bind("<Button-1>", self._click)
            w.bind("<Enter>", self._enter)
            w.bind("<Leave>", self._leave)

    def _click(self, _evt=None):
        self.command()

    def _enter(self, _evt=None):
        if not self.selected:
            for w in (self, self.label, self.bar):
                w.configure(bg=SIDEBAR_HOVER)

    def _leave(self, _evt=None):
        if not self.selected:
            for w in (self, self.label, self.bar):
                w.configure(bg=SIDEBAR)

    def set_selected(self, flag):
        self.selected = flag
        bg = "#ffffff" if flag else SIDEBAR
        for w in (self, self.label):
            w.configure(bg=bg)
        self.label.configure(fg=PRIMARY if flag else TEXT,
                             font=F_NAV_ACTIVE if flag else F_NAV)
        self.bar.configure(bg=PRIMARY if flag else bg)


class GroupLabel(tk.Label):
    def __init__(self, master, text):
        super().__init__(master, text=text, bg=SIDEBAR, fg=MUTED,
                         font=(FONT, 9, "bold"), anchor="w", padx=15)


def divider(master, pady=10):
    f = tk.Frame(master, bg=BORDER, height=1)
    f.pack(fill="x", pady=pady)
    return f


def card(master, **kw):
    return tk.Frame(master, bg=CARD, highlightbackground=BORDER,
                    highlightthickness=1, bd=0, **kw)


def hint(master, text, wrap=880):
    return tk.Label(master, text=text, bg=CARD, fg=SUBTEXT, font=F_SMALL,
                    anchor="w", justify="left", wraplength=wrap)


def page_title(master, title, desc=""):
    """每个页面顶部的标题区。"""
    box = tk.Frame(master, bg=CARD)
    tk.Label(box, text=title, bg=CARD, fg=PRIMARY_DARK, font=F_H1,
             anchor="w").pack(anchor="w")
    if desc:
        tk.Label(box, text=desc, bg=CARD, fg=SUBTEXT, font=F_SMALL,
                 anchor="w", justify="left", wraplength=900).pack(anchor="w", pady=(2, 0))
    return box