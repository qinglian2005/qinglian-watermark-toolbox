> 本文档已并入「青莲水印工具箱 v2.0」。对应位置：web\PDF下载站-PHP源码（本地运行）、web\PDF下载站-服务器部署包（上线用）。
> 文中出现的旧目录名（如 pdf-watermark-tool）均指整合前的原始工程，现已归档到 _archive\。

---

# PDF 资料下载站（PHP 版）· 部署说明

一套能直接跑的完整站点：注册登录、每周下载次数限制、下载时自动打该用户的暗水印、外传文件可反查、带管理后台。

代码在 `E:\Dou-Bao\PDF下载站-PHP版`，和你本地那两套水印组件完全独立，**没有改动它们任何一个文件**（只复制了一份 `wmcode.py` 到 `engine/`）。

---

## 零、除了这个包，还需要准备什么

**需要买 / 申请的（共 3 样）**

| 东西 | 为什么必须 | 大概花费 |
|---|---|---|
| 阿里云轻量应用服务器 2核4G | 放站点 | 188~379 元/年 |
| 域名 | 用户访问入口 | 几十元/年 |
| ICP 备案 | 国内服务器上开网站，法律要求 | 免费，7~20 个工作日 |

**服务器上要装的（都在宝塔里点几下，不要钱）**

| 组件 | 版本 | 怎么装 |
|---|---|---|
| 宝塔面板 | 最新免费版 | 官方脚本安装 |
| Nginx | 1.24 | 软件商店 |
| MySQL | 8.0 | 软件商店 |
| PHP | 8.1~8.3 | 软件商店 |
| Python | 3.9+ | 软件商店「Python 项目管理器」或系统自带 |

**不用装、不用买的**

| 东西 | 说明 |
|---|---|
| Composer / Node.js / npm | 这个项目一个第三方 PHP 库都没用，纯原生 PHP |
| 短信服务 / 邮件服务 | 现在注册是「填邮箱+密码」，不发验证码 |
| 独立数据库（RDS） | 用同一台服务器上的 MySQL，0 成本 |
| CDN / 对象存储 | 下载量不大时不需要；备份要异地再考虑 OSS |
| 额外 Python 依赖 | 只有 4 个包（pypdf / reportlab / pymupdf / pillow），脚本会自动装 |

包内已经带了三样能省事的东西：

- `config.local.example.php` —— 服务器配置模板，复制改名后填密码
- `nginx-配置片段.conf` —— 三段 Nginx 配置，直接粘
- `服务器一键准备.sh` —— 自动建目录、装 Python 环境、跑自检（可选，不想用就照第三节手做）

---

## 一、目录结构

```
PDF下载站-PHP版/
├─ index.php              唯一入口，所有页面都走 ?r=xxx
├─ config.php             配置（数据库、存储、水印参数）
├─ config.local.php       服务器私人配置（可选，覆盖 config.php）
├─ lib/                   核心代码
│   ├─ util.php           配置、路径、CSRF、周次、日志
│   ├─ db.php             数据库连接 + 自动建表
│   ├─ schema.php         建表语句（MySQL / SQLite 两套）
│   ├─ auth.php           注册、登录、权限、失败锁定
│   ├─ watermark.php      调 Python 打码 / 读码
│   └─ view.php           模板渲染、配额查询
├─ views/                 页面模板
├─ assets/style.css       样式
├─ engine/                水印引擎（wmcode.py 的副本）
├─ runtime/php/           便携版 PHP 8.3（只用于本地测试，不上传服务器）
├─ 本地运行.bat           双击本地开站
├─ 清空本地数据.bat       双击清掉本地测试数据
└─ schema_mysql.sql       服务器手工建表用（一般用不到，程序会自动建）
```

数据全部放在**站点目录之外**：`E:\Dou-Bao\pdfsite_data`（本地）/ `/www/pdfsite_data`（服务器）。

---

## 二、先在本地跑通（不用装任何东西）

1. 双击 **`本地运行.bat`**
2. 浏览器自动打开 `http://127.0.0.1:8080/index.php`
3. 点「注册」，用任意邮箱（不用真邮箱，不会发信）+ 8 位以上密码注册
   **第一个注册的账号自动成为管理员**
4. 进「管理后台 → 资料管理」，上传一份 PDF
5. 回「资料库」，点下载 —— 下下来的文件已经带你账号的码
6. 再下两次，第三次会被拦：「本周下载次数已用完」
7. 进「管理后台 → 水印反查」，把刚下载的文件传上去 —— 直接显示归属账号

本地实测结果（这份代码已经跑过）：

