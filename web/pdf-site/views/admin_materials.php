<?php /** 资料管理 */ ?>
<h1>资料管理</h1>

<div class="card">
  <h3>上传一份 PDF</h3>
  <form method="post" action="<?= e(url('admin_material_upload')) ?>" enctype="multipart/form-data" class="row">
    <?= csrf_field() ?>
    <label style="flex:1">标题
      <input type="text" name="title" required maxlength="100" placeholder="例如：第一册 讲义（2026 版）">
    </label>
    <label style="flex:1">文件
      <input type="file" name="file" accept="application/pdf,.pdf" required>
    </label>
    <button class="btn" type="submit">上传</button>
  </form>
  <p class="sub tiny">上限 <?= (int)cfg('upload_max_mb', 50) ?> MB，只收 .pdf。原件存在网站目录外，用户只能通过下载接口拿到带水印的版本。</p>
</div>

<table class="tbl">
  <thead><tr><th>ID</th><th>标题</th><th>大小</th><th>状态</th><th>上传时间</th><th>操作</th></tr></thead>
  <tbody>
  <?php foreach ($materials as $m): ?>
    <tr>
      <td class="dim"><?= (int)$m['id'] ?></td>
      <td><?= e($m['title']) ?></td>
      <td><?= e(human_size((int)$m['filesize'])) ?></td>
      <td><?= (int)$m['active'] === 1 ? '<span class="tag ok">在架</span>' : '<span class="tag">已下架</span>' ?></td>
      <td class="dim"><?= e($m['created_at']) ?></td>
      <td class="ops">
        <form method="post" action="<?= e(url('admin_material_action')) ?>" class="inline">
          <?= csrf_field() ?>
          <input type="hidden" name="id" value="<?= (int)$m['id'] ?>">
          <input type="hidden" name="act" value="toggle">
          <button class="btn tiny ghost" type="submit"><?= (int)$m['active'] === 1 ? '下架' : '上架' ?></button>
        </form>
        <form method="post" action="<?= e(url('admin_material_action')) ?>" class="inline" onsubmit="return confirm('删除这份资料？原件文件也会一起删掉。')">
          <?= csrf_field() ?>
          <input type="hidden" name="id" value="<?= (int)$m['id'] ?>">
          <input type="hidden" name="act" value="delete">
          <button class="btn tiny ghost danger" type="submit">删除</button>
        </form>
      </td>
    </tr>
  <?php endforeach; ?>
  <?php if (empty($materials)): ?>
    <tr><td colspan="6" class="center dim">还没有资料，先上传一份</td></tr>
  <?php endif; ?>
  </tbody>
</table>
