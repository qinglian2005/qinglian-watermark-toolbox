<?php
/**
 * 数据库连接 + 自动建表
 */

function db_driver(): string
{
    $d = cfg('db.driver', 'auto');
    if ($d !== 'auto') {
        return $d;
    }
    // 本地（Windows）默认 SQLite，不用装 MySQL；服务器（Linux）默认 MySQL
    return PHP_OS_FAMILY === 'Windows' ? 'sqlite' : 'mysql';
}

function db(): PDO
{
    static $pdo = null;
    if ($pdo instanceof PDO) {
        return $pdo;
    }

    ensure_dirs();
    $driver = db_driver();

    if ($driver === 'sqlite') {
        $path = cfg('db.sqlite_path');
        if (!$path) {
            $path = storage_dir('db.sqlite');
        }
        $pdo = new PDO('sqlite:' . $path);
        $pdo->exec('PRAGMA journal_mode=WAL');
        $pdo->exec('PRAGMA foreign_keys=ON');
    } else {
        $dsn = sprintf(
            'mysql:host=%s;port=%d;dbname=%s;charset=%s',
            cfg('db.host'), (int)cfg('db.port', 3306), cfg('db.name'), cfg('db.charset', 'utf8mb4')
        );
        $pdo = new PDO($dsn, cfg('db.user'), cfg('db.pass'), [
            PDO::MYSQL_ATTR_INIT_COMMAND => "SET NAMES utf8mb4",
        ]);
    }

    $pdo->setAttribute(PDO::ATTR_ERRMODE, PDO::ERRMODE_EXCEPTION);
    $pdo->setAttribute(PDO::ATTR_DEFAULT_FETCH_MODE, PDO::FETCH_ASSOC);

    db_migrate($pdo, $driver);
    return $pdo;
}

function db_migrate(PDO $pdo, string $driver): void
{
    $sqls = $driver === 'sqlite' ? schema_sqlite() : schema_mysql();
    foreach ($sqls as $sql) {
        $pdo->exec($sql);
    }
}
