#!/usr/bin/env bash
# 服务器一键准备脚本（可选，手动做也行）
# 作用：建数据目录、装水印引擎的独立 Python 环境、跑自检
# 用法：在站点目录里执行  bash 服务器一键准备.sh
# 需要 root 权限（要改目录属主）

set -u

SITE_DIR="$(cd "$(dirname "$0")" && pwd)"
APP_DIR="/www/app/pdfwm"
DATA_DIR="/www/pdfsite_data"
WEB_USER="www"

echo "站点目录：$SITE_DIR"

# ---------- 0. 权限 ----------
if [ "$(id -u)" -ne 0 ]; then
    echo "[警告] 不是 root，后面改目录属主可能失败。建议用 root 或 sudo bash 执行。"
fi

# ---------- 1. Python ----------
PY="$(command -v python3 || true)"
if [ -z "$PY" ]; then
    echo "[失败] 找不到 python3，请先在宝塔软件商店装 Python 3.9+"
    exit 1
fi
VER="$("$PY" -c 'import sys;print("%d.%d" % sys.version_info[:2])')"
echo "Python：$PY（$VER）"
"$PY" - <<'EOF' || { echo "[失败] Python 版本低于 3.9"; exit 1; }
import sys
sys.exit(0 if sys.version_info[:2] >= (3, 9) else 1)
EOF

# ---------- 2. 引擎目录 ----------
mkdir -p "$APP_DIR"
if [ -f "$SITE_DIR/engine/wmcode.py" ]; then
    cp -f "$SITE_DIR/engine/wmcode.py" "$APP_DIR/wmcode.py"
    cp -f "$SITE_DIR/engine/requirements.txt" "$APP_DIR/requirements.txt" 2>/dev/null || true
    echo "已复制水印引擎到 $APP_DIR"
else
    echo "[警告] 站点里没找到 engine/wmcode.py，跳过复制"
fi

# ---------- 3. 独立 Python 环境 ----------
if [ -x "$APP_DIR/.venv/bin/python" ]; then
    echo "已有 .venv，跳过创建"
else
    "$PY" -m venv "$APP_DIR/.venv" || { echo "[失败] 建 venv 失败，先装 python3-venv"; exit 1; }
fi

"$APP_DIR/.venv/bin/pip" install --upgrade pip -q
if ! "$APP_DIR/.venv/bin/pip" install -r "$APP_DIR/requirements.txt" -i https://pypi.tuna.tsinghua.edu.cn/simple; then
    echo "[失败] 依赖安装失败，检查网络或换镜像源"
    exit 1
fi

# ---------- 4. 自检 ----------
echo "--- 引擎自检 ---"
if ! "$APP_DIR/.venv/bin/python" "$APP_DIR/wmcode.py" new; then
    echo "[失败] 引擎跑不起来"
    exit 1
fi

# ---------- 5. 数据目录 ----------
mkdir -p "$DATA_DIR/pdfs" "$DATA_DIR/tmp" "$DATA_DIR/logs"
if [ "$(id -u)" -eq 0 ]; then
    chown -R "$WEB_USER":"$WEB_USER" "$DATA_DIR"
fi
chmod -R 755 "$DATA_DIR"
echo "数据目录：$DATA_DIR"

# ---------- 6. 打印下一步 ----------
cat <<EOF

============================ 准备好了 ============================
把下面这段填进站点目录的 config.local.php：

<?php
return [
    'db' => [
        'driver' => 'mysql', 'host' => '127.0.0.1', 'port' => 3306,
        'name' => 'pdf_site', 'user' => 'pdf_user', 'pass' => '宝塔里的密码',
    ],
    'storage_root' => '$DATA_DIR',
    'watermark' => [
        'python' => '$APP_DIR/.venv/bin/python',
        'script' => '$APP_DIR/wmcode.py',
    ],
    'serve_mode' => 'xaccel',
];

还差三件事：
1. 宝塔 PHP 设置里放开 exec、proc_open，时区改 Asia/Shanghai
2. Nginx 配置里加 /__dl_tmp/ 那段（见 nginx-配置片段.conf）
3. 浏览器打开站点，第一个注册的账号就是管理员
=================================================================
EOF
