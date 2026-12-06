<?php
/**
 * 唯一入口：所有页面都走 index.php?r=xxx
 * 这样本地 php -S 和服务器 Nginx 都不用配伪静态
 */

declare(strict_types=1);

// ---------- 会话 ----------
ini_set('session.cookie_httponly', '1');
ini_set('session.cookie_samesite', 'Lax');
if (!empty($_SERVER['HTTPS']) && $_SERVER['HTTPS'] !== 'off') {
    ini_set('session.cookie_secure', '1');
}
session_name('PDFSESS');
session_start();

// ---------- 基础库 ----------
require __DIR__ . '/lib/util.php';
require __DIR__ . '/lib/schema.php';
require __DIR__ . '/lib/db.php';
require __DIR__ . '/lib/view.php';
require __DIR__ . '/lib/auth.php';
require __DIR__ . '/lib/watermark.php';

date_default_timezone_set(cfg('timezone', 'Asia/Shanghai'));
ensure_dirs();

$route = $_GET['r'] ?? 'home';

try {
    db(); // 首次访问自动建表
    dispatch($route);
} catch (Throwable $ex) {
    error_log('[pdfsite] ' . $ex->getMessage() . ' @ ' . $ex->getFile() . ':' . $ex->getLine());
    http_response_code(500);
    view('message', [
        'title'   => '出错了',
        'heading' => '服务器开了个小差',
        'message' => '错误信息已写进日志。如果你是站长，去看 storage/logs 或 php 错误日志。',
        'action'  => ['url' => url('home'), 'label' => '回首页'],
    ]);
}

// ============================================================ 路由

function dispatch(string $route): void
{
    switch ($route) {
        case 'home':            page_home(); return;
        case 'register':        page_register(); return;
        case 'login':           page_login(); return;
        case 'logout':          page_logout(); return;
        case 'my':              page_my(); return;
        case 'download':        page_download(); return;

        case 'admin':                 page_admin(); return;
        case 'admin_users':           page_admin_users(); return;
        case 'admin_user_action':     page_admin_user_action(); return;
        case 'admin_materials':       page_admin_materials(); return;
        case 'admin_material_upload': page_admin_material_upload(); return;
        case 'admin_material_action': page_admin_material_action(); return;
        case 'admin_downloads':       page_admin_downloads(); return;
        case 'admin_reverse':         page_admin_reverse(); return;
        case 'admin_logs':            page_admin_logs(); return;

        default:
            http_response_code(404);
            view('message', [
                'title' => '页面不存在', 'heading' => '没有这个页面',
                'action' => ['url' => url('home'), 'label' => '回首页'],
            ]);
    }
}

// ============================================================ 前台

function page_home(): void
{
    $me = current_user();
    $materials = db()->query('SELECT * FROM materials WHERE active = 1 ORDER BY id DESC')->fetchAll();
    view('home', ['title' => '资料库', 'me' => $me, 'materials' => $materials]);
}

function page_register(): void
{
    if ($_SERVER['REQUEST_METHOD'] === 'POST') {
        csrf_check();
        $email = (string)($_POST['email'] ?? '');
        $pass  = (string)($_POST['password'] ?? '');
        $pass2 = (string)($_POST['password2'] ?? '');
        $nick  = (string)($_POST['nickname'] ?? '');

        if ($pass !== $pass2) {
            flash('两次输入的密码不一样', 'err');
            redirect(url('register'));
        }
        [$ok, $ret] = do_register($email, $pass, $nick);
        if (!$ok) {
            flash($ret, 'err');
            redirect(url('register'));
        }

        // 注册成功直接登录
        do_login(strtolower(trim($email)), $pass);
        // 全站第一个账号自动成为管理员
        if ((int)db()->query('SELECT COUNT(*) c FROM users')->fetch()['c'] === 1) {
            db()->prepare("UPDATE users SET role = 'admin' WHERE email = ?")->execute([strtolower(trim($email))]);
            flash('你是第一个注册的账号，已自动成为管理员', 'ok');
        }
        flash('注册成功，系统已为你分配专属水印编号', 'ok');
        redirect(url('home'));
    }

    if (current_user()) {
        redirect(url('home'));
    }
    view('register', ['title' => '注册']);
}

function page_login(): void
{
    if ($_SERVER['REQUEST_METHOD'] === 'POST') {
        csrf_check();
        $email = trim((string)($_POST['email'] ?? ''));
        $pass  = (string)($_POST['password'] ?? '');
        [$ok, $msg] = do_login($email, $pass);
        if (!$ok) {
            flash($msg, 'err');
            redirect(url('login'));
        }
        redirect(url('home'));
    }
    if (current_user()) {
        redirect(url('home'));
    }
    view('login', ['title' => '登录']);
}

