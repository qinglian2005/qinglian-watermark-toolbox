# -*- coding: utf-8 -*-
"""统一路径约定。

便携规则：
  · 打包成单文件 EXE 后，一律以 EXE 所在目录为根（sys.executable），
    绝不写进 PyInstaller 的临时解压目录 _MEIPASS，否则关闭程序后数据全丢。
  · 源码运行时，以工具箱根目录为根。

所有模块共用同一套 data/ 与 output/，不再各建一份。
"""
import os
import sys


def app_dir():
    if getattr(sys, "frozen", False):
        return os.path.dirname(os.path.abspath(sys.executable))
    here = os.path.dirname(os.path.abspath(__file__))      # app/core
    return os.path.dirname(os.path.dirname(here))          # 工具箱根目录


def resource_dir():
    """只读资源（图标、模板）：打包后位于 _MEIPASS/app/assets。"""
    if getattr(sys, "frozen", False):
        return os.path.join(getattr(sys, "_MEIPASS", app_dir()), "app")
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # app


def template_dir():
    """图案模板目录：源码态 app/core/templates，打包后 _MEIPASS/app/core/templates。"""
    return os.path.join(resource_dir(), "core", "templates")


APP_DIR = app_dir()
DATA_DIR = os.path.join(APP_DIR, "data")
OUT_DIR = os.path.join(APP_DIR, "output")
LOG_DIR = os.path.join(APP_DIR, "logs")

for _d in (DATA_DIR, OUT_DIR, LOG_DIR):
    os.makedirs(_d, exist_ok=True)