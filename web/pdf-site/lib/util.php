<?php
/**
 * 通用小工具：配置读取、路径、转义、CSRF、周次、跳转、日志
 */

function app_config(): array
{
    static $conf = null;
    if ($conf === null) {
        $conf = require dirname(__DIR__) . '/config.php';
        date_default_timezone_set($conf['timezone'] ?? 'Asia/Shanghai');
    }
    return $conf;
}

/** 支持点号取值：cfg('db.host') */
function cfg(string $key, $default = null)
{
    $node = app_config();
    foreach (explode('.', $key) as $seg) {
        if (!is_array($node) || !array_key_exists($seg, $node)) {
            return $default;
        }
        $node = $node[$seg];
    }
    return $node;
}

/** 存储根目录（不在网站目录下，保证外人下载不到） */
function storage_dir(string $sub = ''): string
{
    static $root = null;
    if ($root === null) {
        $root = cfg('storage_root');
        if (!$root) {
            $root = dirname(dirname(__DIR__)) . DIRECTORY_SEPARATOR . 'pdfsite_data';
        }
        $root = rtrim($root, "/\\");
    }
    $path = $sub === '' ? $root : $root . DIRECTORY_SEPARATOR . str_replace('/', DIRECTORY_SEPARATOR, $sub);
    return $path;
}

function ensure_dirs(): void
{
    foreach (['', 'pdfs', 'tmp', 'logs'] as $sub) {
        $p = storage_dir($sub);
        if (!is_dir($p)) {
            @mkdir($p, 0775, true);
        }
    }
}

function e($s): string
{
    return htmlspecialchars((string)$s, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');
}

function now(): string
{
    return date('Y-m-d H:i:s');
}

function client_ip(): string
{
    return $_SERVER['REMOTE_ADDR'] ?? '';
}

/** 当前自然周标识，形如 2026-W49（ISO 周，周一开始） */
function week_key(?string $time = null): string
{
    $ts = $time ? strtotime($time) : time();
    return date('o-\WW', $ts);
}

/** 这一周的起止日期，用于页面上提示 */
function week_range(): array
{
    $monday = strtotime('monday this week');
    $sunday = strtotime('sunday this week');
    return [date('m月d日', $monday), date('m月d日', $sunday)];
}

function csrf_token(): string
{
    if (empty($_SESSION['csrf'])) {
        $_SESSION['csrf'] = bin2hex(random_bytes(16));
    }
    return $_SESSION['csrf'];
}

function csrf_field(): string
{
    return '<input type="hidden" name="_csrf" value="' . e(csrf_token()) . '">';
}

function csrf_check(): void
{
    $t = $_POST['_csrf'] ?? '';
    if (!is_string($t) || !hash_equals(csrf_token(), $t)) {
        http_response_code(419);
        exit('页面过期了，请刷新后重试');
    }
}

function flash(string $msg, string $type = 'ok'): void
{
    $_SESSION['flash'][] = ['msg' => $msg, 'type' => $type];
}

function take_flashes(): array
{
    $f = $_SESSION['flash'] ?? [];
    unset($_SESSION['flash']);
    return $f;
}

function redirect(string $to): void
{
    header('Location: ' . $to);
    exit;
}

function url(string $route = 'home', array $q = []): string
{
    $q = array_merge(['r' => $route], $q);
    return 'index.php?' . http_build_query($q);
}

function audit(?int $userId, string $action, string $detail = ''): void
{
    try {
        $pdo = db();
        $st = $pdo->prepare('INSERT INTO audit_logs (user_id, action, detail, ip, created_at) VALUES (?,?,?,?,?)');
        $st->execute([$userId, $action, mb_substr($detail, 0, 480), client_ip(), now()]);
    } catch (Throwable $e) {
        // 日志失败不影响主流程
    }
}
