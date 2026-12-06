@echo off
chcp 65001 >nul
cd /d "%~dp0"
title PDF 下载站 - 本地测试
set "PHP=runtime\php\php.exe"
if not exist "%PHP%" (
    echo [失败] 找不到 runtime\php\php.exe
    echo 请把便携版 PHP 解压到本目录的 runtime\php 下
    pause
    exit /b
)
if not exist "runtime\php\php.ini" (
    echo [失败] 缺少 runtime\php\php.ini
    pause
    exit /b
)
echo ============================================================
echo   本地测试站启动中...
echo   地址：http://127.0.0.1:8080/index.php
echo   第一个注册的账号会自动成为管理员
echo   关闭这个黑窗口 = 停止服务
echo ============================================================
echo.
start "" "http://127.0.0.1:8080/index.php"
"%PHP%" -c "runtime\php\php.ini" -S 127.0.0.1:8080 -t "."
pause