<?php /** 用户管理 */ ?>
<h1>用户管理</h1>
<p class="sub">共 <?= count($users) ?> 个账号。水印码在注册时自动生成，终身不变；重置后会重新生成一串，旧文件仍指向旧码。</p>

<table class="tbl">
  <thead>
    <tr><th>ID</th><th>邮箱 / 昵称</th><th>水印码</th><th>本周</th><th>配额</th><th>状态</th><th>操作</th></tr>
  </thead>
  <tbody>
  <?php foreach ($users as $u): ?>
    <tr>
      <td class="dim"><?= (int)$u['id'] ?></td>
      <td>
        <div><?= e($u['email']) ?></div>
        <div class="dim tiny"><?= e($u['nickname']) ?><?= $u['role'] === 'admin' ? ' · 管理员' : '' ?></div>
      </td>
      <td><code class="code"><?= e($u['wm_code'] ?: '（未生成）') ?></code></td>
      <td><?= (int)$u['used'] ?></td>
      <td>
        <form method="post" action="<?= e(url('admin_user_action')) ?>" class="inline">
          <?= csrf_field() ?>
          <input type="hidden" name="uid" value="<?= (int)$u['id'] ?>">
          <input type="hidden" name="act" value="quota">
          <input type="number" name="quota" min="0" max="99" value="<?= (int)$u['weekly_quota'] ?>" class="num">
          <button class="btn tiny ghost" type="submit">保存</button>
        </form>
      </td>
      <td><?= (int)$u['status'] === 1 ? '<span class="tag ok">正常</span>' : '<span class="tag err">已停用</span>' ?></td>
      <td class="ops">
        <form method="post" action="<?= e(url('admin_user_action')) ?>" class="inline" onsubmit="return confirm('确认重置这个用户的水印码？')">
          <?= csrf_field() ?>
          <input type="hidden" name="uid" value="<?= (int)$u['id'] ?>">
          <input type="hidden" name="act" value="reset_code">
          <button class="btn tiny ghost" type="submit">重置码</button>
        </form>
        <form method="post" action="<?= e(url('admin_user_action')) ?>" class="inline">
          <?= csrf_field() ?>
          <input type="hidden" name="uid" value="<?= (int)$u['id'] ?>">
          <input type="hidden" name="act" value="toggle">
          <button class="btn tiny ghost" type="submit"><?= (int)$u['status'] === 1 ? '停用' : '恢复' ?></button>
        </form>
      </td>
    </tr>
  <?php endforeach; ?>
  </tbody>
</table>
