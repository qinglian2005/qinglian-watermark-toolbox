<?php /** 下载记录 */ ?>
<h1>下载记录</h1>
<p class="sub">最近 <?= count($rows) ?> 条。每一条都记录了当时下发的文件用的是哪串码，可用于交叉核对。</p>

<table class="tbl">
  <thead><tr><th>时间</th><th>用户</th><th>资料</th><th>水印码</th><th>周</th><th>IP</th></tr></thead>
  <tbody>
  <?php foreach ($rows as $r): ?>
    <tr>
      <td class="dim"><?= e($r['created_at']) ?></td>
      <td><?= e($r['email']) ?></td>
      <td><?= e($r['title']) ?></td>
      <td><code class="code"><?= e($r['wm_code']) ?></code></td>
      <td class="dim"><?= e($r['week_key']) ?></td>
      <td class="dim"><?= e($r['ip']) ?></td>
    </tr>
  <?php endforeach; ?>
  <?php if (empty($rows)): ?>
    <tr><td colspan="6" class="center dim">还没有下载记录</td></tr>
  <?php endif; ?>
  </tbody>
</table>