function page_logout(): void
{
    audit(current_user()['id'] ?? null, 'logout');
    $_SESSION = [];
    session_destroy();
    redirect(url('home'));
}

function page_my(): void
{
    $me = require_login();
    $wk = week_key();
    $used = downloads_this_week((int)$me['id'], $wk);
    $st = db()->prepare('SELECT d.*, m.title FROM downloads d LEFT JOIN materials m ON m.id = d.material_id WHERE d.user_id = ? ORDER BY d.id DESC LIMIT 50');
    $st->execute([(int)$me['id']]);
    view('my', ['title' => '我的下载', 'me' => $me, 'rows' => $st->fetchAll(), 'used' => $used]);
}

/**
 * 下载：校验配额 → 打水印 → 记一条 → 下发
 */
function page_download(): void
{
    $me = require_login();
    $id = (int)($_GET['id'] ?? 0);

    $st = db()->prepare('SELECT * FROM materials WHERE id = ? AND active = 1');
    $st->execute([$id]);
    $m = $st->fetch();
    if (!$m) {
        http_response_code(404);
        view('message', [
            'title' => '文件不存在', 'heading' => '这份资料不在了',
            'message' => '可能已下架或删除。',
            'action' => ['url' => url('home'), 'label' => '回资料库'],
        ]);
        return;
    }

    $wk = week_key();
    $used = downloads_this_week((int)$me['id'], $wk);
    if ($used >= (int)$me['weekly_quota']) {
        http_response_code(429);
        view('message', [
            'title' => '本周次数已用完',
            'heading' => '本周下载次数已用完',
            'message' => sprintf(
                '你这周已经下载了 %d 次，上限是 %d 次。下次重置时间：%s 零点（每周一）。',
                $used, (int)$me['weekly_quota'], week_range()[0]
            ),
            'action' => ['url' => url('home'), 'label' => '回资料库'],
        ]);
        return;
    }

    $code = ensure_wm_code(db(), $me);
    $src = storage_dir('pdfs') . DIRECTORY_SEPARATOR . $m['filename'];
    if (!is_file($src)) {
        view('message', [
            'title' => '原件缺失', 'heading' => '服务器上找不到这份原件',
            'message' => '请联系管理员重新上传。本次不扣下载次数。',
            'action' => ['url' => url('home'), 'label' => '回资料库'],
        ]);
        return;
    }

    $tmpName = 'dl_' . bin2hex(random_bytes(8)) . '.pdf';
    $tmp = storage_dir('tmp') . DIRECTORY_SEPARATOR . $tmpName;

    [$ok, $info] = render_watermarked($src, $tmp, $code);
    if (!$ok) {
        audit((int)$me['id'], 'download_fail', is_array($info) ? json_encode($info, JSON_UNESCAPED_UNICODE) : (string)$info);
        view('message', [
            'title' => '打码失败', 'heading' => '生成带水印的文件失败了',
            'message' => '本次不扣下载次数。错误：' . (is_array($info) ? '' : $info),
            'action' => ['url' => url('home'), 'label' => '回资料库'],
        ]);
        return;
    }

    // 成功才扣次数（下载记录本身就是一次扣减）
    $ins = db()->prepare('INSERT INTO downloads (user_id, material_id, wm_code, week_key, ip, created_at) VALUES (?,?,?,?,?,?)');
    $ins->execute([(int)$me['id'], (int)$m['id'], $code, $wk, client_ip(), now()]);
    audit((int)$me['id'], 'download', $m['title'] . ' / ' . $code);

    $safeName = preg_replace('/[\\\\\/:*?"<>|]+/u', '_', $m['title']) . '.pdf';

    header('Content-Type: application/pdf');
    header('Content-Disposition: attachment; filename="' . rawurlencode($safeName) . '"; filename*=UTF-8\'\'' . rawurlencode($safeName));
    header('Cache-Control: no-store, no-cache, must-revalidate');
    header('X-Robots-Tag: noindex');

    $mode = cfg('serve_mode', 'auto');
    if ($mode === 'auto') {
        $mode = PHP_OS_FAMILY === 'Windows' ? 'readfile' : 'xaccel';
    }

    if ($mode === 'xaccel') {
        // 交给 Nginx 发文件，PHP 立刻结束（临时文件由清理计划任务回收）
        header('X-Accel-Redirect: /__dl_tmp/' . $tmpName);
        header('Content-Length: ' . filesize($tmp));
        exit;
    }

    header('Content-Length: ' . filesize($tmp));
    readfile($tmp);
    @unlink($tmp);
    exit;
}

// ============================================================ 后台

