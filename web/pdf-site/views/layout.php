<?php /** 公共布局 */ ?>
<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title><?= e($title ?? '首页') ?> · <?= e(cfg('site_name')) ?></title>
<link rel="stylesheet" href="assets/style.css">
</head>
<body>
<header class="topbar">
  <div class="wrap">
    <a class="brand" href="<?= e(url('home')) ?>"><?= e(cfg('site_name')) ?></a>
    <nav>
      <a href="<?= e(url('home')) ?>">资料库</a>
      <?php if (current_user()): ?>
        <a href="<?= e(url('my')) ?>">我的下载</a>
        <?php if (is_admin()): ?><a href="<?= e(url('admin')) ?>">管理后台</a><?php endif; ?>
      <?php endif; ?>
    </nav>
    <div class="userbox">
      <?php if ($u = current_user()): ?>
        <span class="who"><?= e($u['nickname'] ?: $u['email']) ?></span>
        <a class="btn small ghost" href="<?= e(url('logout')) ?>">退出</a>
      <?php else: ?>
        <a class="btn small ghost" href="<?= e(url('login')) ?>">登录</a>
        <a class="btn small" href="<?= e(url('register')) ?>">注册</a>
      <?php endif; ?>
    </div>
  </div>
</header>

<main class="wrap main">
<?php foreach (take_flashes() as $f): ?>
  <div class="alert <?= $f['type'] === 'err' ? 'err' : 'ok' ?>"><?= e($f['msg']) ?></div>
<?php endforeach; ?>
<?= $content ?>
</main>

<footer class="wrap foot">
  <span><?= e(cfg('site_name')) ?></span>
  <span>本站文件均带隐形水印，仅限本人使用，请勿外传</span>
</footer>
</body>
</html>
