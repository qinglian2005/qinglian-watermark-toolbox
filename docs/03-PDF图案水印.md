> 本文档已并入「青莲水印工具箱 v2.0」。对应位置：app\ui_pdfpattern.py、app\core\pattern_embed.py、app\core\pattern_identify.py、app\core\templates。
> 文中出现的旧目录名（如 pdf-watermark-tool）均指整合前的原始工程，现已归档到 _archive\。

---

# PDF 下载暗水印组件 v1.0（部署版）

给"用户下载 PDF 时自动打暗水印"用的生产版本。核心是：**每份下载文件都带一个与用户身份绑定的暗纹，肉眼看不见，但拿文件就能反推出是谁下载的，不需要查数据库。**

已在 Windows + Python 3.13 实测通过（`python verify_watermark.py` 全绿）：

| 测试 | 结果 |
|---|---|
| uid 1024 | 反查命中，得分 0.744（第二名 0.534） |
| uid 777 | 反查命中，得分 0.797（第二名 0.618） |
| uid 2001（对角线图案） | 反查命中，得分 0.728（第二名 0.532） |
| uid 37 | 反查命中，得分 0.804（第二名 0.623） |
| uid 1020（同心圆图案） | 反查命中，得分 0.708（第二名 0.402） |
| 未加水印的文件 | 正确判定"没有水印" |
| 3 页 PDF 打水印耗时 | 0.44 秒（含 Python 启动） |
| 反查一次（搜到 3000 号用户） | 约 8~9 秒 |
| 体积变化 | 4.3KB → 28.6KB（每页约 +8KB） |

## 一、原理（一句话）

```
uid → 模板编号(uid%5) / 旋转角((uid*37)%101) / 偏移((uid*13)%40, (uid*29)%40)
```

三个量全部由 uid **确定性算出**，所以是**可逆的**：拿到文件测出这三个量，反推就是那个 uid。

- 唯一性：101 × 40 = 4040 种角度偏移组合，× 5 套图案 = **20200 种指纹**
- 站点用户数 < 4040 时，每个用户的文件组合唯一
- 超过 4040 会出现周期性重复，需要增加维度（见第五节）

## 二、目录

```
pdf-watermark-v1.0/
├── watermark.py            打水印（命令行 + 可当库调用）
├── identify.py             反查：PDF → 候选 uid
├── verify_watermark.py     自检脚本（安装完先跑这个）
├── cleanup_tmp.py          清理临时文件（挂定时任务）
├── make_templates.py       生成 5 套示例模板（上线前替换成自己的）
├── demo_make_pdf.py        造测试 PDF
├── render_check.py         渲染预览图，验证浓淡
├── requirements.txt        依赖
├── install.sh              一键装依赖 + 自检（Linux）
├── templates/              水印图案 wm_01~wm_05.png
├── sql/                    数据库改动
├── examples/               PHP / Node 接入示例
└── README.md
```

## 三、部署（两条路选一条）

### 3.0 先在本地跑一遍（不用买服务器）

Windows 上双击 **`本地实验.bat`**，它会自动完成这套流程：

1. 检查依赖（缺就自动装）
2. 生成一份 3 页中文测试 PDF
3. 给 `uid=1234` 打暗水印
4. 立刻反查这个文件，看能不能认出 1234
5. 生成两张对比图并打开：`预览_正常.png`（看不见）、`预览_增强.jpg`（浮现）

**环境要求：Python 3.10 或更高。** 已有 3.9 也没关系，脚本会自动挑 3.10+ 的解释器，并在目录里建一个独立的 `.venv`，跟你系统里的其他 Python 完全隔离，不会互相污染。

第一次运行会花 1~2 分钟装依赖，之后每次都是秒开。如果提示找不到 Python，去 <https://www.python.org/downloads/> 装最新版，安装第一页记得勾 **Add python.exe to PATH**。

实测输出：

```
[3/5] 打水印 → {"ok":true,"uid":1234,"watermark_id":5,"angle":-4.4,...}
[4/5] 反查   → uid:1234 得分 0.7291（第二 0.5215），confidence: high
```

