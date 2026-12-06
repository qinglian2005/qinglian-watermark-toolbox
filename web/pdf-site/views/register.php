<?php /** 注册 */ ?>
<div class="narrow">
  <h1>注册</h1>
  <form class="card" method="post" action="<?= e(url('register')) ?>">
    <?= csrf_field() ?>
    <label>邮箱
      <input type="email" name="email" value="<?= e($_POST['email'] ?? '') ?>" required autofocus>
    </label>
    <label>昵称（可以不填）
      <input type="text" name="nickname" maxlength="20" value="<?= e($_POST['nickname'] ?? '') ?>">
    </label>
    <label>密码（至少 8 位）
      <input type="password" name="password" minlength="8" required>
    </label>
    <label>再输一次
      <input type="password" name="password2" minlength="8" required>
    </label>
    <button class="btn wide" type="submit">注册</button>
  </form>
  <p class="sub center">
    注册后系统会自动给你分配一个专属水印编号，不用自己记。<br>
    每人每周可下载 <?= (int)cfg('quota_default', 2) ?> 次，每周一零点重置。
  </p>
</div>