```
注册            → 管理员权限生效 ✅
上传 PDF        → 原件入库 ✅
第 1 次下载     → 200，24451 字节，文件内含 132 处码 ✅
第 2 次下载     → 200，放行 ✅
第 3 次下载     → 429，被拦 ✅
反查下载的文件  → 归属账号 admin@test.com ✅
文件里的码      → DBMLQD9EX8TQ，与库里 users.wm_code 一致 ✅
下载记录        → 2 条，week_key 2026-W49 ✅
```

> 反查结果里 `"uid": null` 是正常的：`uid` 那个字段是查本地 `codes.csv` 用的，服务器上以数据库为准，页面上显示的是「归属账号」。

---

## 三、服务器怎么准备

| 项目 | 要求 |
|---|---|
| 服务器 | 阿里云轻量应用服务器 2核4G / 系统 Ubuntu 22.04 或 CentOS 7+ |
| 面板 | 宝塔面板（免费版够） |
| 软件 | Nginx、PHP 8.1~8.3、MySQL 8.0、Python 3.9+ |
| 磁盘 | 20G 起（按资料体积算） |
| 域名 | 国内地域必须 ICP 备案后才能对外访问 |

### 3.1 宝塔里装软件

1. 宝塔「软件商店」→ 安装 **Nginx 1.24**、**MySQL 8.0**、**PHP 8.2**
2. 同一个商店里搜 **Python 项目管理器**（或直接用系统 Python + venv，见 3.4）

### 3.2 建站 + 建库

1. 「网站」→ 添加站点：域名填你的域名，PHP 版本选 8.2，**不要**勾选自动建库以外的选项
2. 添加后点「设置」→「数据库」→ 新建数据库：
   - 库名 `pdf_site`
   - 用户名 `pdf_user`（不要用 root）
   - 密码随机生成后**记下来**
   - 访问权限「本地服务器」
   - 字符集 `utf8mb4`

### 3.3 上传代码

把整个 `PDF下载站-PHP版` 目录（**不要带 `runtime/` 和你本地的测试数据**）上传到：

```
/www/wwwroot/你的域名/
```

上传后目录里应该直接能看到 `index.php`。

### 3.4 装水印引擎（关键）

```bash
# 1) 建目录
mkdir -p /www/app/pdfwm
# 2) 把项目里的 engine/ 拷过去
cp /www/wwwroot/你的域名/engine/* /www/app/pdfwm/
# 3) 建独立 Python 环境
cd /www/app/pdfwm
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
# 4) 自检
.venv/bin/python wmcode.py new
```

记下解释器绝对路径：`/www/app/pdfwm/.venv/bin/python`

> 与网站代码分开放，是为了以后换皮肤、重装站点都不影响水印功能。

### 3.5 建数据目录

```bash
mkdir -p /www/pdfsite_data/{pdfs,tmp,logs}
chown -R www:www /www/pdfsite_data
chmod -R 755 /www/pdfsite_data
```

### 3.6 写 config.local.php

在站点目录新建 `config.local.php`：

```php
<?php
return [
    'db' => [
        'driver' => 'mysql',
        'host'   => '127.0.0.1',
        'port'   => 3306,
        'name'   => 'pdf_site',
        'user'   => 'pdf_user',
        'pass'   => '宝塔里那个随机密码',
        'charset'=> 'utf8mb4',
    ],
    'storage_root' => '/www/pdfsite_data',
    'watermark' => [
        'python' => '/www/app/pdfwm/.venv/bin/python',
        'script' => '/www/app/pdfwm/wmcode.py',
        'alpha'  => 0.06,
    ],
    'serve_mode' => 'xaccel',
];
```

这个文件不要提交到任何仓库（里面有密码）。

### 3.7 第一次打开

浏览器访问 `https://你的域名/index.php`：

- 程序会自动建表（不用手动导入 SQL）
- 点注册，**第一个注册的账号自动是管理员**
- 立刻用这个账号进「管理后台 → 资料管理」上传第一份 PDF

---

## 四、Nginx 必须加的三段

宝塔「网站 → 设置 → 配置文件」，在 `server { }` 里加：

```nginx
# 1) 下载临时目录：只允许 PHP 内部跳转，外部访问一律 403
location /__dl_tmp/ {
    internal;
    alias /www/pdfsite_data/tmp/;
}

# 2) 上传/下载大小上限（要和 PHP 的 upload_max_filesize 对齐）
client_max_body_size 64m;

# 3) 打码要调 Python，别让 Nginx 等太短
fastcgi_read_timeout 120s;
```

保存后「重载配置」。

> 少了第 1 段，下载会变成 404；`internal` 保证别人猜不到临时文件地址。

---

## 五、PHP 设置（宝塔 → 软件商店 → PHP 8.2 → 设置）

