@echo off
chcp 936 >nul
cd /d "%~dp0"
echo ==========================================
echo   智递驿站 - 社区智能快递取件系统
echo ==========================================
echo.
echo 正在启动，浏览器会自动打开...
echo 关闭本窗口即停止服务。
echo.
"%~dp0venv\Scripts\python.exe" app.py
pause
