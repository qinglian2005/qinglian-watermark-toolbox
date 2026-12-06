# 青莲 · 水印工具箱

一个桌面工具，把三套水印能力收进同一个窗口：**图片盲水印**、**PDF 字符水印**、**PDF 图案水印**。另附一套 PHP 资料下载站与一个纯前端演示站。

> ⚠️ **本项目是开源项目的修改版，不是原作者发布的官方版本。**
> 图片盲水印模块基于 [blind_watermark 0.4.4](https://github.com/guofei9987/blind_watermark)（作者 guofei9987 及贡献者，MIT，Copyright (c) 2019）二次开发，通过 pip 依赖调用其算法，未复制其源码。上游归属与许可全文见 [NOTICE](NOTICE)。

## 三个模块分别解决什么

| 模块 | 解决什么 | 关键取舍 |
|---|---|---|
| 图片盲水印 | 图片外发后被转存/压缩/裁剪，仍能读回文字或 logo | 不用原图即可提取；带 12 项攻击矩阵测试 |
| PDF 字符水印 | 每个用户一串固定码（`DB` + 10 位），拿到外传文件 1 秒查出是谁 | 反查毫秒级、100% 精确；但码在文本层，可被专业工具删除 |
| PDF 图案水印 | uid 直接派生图案/角度/偏移，反查靠像素比对 | 抗剥离更强，不需要码表；但反查慢（3000 uid 约 8~9 秒） |

两套 PDF 水印**可以同时打在同一份文件上**：字符版负责快准，图案版负责难剥离。

## 界面

左侧四组共 13 个页面，按模块分组。

![总览与路径](docs/screenshots/shot_about.png)

| 图片盲水印 · 批量 | PDF 字符水印 · 打码 | PDF 图案水印 · 反查 |
|---|---|---|
| ![](docs/screenshots/shot_img_batch.png) | ![](docs/screenshots/shot_char_mark.png) | ![](docs/screenshots/shot_pattern_find.png) |

还有码表管理、截图取证、反查溯源、暴力测试 / 核验、批量核验记录、自检示例等页面，全部截图见 [`docs/screenshots/`](docs/screenshots/)。

## 快速开始（源码运行）

```bash
git clone https://github.com/<你的用户名>/qinglian-watermark-toolbox.git
cd qinglian-watermark-toolbox
pip install -r requirements.txt
python app/main.py
```

自检（生成示例 PDF、三个 uid 打码读回、图案反查、图片文字提取）：

```bash
python app/main.py --selftest
# 结果写入 output/selftest_result.txt，末行 PASS 即通过
```

### 依赖

见 [`requirements.txt`](requirements.txt)。其中 **PyMuPDF 是 AGPL-3.0**，详见下面的「许可」一节。

## 目录结构

```
app/
  main.py              统一入口：侧栏导航 + 页面调度 + 自检
  theme.py             配色、字体、导航控件
  ui_image.py          图片盲水印（五个页面）
  ui_pdfchar.py        PDF 字符水印（五个页面，含码表导入导出）
  ui_pdfpattern.py     PDF 图案水印（两个页面）
  assets/              图标、许可文件、图案模板
  core/
    wmcode.py          字符水印：生成码 / 打码 / 读码 / 码表
    snapshot.py        截图取证：增强 + 切片
    pattern_embed.py   图案水印：uid → 图案/角度/偏移
    pattern_identify.py 图案反查：像素比对
    demo_make_pdf.py   生成三页中文示例
    app_paths.py       便携路径约定（源码 / 打包两种形态）
docs/                  各模块详细说明 + 界面截图
web/pdf-site/          PHP 资料下载站（需自备 PHP 8.1+ 与 MySQL）
web/demo-site/         纯前端演示站，双击 index.html 即可
使用说明.md             速查
使用手册-详细版.md       逐页操作、参数含义、故障对照
```

## 数据与隐私

- `data/codes.csv` 记录 `uid, code, created_at`，是「谁下载了什么」的身份表。**已在 `.gitignore` 中排除，永远不要提交。**
- 图片模块的历史记录写在 `~/.qinglian_wm/history.json`（本机，最多 500 条）。
- 本程序不联网、不上传任何文件。

## 许可

本项目整体以 **AGPL-3.0** 发布，全文见 [LICENSE](LICENSE)。再分发时请保留三个文件：

- `LICENSE` —— 本项目许可（AGPL-3.0 全文）
- `NOTICE` —— 上游 blind_watermark 的归属与 MIT 声明全文
- `THIRD-PARTY.md` —— 全部第三方组件清单

### 为什么可以改成 AGPL-3.0

图片盲水印的上游 blind_watermark 是 MIT。MIT 明确授予 sublicense 权利，并且与 AGPL-3.0 兼容，所以「在保留其版权与许可声明的前提下，整体采用更强许可」是合规的。本项目更进一步——它是通过 pip 依赖调用上游库，并未复制其源码，属于独立程序使用第三方库，自身许可的选择空间本来就不受限制。

唯一不可省略的义务是：**保留 `@guofei9987` 的版权行与 MIT 全文**，且不能把上游工作说成自己的原创。

### AGPL-3.0 对你意味着什么

| 场景 | 义务 |
|---|---|
| 自己用、团队内部用、源码运行 | 无 |
| 打包 EXE 发给朋友/客户使用 | 分发行为，需提供对应源码（附上仓库地址即可满足） |
| 部署成网络服务给他人用 | 同样需公开对应源码（这是 AGPL 比 GPL 多出的一条） |
| 想闭源商业分发 | 不允许。需向版权人另行取得商业授权（见下） |

### 双许可

本项目原创部分（PDF 字符水印、PDF 图案水印、下载站、界面与文档）的版权全部在作者手上，因此除 AGPL-3.0 外，可另行提供**闭源商业授权**，两者并行不冲突。有闭源需求请联系作者。

### 关于 PyMuPDF

PDF 渲染使用 **PyMuPDF（AGPL-3.0）**。本项目自身已是 AGPL-3.0，两者方向一致：

- 自用 / 内部 / 一次性服务 → 无额外义务；
- 对外分发 → 按 AGPL 随源码提供，已同时满足 PyMuPDF 与本项目的义务；
- 若要闭源分发 → 必须购买 Artifex 商业授权，或把渲染换成 pypdfium2（BSD/Apache）。

## 使用边界

这些手段是「威慑 + 抓住大意的人」，不是绝对防得住：

- 字符水印在文本层，全选删除文字对象、转图片重做 PDF 后会失效；截图/打印后机读失效，只能人眼在增强图里找码。
- 图案水印藏在图形层，怕强压缩、重排、扫描。
- 重要文件建议两套一起打，并保留下载日志。

请仅对**你拥有版权或已获授权**的文件使用本工具。代码以 MIT 提供，不限制用途，但作者不承担由使用者行为引起的任何责任。

## 致谢

- [guofei9987/blind_watermark](https://github.com/guofei9987/blind_watermark) —— 图片盲水印核心算法（MIT）
- pypdf、reportlab、PyMuPDF、OpenCV、NumPy、PyWavelets、Pillow —— 各自的维护者