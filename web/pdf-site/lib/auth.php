<?php
/**
 * 注册、登录、权限
 */

function current_user(): ?array
{
    static $cached = false;
    static $user = null;
    if ($cached) {
        return $user;
    }
    $cached = true;
    $uid = $_SESSION['uid'] ?? null;
    if (!$uid) {
        return null;
    }
    $st = db()->prepare('SELECT * FROM users WHERE id = ?');
    $st->execute([(int)$uid]);
    $row = $st->fetch();
    if (!$row || (int)$row['status'] !== 1) {
        unset($_SESSION['uid']);
        return null;
    }
    $user = $row;
    return $user;
}

function require_login(): array
{
    $u = current_user();
    if (!$u) {
        flash('请先登录', 'err');
        redirect(url('login'));
    }
    return $u;
}

function is_admin(): bool
{
    $u = current_user();
    return $u && $u['role'] === 'admin';
}

function require_admin(): array
{
    $u = require_login();
    if ($u['role'] !== 'admin') {
        http_response_code(403);
        exit('无权访问');
    }
    return $u;
}

/** 最近 15 分钟内同 IP 的登录失败次数 */
function recent_login_fails(): int
{
    $st = db()->prepare('SELECT COUNT(*) c FROM audit_logs WHERE action = ? AND ip = ? AND created_at >= ?');
    $st->execute(['login_fail', client_ip(), date('Y-m-d H:i:s', time() - 900)]);
    return (int)($st->fetch()['c'] ?? 0);
}

function do_login(string $email, string $password): array
{
    if (recent_login_fails() >= 8) {
        return [false, '失败次数太多，请 15 分钟后再试'];
    }
    $st = db()->prepare('SELECT * FROM users WHERE email = ?');
    $st->execute([$email]);
    $row = $st->fetch();
    if (!$row || !password_verify($password, $row['password_hash'])) {
        audit(null, 'login_fail', $email);
        return [false, '邮箱或密码不对'];
    }
    if ((int)$row['status'] !== 1) {
        return [false, '这个账号已被停用，请联系管理员'];
    }
    session_regenerate_id(true);
    $_SESSION['uid'] = (int)$row['id'];
    audit((int)$row['id'], 'login_ok');
    return [true, ''];
}

function do_register(string $email, string $password, string $nickname): array
{
    $email = strtolower(trim($email));
    if (!filter_var($email, FILTER_VALIDATE_EMAIL)) {
        return [false, '邮箱格式不对'];
    }
    if (strlen($password) < 8) {
        return [false, '密码至少 8 位'];
    }
    if (strlen($password) > 72) {
        return [false, '密码太长（最多 72 位）'];
    }
    $nickname = mb_substr(trim($nickname), 0, 20);

    $st = db()->prepare('SELECT id FROM users WHERE email = ?');
    $st->execute([$email]);
    if ($st->fetch()) {
        return [false, '这个邮箱已经注册过了'];
    }

    $pdo = db();
    $pdo->beginTransaction();
    try {
        $st = $pdo->prepare('INSERT INTO users (email, password_hash, nickname, role, status, weekly_quota, created_at) VALUES (?,?,?,?,?,?,?)');
        $st->execute([
            $email,
            password_hash($password, PASSWORD_DEFAULT),
            $nickname ?: explode('@', $email)[0],
            'user',
            1,
            (int)cfg('quota_default', 2),
            now(),
        ]);
        $uid = (int)$pdo->lastInsertId();
        // 注册即生成专属水印码（终身不变）
        $code = ensure_wm_code($pdo, ['id' => $uid, 'wm_code' => null]);
        $pdo->commit();
    } catch (Throwable $e) {
        $pdo->rollBack();
        return [false, '注册失败：' . $e->getMessage()];
    }

    audit($uid, 'register', $email);
    return [true, $code];
}
