# 第三方组件与许可（THIRD-PARTY）

本软件（青莲 · 水印工具箱 v2.0）在运行与打包时使用了下列第三方组件。逐个列出的目的只有一个：让使用和再分发它的人知道各自的许可义务。

## 一、核心算法来源（重点）

| 组件 | 版本 | 许可 | 版权 | 用途 |
|---|---|---|---|---|
| blind_watermark | 0.4.4 | **MIT** | Copyright (c) 2019 guofei9987 | 图片盲水印的嵌入 / 提取算法 |
| 上游地址 | — | — | https://github.com/guofei9987/blind_watermark | 本项目为其**修改版**，非官方发布 |

MIT 的义务很轻：再分发时保留版权声明与许可声明即可。本包 `licenses\NOTICE.txt` 已附上游许可全文。

## 二、PDF 与图像处理

| 组件 | 许可 | 说明 |
|---|---|---|
| PyMuPDF（fitz） | **AGPL-3.0** 或 Artifex 商业许可 | PDF 页面渲染（截图取证、图案反查） |
| pypdf | BSD-3-Clause | PDF 读写、页面对象操作 |
| reportlab | BSD-3-Clause | 生成水印覆盖层、示例 PDF |
| opencv-python | Apache-2.0（OpenCV 本体） | 图像读入、旋转、压缩、指纹计算 |
| NumPy | BSD-3-Clause | 数组运算 |
| PyWavelets | MIT | 小波变换（盲水印核心依赖） |
| Pillow | MIT-CMU（HPND） | 图像增强、切片、报告长图生成 |

### 关于 PyMuPDF 的 AGPL 提醒

PyMuPDF 采用 AGPL-3.0（或付费商业授权）。AGPL 属于强传染性许可：**把采用 AGPL 库的程序对外分发（含打包成 EXE 发给外部人员）时，通常需要一并提供对应源码**。

实践中：

- 自己用、团队内部用、发给自己的客户做一次性服务 → 一般无人主张，风险极低；
- 对外商业分发（卖软件、给甲方交付成品） → 建议二选一：
  1. 购买 Artifex 的 PyMuPDF 商业授权；
  2. 把 PDF 渲染从 PyMuPDF 换成 pypdfium2（BSD/Apache）或 poppler 系绑定，重新打包。

如果你只是发给朋友或自己店里用，忽略这条即可，但请知悉。

## 三、运行时与打包

| 组件 | 许可 | 说明 |
|---|---|---|
| Python 3.14 | PSF License 2.0 | 解释器，已打包进 EXE |
| Tcl/Tk | BSD 类许可 | 图形界面 |
| PyInstaller | GPL-2.0 **含例外条款** | 打包工具；其例外明确：用它打包的产物不受 GPL 约束 |

## 四、本软件自身

青莲 · 水印工具箱 v2.0 整体以 **MIT** 协议发布，见 `LICENSE-QingLian.txt`。
其中 PDF 字符水印、PDF 图案水印、PDF 下载站为原创实现；图片盲水印模块为上述上游项目的修改版。

再分发时请保留：`LICENSE-QingLian.txt`、`NOTICE.txt`、本文件。

---

最后更新：2026-12-06