**想试自己的 PDF**（注意前面要加 `.venv\Scripts\`，这样用的是装好依赖的那个 Python）：

```bash
.venv\Scripts\python.exe watermark.py --src "D:\你的文件.pdf" --out "output\测试.pdf" --uid 1234
.venv\Scripts\python.exe identify.py --file "output\测试.pdf" --max-uid 2000
```

本地实验最有用的一点：**你能亲眼确认"水印真的在文件里，但打开看不见"**。很多人第一次会以为失败，其实这是正常的。

### 3.1 部署（两条路选一条）

### 方式 A：宝塔面板（推荐）

1. **软件商店** 搜 **Python 项目管理器**（或 Python 3.10+），安装
2. 把整个目录上传到 `/www/app/pdfwm`
3. 终端里执行：

```bash
cd /www/app/pdfwm
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
mkdir -p /www/tmp_dl
.venv/bin/python verify_watermark.py      # 必须看到"全部通过"
```

4. **数据库**：按 `sql/add_watermark_column.sql` 给 `downloads` 表加一列

### 方式 B：命令行一键

```bash
bash install.sh
```

脚本会自动装系统依赖、建虚拟环境、装 Python 包、建临时目录，最后跑自检。

### 宝塔里必做的三件事

1. **计划任务 → 添加任务 → Shell 脚本**，每小时执行一次：
   ```
   /www/app/pdfwm/.venv/bin/python /www/app/pdfwm/cleanup_tmp.py /www/tmp_dl 2
   ```
2. **网站 → 配置文件**里加内部下载通道：
   ```nginx
   location /__dl_tmp/ {
       internal;                       # 只能由后端内部跳转，外部直接访问 404
       alias /www/tmp_dl/;
   }
   ```
3. **PHP/Node 环境**确认时区是 `Asia/Shanghai`（否则"每周配额"会算错）

## 四、接到你的下载接口

### 核心就一行命令

```bash
/www/app/pdfwm/.venv/bin/python /www/app/pdfwm/watermark.py \
    --src /www/pdf_store/abc123.pdf \
    --out /www/tmp_dl/u1024_abc123.pdf \
    --uid 1024
```

它输出一行 JSON：

```json
{"ok":true,"uid":1024,"watermark_id":5,"template":"wm_05.png",
 "angle":-3.7,"offset_x":32,"offset_y":16,"pages":3,"skipped_pages":0}
```

把 `watermark_id` 写进 `downloads` 表就完事。

### 完整流程（顺序别乱）

```
1. 校验登录（uid 从 session 取，绝不能用请求参数）
2. 事务里：锁用户行 → 统计本周已下载数 → 未超额则 INSERT 一条下载记录并占位
3. 调 watermark.py 生成临时文件（同时最多 3 个并发）
4. 解析 JSON，UPDATE 记录里的 watermark_id
5. X-Accel-Redirect 交给 Nginx 下发（不要用 PHP/Node 自己读文件流，会吃满内存）
6. 失败时 DELETE 那条记录，把配额还回去
```

完整代码见 `examples/php_download.php`、`examples/node_download.js`。

## 五、反查：拿到文件怎么知道是谁

```bash
/www/app/pdfwm/.venv/bin/python /www/app/pdfwm/identify.py \
    --file 别人发来的.pdf --max-uid 500
