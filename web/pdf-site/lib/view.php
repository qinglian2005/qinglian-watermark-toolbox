<?php
/**
 * 视图渲染 + 配额查询
 */

function view(string $tpl, array $data = []): void
{
    extract($data, EXTR_SKIP);
    $__tpl = dirname(__DIR__) . '/views/' . $tpl . '.php';
    if (!is_file($__tpl)) {
        http_response_code(500);
        exit('缺少模板：' . e($tpl));
    }
    ob_start();
    include $__tpl;
    $content = ob_get_clean();
    include dirname(__DIR__) . '/views/layout.php';
}

function downloads_this_week(int $userId, ?string $wk = null): int
{
    $st = db()->prepare('SELECT COUNT(*) c FROM downloads WHERE user_id = ? AND week_key = ?');
    $st->execute([$userId, $wk ?: week_key()]);
    return (int)($st->fetch()['c'] ?? 0);
}

function quota_left(array $user): int
{
    return max(0, (int)$user['weekly_quota'] - downloads_this_week((int)$user['id']));
}

/** 把字节数变成人看的大小 */
function human_size(int $bytes): string
{
    if ($bytes >= 1048576) {
        return round($bytes / 1048576, 1) . ' MB';
    }
    if ($bytes >= 1024) {
        return round($bytes / 1024) . ' KB';
    }
    return $bytes . ' B';
}
