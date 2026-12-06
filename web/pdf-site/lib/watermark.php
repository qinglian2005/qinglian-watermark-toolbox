<?php
/**
 * 水印：生成码、给 PDF 打码、从 PDF 读码
 * 实际打码交给 Python 引擎（engine/wmcode.py），这里只负责调用
 */

const WM_CHARS = '23456789ABCDEFGHJKLMNPQRSTUVWXYZ';

/** 生成一串 12 位的用户码，如 DBEHSH4VPR6T */
function gen_wm_code(): string
{
    $s = 'DB';
    for ($i = 0; $i < 10; $i++) {
        $s .= WM_CHARS[random_int(0, strlen(WM_CHARS) - 1)];
    }
    return $s;
}

/**
 * 保证某个用户有码：没有就生成并写回数据库
 * 返回该用户的码
 */
function ensure_wm_code(PDO $pdo, array $user): string
{
    if (!empty($user['wm_code'])) {
        return $user['wm_code'];
    }
    for ($i = 0; $i < 5; $i++) {
        $code = gen_wm_code();
        try {
            $st = $pdo->prepare('UPDATE users SET wm_code = ?, updated_at = ? WHERE id = ?');
            $st->execute([$code, now(), (int)$user['id']]);
            return $code;
        } catch (Throwable $e) {
            // 撞了唯一索引，换一个再试
        }
    }
    throw new RuntimeException('水印码生成失败，请重试');
}

/** 找 Python 解释器 */
function python_bin(): string
{
    $p = cfg('watermark.python');
    if ($p && is_file($p)) {
        return $p;
    }
    if (PHP_OS_FAMILY === 'Windows') {
        $cands = [
            dirname(dirname(__DIR__)) . DIRECTORY_SEPARATOR . 'engine' . DIRECTORY_SEPARATOR . '.venv'
                . DIRECTORY_SEPARATOR . 'Scripts' . DIRECTORY_SEPARATOR . 'python.exe',
            'python',
        ];
    } else {
        $cands = [
            '/www/app/pdfwm/.venv/bin/python',
            '/www/wwwroot/pdfwm/.venv/bin/python',
            'python3',
        ];
    }
    foreach ($cands as $c) {
        if ($c === 'python' || $c === 'python3') {
            return $c;
        }
        if (is_file($c)) {
            return $c;
        }
    }
    return PHP_OS_FAMILY === 'Windows' ? 'python' : 'python3';
}

/** 找打码脚本 */
function wm_script(): string
{
    $s = cfg('watermark.script');
    if ($s && is_file($s)) {
        return $s;
    }
    return dirname(__DIR__) . DIRECTORY_SEPARATOR . 'engine' . DIRECTORY_SEPARATOR . 'wmcode.py';
}

function run_cmd(array $argv, int $timeout = 30): array
{
    $cmd = '';
    foreach ($argv as $a) {
        $cmd .= ($cmd === '' ? '' : ' ') . escapeshellarg($a);
    }
    $cmd .= ' 2>&1';

    $out = [];
    $rc = 0;
    // 用 exec 阻塞等待，拿到返回码和输出；文件级超时由 python 侧保证
    @exec($cmd, $out, $rc);
    return [$rc, implode("\n", $out)];
}

/**
 * 给一份 PDF 打上该用户的码
 * 成功返回 true，失败返回 [false, 原因]
 */
function render_watermarked(string $src, string $dst, string $code)
{
    if (!is_file($src)) {
        return [false, '原始文件不见了'];
    }
    $alpha = (string)cfg('watermark.alpha', 0.06);
    [$rc, $out] = run_cmd([
        python_bin(), wm_script(), 'mark',
        '--src', $src,
        '--out', $dst,
        '--code', $code,
        '--alpha', $alpha,
    ], (int)cfg('watermark.timeout', 20));

    $json = json_decode(trim($out), true);
    if ($rc !== 0 || !is_array($json) || empty($json['ok'])) {
        return [false, '打码失败：' . mb_substr($out, 0, 300)];
    }
    if (!is_file($dst) || filesize($dst) < 1000) {
        return [false, '打码后的文件没生成'];
    }
    return [true, $json];
}

/** 从一份 PDF 里读出码（返回 ['ok'=>bool,'code'=>..,'uid'=>..,'occurrences'=>..]） */
function read_code(string $file): array
{
    [$rc, $out] = run_cmd([python_bin(), wm_script(), 'find', '--file', $file], 30);
    $json = json_decode(trim($out), true);
    if (!is_array($json)) {
        return ['ok' => false, 'error' => '反查失败：' . mb_substr($out, 0, 300)];
    }
    return $json;
}
