<?php
/**
 * 站点配置
 * 改这里的值，保存即生效（不需要重启 PHP）
 */
$config = [
    'site_name' => 'PDF 资料下载站',

    // 时区必须是 Asia/Shanghai，否则"每周两次"的周界会算错
    'timezone' => 'Asia/Shanghai',

    // 数据库：auto = Windows 用 SQLite（不用装 MySQL），Linux 用 MySQL
    'db' => [
        'driver'      => 'auto',      // auto | sqlite | mysql
        'sqlite_path' => '',          // 留空 = 存储目录/db.sqlite
        'host'        => '127.0.0.1',
        'port'        => 3306,
        'name'        => 'pdf_site',
        'user'        => 'pdf_user',
        'pass'        => '',          // 服务器上填宝塔建库时那个密码
        'charset'     => 'utf8mb4',
    ],

    // 存储根目录：资料 PDF、临时文件、数据库都放这里
    // 留空 = 站点目录的上一级 /pdfsite_data（保证不在网站目录里，别人下载不到）
    'storage_root' => '',

    // 每个用户每周能下载几次
    'quota_default' => 2,

    // 上传 PDF 大小上限（MB）
    'upload_max_mb' => 50,

    'watermark' => [
        'python'  => '',              // 留空自动探测
        'script'  => '',              // 留空自动探测 engine/wmcode.py
        'alpha'   => 0.06,            // 可见层浓度
        'timeout' => 20,              // 单份打码最长秒数
    ],

    // 文件下发方式：xaccel（服务器推荐，Nginx 直接发）| readfile（本地用）
    'serve_mode' => 'auto',
];

// 本地或服务器上的私人配置（不进版本库），存在就覆盖上面的值
if (is_file(__DIR__ . '/config.local.php')) {
    $local = require __DIR__ . '/config.local.php';
    if (is_array($local)) {
        $config = array_replace_recursive($config, $local);
    }
}

return $config;
