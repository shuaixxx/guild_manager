@echo off
chcp 65001 >nul
echo ╔══════════════════════════════════════════════════════╗
echo ║        诛仙世界帮会联赛分析管理系统 - 启动器           ║
echo ╚══════════════════════════════════════════════════════╝
echo.

REM 清理缓存文件
echo [1/3] 清理缓存文件...
if exist "cache" rmdir /s /q "cache" 2>nul
if exist "__pycache__" rmdir /s /q "__pycache__" 2>nul
for /d /r . %%d in (__pycache__) do rmdir /s /q "%%d" 2>nul
echo     ✓ 缓存已清理
echo.

REM 清理Python缓存
echo [2/3] 清理Python缓存...
if exist ".pytest_cache" rmdir /s /q ".pytest_cache" 2>nul
if exist "*.pyc" del /s /q "*.pyc" 2>nul
echo     ✓ Python缓存已清理
echo.

REM 启动程序
echo [3/3] 启动程序...
echo.
python main.py

echo.
echo ══════════════════════════════════════════════════════
echo 程序已退出
pause
