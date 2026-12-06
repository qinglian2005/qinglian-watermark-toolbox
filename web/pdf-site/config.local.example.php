<?php
/**
 * 服务器私人配置示例
 * 用法：复制这个文件为 config.local.php，改成你自己的值
 * 注意：这个文件不要外传，里面有数据库密码
 */
return [
    'db' => [
        'driver'  => 'mysql',
        'host'    => '127.0.0.1',
        'port'    => 3306,
        'name'    => 'pdf_site',       // 宝塔里建的库名
        'user'    => 'pdf_user',       // 宝塔里建的用户名（不要用 root）
        'pass'    => '在这里填宝塔生成的密码',
        'charset' => 'utf8mb4',
    ],

    // 数据目录：必须在网站目录之外
    'storage_root' => '/www/pdfsite_data',

    'watermark' => [
        // 服务器上 Python 的绝对路径（install 脚本会打印出来）
        'python'  => '/www/app/pdfwm/.venv/bin/python',
        'script'  => '/www/app/pdfwm/wmcode.py',
        'alpha'   => 0.06,
    ],

    // 服务器用 xaccel：由 Nginx 直接发文件，PHP 不占内存
    'serve_mode' => 'xaccel',
];