```

输出：

```json
{
  "ok": true,
  "detected": {"template": "wm_05.png", "template_id": 5, "template_score": 0.801,
               "angle_hint": -4.0, "searched": 273},
  "confidence": "high",
  "candidates": [
    {"uid": 1024, "score": 0.744, "template": "wm_05.png", "angle": -3.7, "offset_x": 32, "offset_y": 16},
    {"uid": 2064, "score": 0.534, ...},
    {"uid": 2984, "score": 0.286, ...}
  ]
}
```

**怎么读这份结果：**

- 看 `score`：第一名明显高于第二名（差 0.15 以上，`confidence: high`）→ 基本可以确定
- `confidence: low`：说明有"近似指纹"的文件（两个 uid 的图案几乎一样）。这时把候选列表拿出来，用**"谁在这周下过这个文件" + 下载时间**交叉确认
- `confidence: none` / `ok:false`：水印被压缩、裁剪或重排过，只剩部分信息

**为什么会"近似"？** 角度步进 0.1°、偏移 40 档，组合空间是 4040 种。两个 uid 相隔较近时（比如 1024 和 2064），角度只差 0.1°、偏移完全相同，图案肉眼看不出区别，分数会很接近。**这是设计的固有代价，不是 bug**——站点用户不到 4040 时不会撞车，超了就要靠下载时间辅助判断。

`--max-uid` 填你站点最大的用户 ID，范围越小越快（500 人约 3 秒，3000 人约 9 秒）。

**注意：** 反查要求文件是**原始 PDF**。截图后再拼回 PDF，角度和偏移就丢了，只能看出"用了哪套图案"，命中率会下降。

## 六、换成自己的图案 / 调浓淡

把你 PS 设计的图丢进 `templates/`，要求：

- **PNG-24 + Alpha 通道**（JPG 不行，白色底会糊一片）
- **220×220 的可平铺方形**
- 透明度在 PS 里就调好（程序原样画，不二次处理）
- 灰度/单色

浓淡在 `make_templates.py` 里改 `A`（像素 alpha，0~255）：

| A 值 | 效果 | 适合 |
|---|---|---|
| 3~5 | 肉眼几乎不可见（当前 5） | 抓内鬼 |
| 8~10 | 隐约可见 | 折中 |
| 14~20 | 明显浅灰花纹 | 威慑 |

改完重新跑 `python make_templates.py`。

**重要：** 换模板后，之前已经发出去的文件仍然能反查（因为模板编号只是 5 套之一，角度偏移没变），但如果新旧图案混放就会错乱。**换模板请整套替换，别混用。**

## 七、性能与并发

| 场景 | 耗时 |
|---|---|
| 3 页 PDF | 0.44 s |
| 20 页 PDF | 约 2~3 s |
| 100 页 PDF | 约 15~20 s |

建议：

- **并发上限 3 个**（示例代码里已经做了闸门），否则 2 核机器 CPU 会被打满，其它用户连页面都打不开
- **单文件限制 30MB / 100 页以内**（脚本内置 `MAX_PAGES=3000` 只是兜底，实际建议更严）
- 大文件可以考虑先用 `qpdf` 压缩再打水印

## 八、数据库改动

```sql
ALTER TABLE downloads ADD COLUMN watermark_id TINYINT UNSIGNED NOT NULL DEFAULT 0;
CREATE INDEX idx_wm_time ON downloads (watermark_id, created_at);
```

## 九、常见问题

| 现象 | 原因 / 解决 |
|---|---|
| `ok:false, error: 模板目录不存在` | 确认 `templates/` 和脚本在同一目录 |
| 输出 `ModuleNotFoundError: pypdf` | 用了系统 python 而不是 `.venv/bin/python` |
| 生成的文件是空白页 | 源 PDF 加密了，或页面 mediabox 异常；看 JSON 里 `skipped_pages` |
| 打出来一片糊、看不见正文 | 模板透明度做太高（超过 0.2），在 PS 里降下来 |
| 反查 `score` 全都很低（<0.2） | 文件被压缩/重排过，或站点做过模板替换 |
| 下载 413 错误 | Nginx `client_max_body_size` 没调（和本组件无关，是上传限制） |
| 中文文件名乱码 | `Content-Disposition` 要同时给 `filename` 和 `filename*=UTF-8''`，示例里已处理 |

## 十、必须记住的四条

1. **uid 只能从会话取**，绝不能从 URL 参数取——否则用户改个数字就能拿到别人的水印文件
2. **临时目录必须在网站根目录之外**，靠 `internal` 的 Nginx location 下发
3. **服务器时区必须是 Asia/Shanghai**，否则每周配额周界错位
4. **失败要退还配额**，否则用户点一次失败就白扣一次

## 十一、能力边界（实话）

- 这层图案是**画进页面的绘图指令**，专业 PDF 编辑器理论上能删掉。它防的是"随手转发"，不是"专业去水印"。
- 真正的抗删水印（像素域编码、抗打印）是另一套技术，成本高得多。
- 建议搭配**可见页脚水印**（`仅供 xxx 使用`）一起用：可见的负责威慑，暗的负责追查，双保险最划算。