function page_admin(): void
{
    require_admin();
    $pdo = db();
    $stat = [
        'users'           => (int)$pdo->query('SELECT COUNT(*) c FROM users')->fetch()['c'],
        'materials'       => (int)$pdo->query('SELECT COUNT(*) c FROM materials WHERE active = 1')->fetch()['c'],
        'week_downloads'  => (int)$pdo->query("SELECT COUNT(*) c FROM downloads WHERE week_key = '" . week_key() . "'")->fetch()['c'],
        'total_downloads' => (int)$pdo->query('SELECT COUNT(*) c FROM downloads')->fetch()['c'],
    ];
    $top = $pdo->query(
        "SELECT u.email, u.weekly_quota, COUNT(d.id) c FROM downloads d
         JOIN users u ON u.id = d.user_id
         WHERE d.week_key = '" . week_key() . "'
         GROUP BY u.id, u.email, u.weekly_quota ORDER BY c DESC LIMIT 10"
    )->fetchAll();
    view('admin_dashboard', ['title' => '管理后台', 'stat' => $stat, 'top' => $top]);
}

function page_admin_users(): void
{
    require_admin();
    $users = db()->query(
        "SELECT u.*, (SELECT COUNT(*) FROM downloads d WHERE d.user_id = u.id AND d.week_key = '" . week_key() . "') used
         FROM users u ORDER BY u.id DESC"
    )->fetchAll();
    view('admin_users', ['title' => '用户管理', 'users' => $users]);
}

function page_admin_user_action(): void
{
    require_admin();
    if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
        redirect(url('admin_users'));
    }
    csrf_check();

    $uid = (int)($_POST['uid'] ?? 0);
    $act = (string)($_POST['act'] ?? '');
    if ($uid <= 0) {
        flash('用户不存在', 'err');
        redirect(url('admin_users'));
    }
    $pdo = db();
    $st = $pdo->prepare('SELECT * FROM users WHERE id = ?');
    $st->execute([$uid]);
    $u = $st->fetch();
    if (!$u) {
        flash('用户不存在', 'err');
        redirect(url('admin_users'));
    }

    switch ($act) {
        case 'quota':
            $q = max(0, min(99, (int)($_POST['quota'] ?? 2)));
            $pdo->prepare('UPDATE users SET weekly_quota = ?, updated_at = ? WHERE id = ?')->execute([$q, now(), $uid]);
            audit($uid, 'admin_set_quota', (string)$q);
            flash('已把 ' . $u['email'] . ' 的每周配额改成 ' . $q . ' 次');
            break;

        case 'reset_code':
            $old = $u['wm_code'];
            $new = gen_wm_code();
            $pdo->prepare('UPDATE users SET wm_code = ?, updated_at = ? WHERE id = ?')->execute([$new, now(), $uid]);
            audit($uid, 'admin_reset_code', $old . ' -> ' . $new);
            flash('已给 ' . $u['email'] . ' 换新码。旧码是 ' . $old . '，之前流出的文件仍指向旧码。');
            break;

        case 'toggle':
            $newStatus = (int)$u['status'] === 1 ? 0 : 1;
            $pdo->prepare('UPDATE users SET status = ?, updated_at = ? WHERE id = ?')->execute([$newStatus, now(), $uid]);
            audit($uid, 'admin_toggle_status', (string)$newStatus);
            flash($newStatus === 1 ? '已恢复这个账号' : '已停用这个账号');
            break;

        default:
            flash('不认识的操作', 'err');
    }
    redirect(url('admin_users'));
}

function page_admin_materials(): void
{
    require_admin();
    $materials = db()->query('SELECT * FROM materials ORDER BY id DESC')->fetchAll();
    view('admin_materials', ['title' => '资料管理', 'materials' => $materials]);
}

function page_admin_material_upload(): void
{
    require_admin();
    if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
        redirect(url('admin_materials'));
    }
    csrf_check();
    $me = current_user();

    $title = trim((string)($_POST['title'] ?? ''));
    if ($title === '') {
        flash('标题不能为空', 'err');
        redirect(url('admin_materials'));
    }
    if (empty($_FILES['file']) || ($_FILES['file']['error'] ?? UPLOAD_ERR_NO_FILE) !== UPLOAD_ERR_OK) {
        flash('文件没上传成功（可能是超过 php 上传上限）', 'err');
        redirect(url('admin_materials'));
    }

    $f = $_FILES['file'];
    $maxBytes = (int)cfg('upload_max_mb', 50) * 1024 * 1024;
    if ($f['size'] > $maxBytes) {
        flash('文件超过 ' . cfg('upload_max_mb') . ' MB 上限', 'err');
        redirect(url('admin_materials'));
    }

    // 不靠后缀判断，直接看文件头是不是 %PDF-（改名伪装过不了这一关）
    $fh = fopen($f['tmp_name'], 'rb');
    $head = (string)fread($fh, 5);
    fclose($fh);
    if ($head !== '%PDF-') {
        flash('这个文件不是真正的 PDF', 'err');
        redirect(url('admin_materials'));
    }

    $stored = 'm_' . date('YmdHis') . '_' . bin2hex(random_bytes(4)) . '.pdf';
    $dest = storage_dir('pdfs') . DIRECTORY_SEPARATOR . $stored;
    if (!move_uploaded_file($f['tmp_name'], $dest)) {
        flash('保存文件失败，检查 storage 目录权限', 'err');
        redirect(url('admin_materials'));
    }

    db()->prepare('INSERT INTO materials (title, filename, filesize, active, created_at) VALUES (?,?,?,?,?)')
        ->execute([mb_substr($title, 0, 100), $stored, (int)$f['size'], 1, now()]);
    audit((int)$me['id'], 'admin_upload_material', $title);
    flash('已上传：' . $title);
    redirect(url('admin_materials'));
}

