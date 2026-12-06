> 本文档已并入「青莲水印工具箱 v2.0」。对应位置：app\ui_pdfchar.py、app\core\wmcode.py、app\core\snapshot.py。
> 文中出现的旧目录名（如 pdf-watermark-tool）均指整合前的原始工程，现已归档到 _archive\。

---

# 青莲 · PDF 字符水印工具 v1.0

每个用户分配一串**固定随机码**（如 `DB7K2QX9M3PY`），下载时写进 PDF；反查时直接把码读出来 → 立刻知道是谁。不用角度、不用偏移、不做图像比对，毫秒级、100% 精确。

提供双击即用的 Windows 图形界面 EXE，也保留命令行源码。

---

## 一、快速开始（免安装）

1. 把 `PDFWatermark.exe` 放到任意文件夹（建议单独建一个文件夹）。
2. 双击运行，无需安装 Python 或任何依赖。
3. 首次运行会在 EXE 同级自动生成：
   - `data\codes.csv`：本地码表（uid ↔ 码），属敏感数据，请勿公开。
   - `output\`：取证增强图、示例 PDF 等产物。

> 便携约定：码表和产物始终放在 EXE 旁边；拷贝 EXE 时连同 `data` 文件夹一起带走，换电脑不丢码。

---

## 二、界面功能

### 1. 打码入水印
- **选择 PDF**：浏览要打码的源文件。
- **身份方式**
  - 按用户 `uid`：没码就自动分配一串并记入码表，同一个 uid 每次复用同一串码。
  - 直接指定码：手动填一串 `DB` 开头的码。
- **写入层级**
  - 两层都写（推荐）：隐形反查层 + 可见防截图层。
  - 仅隐形反查层：`alpha=0` + 不可见文字模式，肉眼完全看不出变化，反查靠这一层。
  - 仅可见防截图层：满页平铺淡字，被截图、拍照、打印后还能认出来。
- **可见浓度**：`0.02` 极隐蔽但截图后读不出；`0.06` 淡而不碍读（默认）；`0.08` 更抗截图但正文观感受影响。仅隐形层时此项禁用。
- **输出文件**：留空则存到源文件旁边，自动按层级命名 `原名_已加水印_uid1024.pdf` / `_隐形层_` / `_可见层_`。
- 打完会自动反查一遍，直接在结果框给出码、归属 uid、命中次数与页码。

### 2. 反查溯源
选择一份外传的 PDF，直接读出：
- `code`：文件里命中最多的那串码；
- `uid`：在本地码表里对应的用户（码表未登记会提示）；
- 来源：正文文本层 / PDF 元数据；
- 出现次数、命中页码——次数越多、页码越全，对方越难删干净。

读不出码，说明文件没打过码，或码已被彻底清除。

### 3. 截图取证
对截图（JPG/PNG）或 PDF 做去色 → 中值去噪 → 1% 截断自动对比度 → 放大 2 倍切四块，输出到 `output\`：
- `原名_增强.png`：增强后的整图；
- `原名_切片1~4.png`：放大切片，方便逐块找码。

码形如 `DB` + 10 位大写字母数字（去掉了易混的 0/O/1/I），倾斜约 30° 满页重复；任意一处能看清即为该串码。

### 4. 码表管理
- 查看本地 `uid / 码 / 分配时间`；
- 生成新码（仅展示，不入表）；
- 为指定 uid 分配码（已存在则复用）；
- 一键打开 `data` 目录。

### 5. 自检 / 示例
- 生成一份 3 页中文示例 PDF；
- 跑「三 uid 打码 → 读回比对 → 干净文件正确拒绝」自检，结果显示在页签内。

---

## 三、命令行（源码态可用）

```bash
# 生成一个新码
python wmcode.py new

# 按 uid 打码（没码自动分配并写入 codes.csv）
python wmcode.py mark --src "input.pdf" --out "out.pdf" --uid 1024

# 调整可见浓度（默认 0.06）
python wmcode.py mark --src "input.pdf" --out "out.pdf" --uid 1024 --alpha 0.08

# 直接指定码
python wmcode.py mark --src "input.pdf" --out "out.pdf" --code DB7K2QX9M3PY

# 选层：both / hidden / visible
python wmcode.py mark --src "input.pdf" --out "out.pdf" --uid 1024 --layer hidden

# 反查
python wmcode.py find --file "out.pdf"

# 查看本地码表
python wmcode.py list

# 截图取证
python snapshot.py --file "截图.jpg"
python snapshot.py --file "某个.pdf" --dpi 200
```

反查输出示例：

```json
{
  "ok": true,
  "code": "DB9XFYM4RLFE",
  "from": "text",
  "occurrences": 108,
  "pages": [1, 2, 3],
  "uid": 2001
}
```

---

## 四、源码运行

```bash
python -m venv .venv
# Windows: .venv\Scripts\activate
pip install -r requirements.txt
python pdfwm_gui.py
```

### 重新打包 EXE

```bash
pip install pyinstaller
pyinstaller --noconfirm --windowed --onefile --name PDFWatermark ^
  --icon assets\qinglian.ico --add-data "assets;assets" ^
  --hidden-import pymupdf --hidden-import fitz ^
  --collect-submodules reportlab --collect-submodules pypdf ^
  pdfwm_gui.py
```

打包产物在 `dist\PDFWatermark.exe`。

### 打包后自检

```bash
PDFWatermark.exe --selftest
```

结果写入 `output\selftest_result.txt`，退出码 0 = 全部通过。

---

## 五、目录结构

```
pdfwm_gui.py        图形界面入口（五个页签）
wmcode.py           核心：生成码 / 打码 / 读码 / 码表存取
snapshot.py         截图取证：增强 + 切片
render_check.py     把打码 PDF 渲染成正常/增强预览图
verify_code.py      命令行自检（三用户打码读回 + 干净文件拒绝）
demo_make_pdf.py    生成 3 页中文示例 PDF
cleanup_tmp.py      清理临时下载目录（服务器场景用）
requirements.txt    运行依赖
assets/             图标素材
data/               运行时生成：本地码表 codes.csv（敏感）
output/             运行时生成：取证图、示例 PDF、自检产物
```

---

## 六、边界（务必知道）

1. **码可被专业工具删掉**：文本层能被 PDF 编辑器选中删除、也能用白块盖住。它是「威慑 + 抓大意的人」，不是「防得住专业对抗」。
2. **重做 PDF 就失效**：打印成 PDF、转图片再拼回 PDF，文本层全没了；截图、打印扫描同理，机器抽不出字符串，只能人眼在增强图里找。
3. **复制正文会带上码**：正文复制出来会夹杂 `DBxxxx`，这是特性——码跟着文字走，传得越远越容易暴露。
4. **线上 uid 只能从会话/JWT 取**：绝不能接受前端传 uid，否则用户能给自己打别人的码。
5. **码表就是身份表**：`data/codes.csv`（或线上库的 `users.wm_code`）按敏感数据对待，注意备份、勿公开。

---

## 七、依赖与许可

- 运行依赖：pypdf、reportlab、PyMuPDF、Pillow、NumPy，均为各自开源协议。
- 本工具界面与封装按现状提供，不作任何明示或默示担保；请仅用于你拥有版权或已获授权的文件之溯源与核验。
