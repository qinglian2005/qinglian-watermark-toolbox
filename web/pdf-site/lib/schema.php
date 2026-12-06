<?php
/**
 * 建表语句：两种数据库各一份
 * 字段含义见 部署说明.md
 */

function schema_mysql(): array
{
    return [
        "CREATE TABLE IF NOT EXISTS users (
            id INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
            email VARCHAR(120) NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            nickname VARCHAR(50) NULL,
            role VARCHAR(10) NOT NULL DEFAULT 'user',
            status TINYINT(1) NOT NULL DEFAULT 1,
            weekly_quota TINYINT(1) NOT NULL DEFAULT 2,
            wm_code CHAR(12) NULL,
            created_at DATETIME NOT NULL,
            updated_at DATETIME NULL,
            UNIQUE KEY uk_email (email),
            UNIQUE KEY uk_wm_code (wm_code)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci",

        "CREATE TABLE IF NOT EXISTS materials (
            id INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
            title VARCHAR(200) NOT NULL,
            filename VARCHAR(120) NOT NULL,
            filesize INT UNSIGNED NOT NULL DEFAULT 0,
            active TINYINT(1) NOT NULL DEFAULT 1,
            created_at DATETIME NOT NULL
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci",

        "CREATE TABLE IF NOT EXISTS downloads (
            id INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
            user_id INT UNSIGNED NOT NULL,
            material_id INT UNSIGNED NOT NULL,
            wm_code CHAR(12) NOT NULL,
            week_key VARCHAR(10) NOT NULL,
            ip VARCHAR(45) NULL,
            created_at DATETIME NOT NULL,
            KEY idx_user_week (user_id, week_key),
            KEY idx_time (created_at)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci",

        "CREATE TABLE IF NOT EXISTS audit_logs (
            id INT UNSIGNED NOT NULL AUTO_INCREMENT PRIMARY KEY,
            user_id INT UNSIGNED NULL,
            action VARCHAR(40) NOT NULL,
            detail VARCHAR(500) NULL,
            ip VARCHAR(45) NULL,
            created_at DATETIME NOT NULL,
            KEY idx_time (created_at)
        ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_general_ci",
    ];
}

function schema_sqlite(): array
{
    return [
        "CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            nickname TEXT,
            role TEXT NOT NULL DEFAULT 'user',
            status INTEGER NOT NULL DEFAULT 1,
            weekly_quota INTEGER NOT NULL DEFAULT 2,
            wm_code TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT
        )",
        "CREATE UNIQUE INDEX IF NOT EXISTS uk_wm_code ON users(wm_code)",
        "CREATE TABLE IF NOT EXISTS materials (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            filename TEXT NOT NULL,
            filesize INTEGER NOT NULL DEFAULT 0,
            active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        )",
        "CREATE TABLE IF NOT EXISTS downloads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            material_id INTEGER NOT NULL,
            wm_code TEXT NOT NULL,
            week_key TEXT NOT NULL,
            ip TEXT,
            created_at TEXT NOT NULL
        )",
        "CREATE INDEX IF NOT EXISTS idx_user_week ON downloads(user_id, week_key)",
        "CREATE TABLE IF NOT EXISTS audit_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER,
            action TEXT NOT NULL,
            detail TEXT,
            ip TEXT,
            created_at TEXT NOT NULL
        )",
    ];
}
