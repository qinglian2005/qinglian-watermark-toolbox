<?php /** 我的下载记录 */ ?>
<h1>我的下载</h1>
<p class="sub">
  本周已下载 <?= (int)$used ?> 次，上限 <?= (int)$me['weekly_quota'] ?> 次（下周 <?= e(week_range()[0]) ?> 零点重置）。
  每份文件里嵌的是你自己的专属标识，一旦外传可以从文件本身追回到这个账号。
</p>

<?php if (empty($rows)): ?>
  <div class="card center"><p class="sub">还没有下载记录。</p><a class="btn" href="<?= e(url('home')) ?>">去资料库</a></div>
<?php else: ?>
  <table class="tbl">
    <thead><tr><th>时间</th><th>文件</th><th>所属周</th></tr></thead>
    <tbody>
      <?php foreach ($rows as $r): ?>
        <tr>
          <td><?= e($r['created_at']) ?></td>
          <td><?= e($r['title']) ?></td>
          <td class="dim"><?= e($r['week_key']) ?></td>
        </tr>
      <?php endforeach; ?>
    </tbody>
  </table>
<?php endif; ?>
