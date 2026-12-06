# -*- coding: utf-8 -*-
"""生成一份 3 页的中文示例 PDF，用于验证水印效果。

作为模块导入时不会立刻生成；需要调用 make_demo()。
"""
import os

from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.cidfonts import UnicodeCIDFont

try:
    from .app_paths import OUT_DIR
except ImportError:
    from app_paths import OUT_DIR

pdfmetrics.registerFont(UnicodeCIDFont("STSong-Light"))

OUT = os.path.join(OUT_DIR, "示例文档.pdf")

BODY = [
    "第一页 正文",
    "这是一份用于验证字符水印效果的示例文件。",
    "正文使用普通中文排版，水印是极淡的文字，覆盖整页。",
    "",
    "正常情况下几乎无法察觉；提高对比度后，",
    "可以看到平铺的那串码，它对应下载者的账号。",
    "就算有人截图也删不掉——因为码同时藏在隐形文字层里。",
]


def make_demo():
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    W, H = A4
    c = canvas.Canvas(OUT, pagesize=A4)

    def page(title, lines, pageno):
        c.setFont("STSong-Light", 20)
        c.drawString(72, H - 90, title)
        c.setFont("STSong-Light", 12)
        y = H - 140
        for line in lines:
            c.drawString(72, y, line)
            y -= 26
        c.setFont("STSong-Light", 10)
        c.drawRightString(W - 72, 40, f"第 {pageno} 页")

    page("示例文档 · 第一页", BODY, 1)
    c.showPage()
    page("示例文档 · 第二页", [
        "本页故意留出大片空白区域，",
        "方便在一大片白色背景上观察水印文字的浓度是否合适。",
    ], 2)
    c.showPage()
    page("示例文档 · 第三页", [
        "这一页也是空白为主，用来对比三页的水印是否一致。",
        "每页都应该能读出同一串码。",
    ], 3)
    c.save()
    return OUT


if __name__ == "__main__":
    out = make_demo()
    print("生成：", out, os.path.getsize(out), "字节")
