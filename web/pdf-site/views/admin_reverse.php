<?php /** 水印反查 */ ?>
<h1>水印反查</h1>
<p class="sub">
  拿到一份外传的 PDF，上传到这里，系统会读出里面的码，直接告诉你是哪个账号下载的。
  截图、拍照的情况请先把图片转成 PDF 或直接看增强图（引擎目录里的 snapshot.py）。
</p>

<div class="card">
  <form method="post" action="<?= e(url('admin_reverse')) ?>" enctype="multipart/form-data" class="row">
    <?= csrf_field() ?>
    <label style="flex:1">待查文件
      <input type="file" name="file" accept="application/pdf,.pdf" required>
    </label>
    <button class="btn" type="submit">开始反查</button>
  </form>
</div>

<?php if ($result !== null): ?>
  <?php if (empty($result['ok'])): ?>
    <div class="alert err">没读出码：<?= e($result['error'] ?? '文件里没有找到水印码') ?></div>
  <?php else: ?>
    <div class="card">
      <h3>反查结果</h3>
      <table class="kv">
        <tr><th>水印码</th><td><code class="code"><?= e($result['code']) ?></code></td></tr>
        <tr><th>命中次数</th><td><?= (int)($result['occurrences'] ?? 0) ?> 处</td></tr>
        <tr><th>命中页码</th><td><?= e(implode(', ', (array)($result['pages'] ?? []))) ?></td></tr>
        <tr><th>读取方式</th><td><?= e($result['from'] ?? '') === 'text' ? '文本层' : '元数据兜底' ?></td></tr>
        <?php if ($owner): ?>
          <tr><th>归属账号</th><td><strong><?= e($owner['email']) ?></strong>（uid <?= (int)$owner['id'] ?>，昵称 <?= e($owner['nickname']) ?>）</td></tr>
          <tr><th>本周下载</th><td><?= (int)$owner_used ?> 次（配额 <?= (int)$owner['weekly_quota'] ?>）</td></tr>
        <?php else: ?>
          <tr><th>归属账号</th><td class="dim">数据库里没有这个码，可能来自旧数据或被改过</td></tr>
        <?php endif; ?>
      </table>
      <?php if ($owner && !empty($owner_downloads)): ?>
        <h4>这个账号下载过的文件</h4>
        <table class="tbl">
          <thead><tr><th>时间</th><th>资料</th></tr></thead>
          <tbody>
          <?php foreach ($owner_downloads as $d): ?>
            <tr><td class="dim"><?= e($d['created_at']) ?></td><td><?= e($d['title']) ?></td></tr>
          <?php endforeach; ?>
          </tbody>
        </table>
      <?php endif; ?>
    </div>
  <?php endif; ?>
<?php endif; ?>
