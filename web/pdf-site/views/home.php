<?php /** 首页：资料库 */ ?>
<div class="pagehead">
  <div>
    <h1>资料库</h1>
    <p class="sub">
      每份文件下载时都会嵌入你的专属标识，仅你可见的那份文件与你的账号一一对应。
    </p>
  </div>
  <?php if ($me): ?>
    <div class="quota">
      <div class="big"><?= (int)quota_left($me) ?><span>/<?= (int)$me['weekly_quota'] ?></span></div>
      <div class="tiny">本周剩余下载次数</div>
      <div class="tiny dim">下周 <?= e(week_range()[0]) ?> 零点重置</div>
    </div>
  <?php endif; ?>
</div>

<?php if (!$me): ?>
  <div class="card center">
    <h2>登录后才能下载</h2>
    <p class="sub">每人每周最多 <?= (int)cfg('quota_default', 2) ?> 次，下载的文件带专属水印。</p>
    <p>
      <a class="btn" href="<?= e(url('login')) ?>">登录</a>
      <a class="btn ghost" href="<?= e(url('register')) ?>">注册新账号</a>
    </p>
  </div>
<?php elseif (empty($materials)): ?>
  <div class="card center">
    <h2>资料库还是空的</h2>
    <p class="sub">管理员还没有上传文件。</p>
  </div>
<?php else: ?>
  <div class="list">
    <?php foreach ($materials as $m): ?>
      <div class="item">
        <div class="left">
          <div class="tt"><?= e($m['title']) ?></div>
          <div class="meta">
            PDF · <?= e(human_size((int)$m['filesize'])) ?> · 上传于 <?= e(substr($m['created_at'], 0, 10)) ?>
          </div>
        </div>
        <div class="right">
          <?php if (quota_left($me) > 0): ?>
            <a class="btn" href="<?= e(url('download', ['id' => $m['id']])) ?>">下载</a>
          <?php else: ?>
            <span class="btn disabled">本周次数已用完</span>
          <?php endif; ?>
        </div>
      </div>
    <?php endforeach; ?>
  </div>
<?php endif; ?>
