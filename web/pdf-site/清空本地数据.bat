@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 这会删掉本地测试数据（账号、资料、下载记录），确定吗？
set /p "OK=输入 y 回车继续："
if /i not "%OK%"=="y" exit /b
if exist "..\pdfsite_data\db.sqlite" del /f /q "..\pdfsite_data\db.sqlite*"
if exist "..\pdfsite_data\pdfs\" del /f /q "..\pdfsite_data\pdfs\*"
if exist "..\pdfsite_data\tmp\" del /f /q "..\pdfsite_data\tmp\*"
echo 已清空。下次打开网站会自动重建空库。
pause