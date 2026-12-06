# 第三方组件与许可（THIRD-PARTY）

本软件（青莲 · 水印工具箱 v2.0）在运行与打包时使用了下列第三方组件。逐个列出的目的只有一个：让使用和再分发它的人知道各自的许可义务。

## 一、核心算法来源（重点）

| 组件 | 版本 | 许可 | 版权 | 用途 |
|---|---|---|---|---|
| blind_watermark | 0.4.4 | **MIT** | Copyright (c) 2019 guofei9987 | 图片盲水印的嵌入 / 提取算法 |
| 上游地址 | — | — | https://github.com/guofei9987/blind_watermark | 本项目的图片模块调用其算法，非官方发布 |

需要说清楚三件事：

1. **未复制源码。** 本项目通过 `from blind_watermark import WaterMark` 等 pip 依赖调用其能力，上游代码以独立库的形式存在，不属于本项目的源码。
2. **仍保留声明。** MIT 要求在分发时保留版权与许可声明，本仓库 `NOTICE` 已附上游许可全文。
3. **可以整体改用更强许可。** MIT 明确授予 sublicense 权利，且与 AGPL-3.0 兼容；即使将来把上游源码片段并入本项目，整体采用 AGPL-3.0 依然合规，前提仍是保留上述声明。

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

PyMuPDF 采用 AGPL-3.0（或付费商业授权）。本项目自身也采用 AGPL-3.0，两者方向一致，因此：

- **自用、团队内部用、一次性服务** → 无额外义务；
- **对外分发（含打包成 EXE 发给外部人员）** → 只要按 AGPL-3.0 一并提供对应源码，即同时满足 PyMuPDF 与本项目的义务；
- 若你希望**闭源分发**，则必须另行购买 Artifex 的 PyMuPDF 商业授权，或把 PDF 渲染换成 pypdfium2（BSD/Apache）等非 copyleft 方案。

## 三、运行时与打包

| 组件 | 许可 | 说明 |
|---|---|---|
| Python 3.14 | PSF License 2.0 | 解释器，已打包进 EXE |
| Tcl/Tk | BSD 类许可 | 图形界面 |
| PyInstaller | GPL-2.0 **含例外条款** | 打包工具；其例外明确：用它打包的产物不受 GPL 约束 |

## 四、本软件自身

青莲 · 水印工具箱 v2.0 整体以 **AGPL-3.0** 发布，全文见根目录 `LICENSE`（发送包内为 `licenses\LICENSE-QingLian.txt`）。
PDF 字符水印、PDF 图案水印、PDF 下载站为原创实现；图片盲水印模块调用上述上游库的算法能力，未复制其源码。

再分发时请保留：`LICENSE`（AGPL-3.0 全文）、`NOTICE`（上游 MIT 声明）、本文件。

版权人持有原创部分的全部版权，因此可就闭源商用单独授权（双许可），不受 AGPL 影响。

---

最后更新：2026-12-06