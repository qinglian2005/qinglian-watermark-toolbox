<?php /** 通用提示页 */ ?>
<div class="card center">
  <h2><?= e($heading ?? '提示') ?></h2>
  <?php if (!empty($message)): ?><p class="sub"><?= e($message) ?></p><?php endif; ?>
  <?php if (!empty($action)): ?><p><a class="btn" href="<?= e($action['url']) ?>"><?= e($action['label']) ?></a></p><?php endif; ?>
</div>
