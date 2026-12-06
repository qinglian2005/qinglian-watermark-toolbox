<?php /** 操作日志 */ ?>
<h1>操作日志</h1>
<table class="tbl">
  <thead><tr><th>时间</th><th>动作</th><th>用户</th><th>详情</th><th>IP</th></tr></thead>
  <tbody>
  <?php foreach ($rows as $r): ?>
    <tr>
      <td class="dim"><?= e($r['created_at']) ?></td>
      <td><span class="tag"><?= e($r['action']) ?></span></td>
      <td class="dim"><?= $r['user_id'] ? '#' . (int)$r['user_id'] : '-' ?></td>
      <td><?= e($r['detail']) ?></td>
      <td class="dim"><?= e($r['ip']) ?></td>
    </tr>
  <?php endforeach; ?>
  <?php if (empty($rows)): ?>
    <tr><td colspan="5" class="center dim">还没有日志</td></tr>
  <?php endif; ?>
  </tbody>
</table>
