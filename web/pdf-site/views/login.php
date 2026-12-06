<?php /** 登录 */ ?>
<div class="narrow">
  <h1>登录</h1>
  <form class="card" method="post" action="<?= e(url('login')) ?>">
    <?= csrf_field() ?>
    <label>邮箱
      <input type="email" name="email" value="<?= e($_POST['email'] ?? '') ?>" required autofocus>
    </label>
    <label>密码
      <input type="password" name="password" required>
    </label>
    <button class="btn wide" type="submit">登录</button>
  </form>
  <p class="sub center">还没有账号？<a href="<?= e(url('register')) ?>">注册一个</a></p>
</div>