| 项目 | 改成 |
|---|---|
| 禁用函数 | 删掉 `exec`、`proc_open`、`shell_exec`（否则打不了码） |
| `upload_max_filesize` | `64M` |
| `post_max_size` | `66M` |
| `max_execution_time` | `120` |
| `max_input_time` | `120` |
| 时区 | `Asia/Shanghai`（**必须**，否则“每周两次”的周界会错一天） |

改完重启 PHP。

---

## 六、计划任务（宝塔 → 计划任务）

| 任务 | 类型 | 周期 | 命令 |
|---|---|---|---|
| 清临时文件 | Shell 脚本 | 每 10 分钟 | `find /www/pdfsite_data/tmp -type f -mmin +120 -delete` |
| 备份数据库 | Shell 脚本 | 每天 03:00 | `mysqldump -updf_user -p'密码' pdf_site \| gzip > /www/backup/pdf_site_$(date +\%F).sql.gz` |

`/www/backup` 记得先 `mkdir -p` + `chown www:www`。

---

## 七、日常怎么用

**你只需要做一件事：上传资料。** 其余全自动。

| 动作 | 位置 | 说明 |
|---|---|---|
| 上传资料 | 后台 → 资料管理 | 上传即上架，用户立刻能看见 |
| 下架 / 删除 | 后台 → 资料管理 | 删除会连原件一起删 |
| 改某人配额 | 后台 → 用户管理 | 默认每周 2 次，可单独调 |
| 停用账号 | 后台 → 用户管理 | 停用后无法登录、无法下载 |
| 重置水印码 | 后台 → 用户管理 | 码泄露时用；旧文件仍指向旧码 |
| 查谁外传了 | 后台 → 水印反查 | 上传外传文件，直接出账号 |

用户注册时码就自动生成并写进 `users.wm_code`，**不需要你手动加任何东西**；即使某条记录码为空，下载时也会自动补生成。

---

## 八、反查能力边界（重要）

| 情况 | 能不能查 |
|---|---|
| 原始 PDF、另存为、合并、拆页 | ✅ 能，反查层是文本，跟着页面走 |
| 用编辑器删掉可见水印字 | ✅ 还有隐形层（每页 8 处×2 遍） |
| 全选删除所有文字对象 | ❌ 两层一起没 |
| 截图 / 拍照 / 打印 | ⚠️ 文本层丢失，只能靠可见层的人眼痕迹 |

截图取证：把图片丢给字符水印版里的 `snapshot.py`（去色 + 中值滤波 + 拉对比度 + 切块），或直接用肉眼在增强图里找 `DB` 开头的字符串。

---

## 九、常见报错对照表

| 现象 | 原因 | 解决 |
|---|---|---|
| 点下载后 404 / 空白 | Nginx 没配 `/__dl_tmp/` | 见第四节第 1 段 |
| 上传提示「文件没上传成功」 | 超过 PHP 上限 | 改 `upload_max_filesize`、`post_max_size`、`client_max_body_size` |
| 下载页提示「打码失败」 | `exec` 被禁 / Python 路径错 | 删禁用函数；`config.local.php` 里 `watermark.python` 填绝对路径 |
| 提示「页面过期了」 | 会话过期或 CSRF 失效 | 刷新页面重试 |
| 提示「本周下载次数已用完」 | 正常配额限制 | 后台改配额，或等周一零点 |
| 500 错误 | 看日志：`/www/wwwlogs/php-error.log` | 按日志提示处理 |
| 中文文件名乱码 | 极少见 | 程序按文件名另存，不影响使用 |

---

## 十、备份与恢复

```bash
# 备份
mysqldump -updf_user -p pdf_site | gzip > /www/backup/pdf_site_$(date +%F).sql.gz
tar czf /www/backup/pdfs_$(date +%F).tar.gz /www/pdfsite_data/pdfs

# 恢复
gunzip -c /www/backup/pdf_site_2026-12-01.sql.gz | mysql -updf_user -p pdf_site
tar xzf /www/backup/pdfs_2026-12-01.tar.gz -C /
```

建议每周把 `/www/backup` 同步一份到阿里云 OSS（宝塔有计划任务插件可挂）。

---

## 十一、上线前检查清单

- [ ] 域名已备案，HTTPS 证书已配
- [ ] `config.local.php` 里数据库密码正确，且该文件不在公开目录被读到（PHP 文件本身不输出内容，安全）
- [ ] Nginx `/__dl_tmp/` 段已加，下载能正常触发
- [ ] PHP `exec` 未被禁用，后台下载一份测试文件成功
- [ ] 下载三份，第三份被拦
- [ ] 反查刚下载的文件，能查出自己
- [ ] 计划任务：清临时文件、备份数据库都跑起来了
- [ ] 第一个注册的账号是自己（管理员），然后把注册入口按需开放
- [ ] 资料版权确认：只上传你有权分发的文件