function page_admin_material_action(): void
{
    require_admin();
    if ($_SERVER['REQUEST_METHOD'] !== 'POST') {
        redirect(url('admin_materials'));
    }
    csrf_check();

    $id = (int)($_POST['id'] ?? 0);
    $act = (string)($_POST['act'] ?? '');
    $st = db()->prepare('SELECT * FROM materials WHERE id = ?');
    $st->execute([$id]);
    $m = $st->fetch();
    if (!$m) {
        flash('资料不存在', 'err');
        redirect(url('admin_materials'));
    }

    if ($act === 'toggle') {
        $new = (int)$m['active'] === 1 ? 0 : 1;
        db()->prepare('UPDATE materials SET active = ? WHERE id = ?')->execute([$new, $id]);
        audit(current_user()['id'] ?? null, 'admin_toggle_material', $m['title'] . ' -> ' . $new);
        flash($new === 1 ? '已上架' : '已下架');
    } elseif ($act === 'delete') {
        @unlink(storage_dir('pdfs') . DIRECTORY_SEPARATOR . $m['filename']);
        db()->prepare('DELETE FROM materials WHERE id = ?')->execute([$id]);
        audit(current_user()['id'] ?? null, 'admin_delete_material', $m['title']);
        flash('已删除：' . $m['title']);
    }
    redirect(url('admin_materials'));
}

function page_admin_downloads(): void
{
    require_admin();
    $rows = db()->query(
        'SELECT d.*, u.email, m.title FROM downloads d
         LEFT JOIN users u ON u.id = d.user_id
         LEFT JOIN materials m ON m.id = d.material_id
         ORDER BY d.id DESC LIMIT 200'
    )->fetchAll();
    view('admin_downloads', ['title' => '下载记录', 'rows' => $rows]);
}

function page_admin_reverse(): void
{
    require_admin();
    $result = null;
    $owner = null;
    $ownerUsed = 0;
    $ownerDownloads = [];

    if ($_SERVER['REQUEST_METHOD'] === 'POST') {
        csrf_check();
        if (empty($_FILES['file']) || ($_FILES['file']['error'] ?? UPLOAD_ERR_NO_FILE) !== UPLOAD_ERR_OK) {
            flash('没收到文件', 'err');
            redirect(url('admin_reverse'));
        }
        $tmp = storage_dir('tmp') . DIRECTORY_SEPARATOR . 'rev_' . bin2hex(random_bytes(6)) . '.pdf';
        if (!move_uploaded_file($_FILES['file']['tmp_name'], $tmp)) {
            flash('保存临时文件失败', 'err');
            redirect(url('admin_reverse'));
        }

        $result = read_code($tmp);
        @unlink($tmp);

        if (!empty($result['ok']) && !empty($result['code'])) {
            $pdo = db();
            $st = $pdo->prepare('SELECT * FROM users WHERE wm_code = ?');
            $st->execute([$result['code']]);
            $owner = $st->fetch() ?: null;
            if ($owner) {
                $ownerUsed = downloads_this_week((int)$owner['id']);
                $st = $pdo->prepare('SELECT d.created_at, m.title FROM downloads d LEFT JOIN materials m ON m.id = d.material_id WHERE d.user_id = ? ORDER BY d.id DESC LIMIT 20');
                $st->execute([(int)$owner['id']]);
                $ownerDownloads = $st->fetchAll();
            }
            audit(current_user()['id'] ?? null, 'admin_reverse', $result['code']);
        }
    }

    view('admin_reverse', [
        'title' => '水印反查',
        'result' => $result,
        'owner' => $owner,
        'owner_used' => $ownerUsed,
        'owner_downloads' => $ownerDownloads,
    ]);
}

function page_admin_logs(): void
{
    require_admin();
    $rows = db()->query('SELECT * FROM audit_logs ORDER BY id DESC LIMIT 200')->fetchAll();
    view('admin_logs', ['title' => '操作日志', 'rows' => $rows]);
}
