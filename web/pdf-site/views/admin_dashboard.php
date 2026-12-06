<?php /** 后台首页 */ ?>
<h1>管理后台</h1>
<div class="stats">
  <div class="stat"><div class="big"><?= (int)$stat['users'] ?></div><div class="tiny">注册用户</div></div>
  <div class="stat"><div class="big"><?= (int)$stat['materials'] ?></div><div class="tiny">在架资料</div></div>
  <div class="stat"><div class="big"><?= (int)$stat['week_downloads'] ?></div><div class="tiny">本周下载</div></div>
  <div class="stat"><div class="big"><?= (int)$stat['total_downloads'] ?></div><div class="tiny">累计下载</div></div>
</div>

<div class="cards">
  <a class="card link" href="<?= e(url('admin_users')) ?>"><h3>用户管理</h3><p class="sub">改配额、封号、重置水印码</p></a>
  <a class="card link" href="<?= e(url('admin_materials')) ?>"><h3>资料管理</h3><p class="sub">上传 PDF、上下架</p></a>
  <a class="card link" href="<?= e(url('admin_downloads')) ?>"><h3>下载记录</h3><p class="sub">谁在什么时候下了什么</p></a>
  <a class="card link" href="<?= e(url('admin_reverse')) ?>"><h3>水印反查</h3><p class="sub">上传外传文件，查出是哪个账号</p></a>
  <a class="card link" href="<?= e(url('admin_logs')) ?>"><h3>操作日志</h3><p class="sub">登录、下载、后台操作</p></a>
</div>

<div class="card">
  <h3>本周下载最多的用户</h3>
  <?php if (empty($top)): ?>
    <p class="sub">本周还没有下载记录。</p>
  <?php else: ?>
    <table class="tbl">
      <thead><tr><th>用户</th><th>本周次数</th><th>配额</th></tr></thead>
      <tbody>
      <?php foreach ($top as $t): ?>
        <tr><td><?= e($t['email']) ?></td><td><?= (int)$t['c'] ?></td><td><?= (int)$t['weekly_quota'] ?></td></tr>
      <?php endforeach; ?>
      </tbody>
    </table>
  <?php endif; ?>
</div>
