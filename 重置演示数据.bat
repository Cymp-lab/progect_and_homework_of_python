@echo off
chcp 936 >nul
cd /d "%~dp0"
echo ==========================================
echo   智递驿站 - 重置演示数据
echo ==========================================
echo.
echo 警告：这会清空居民、包裹、取件记录，并重建一份干净的演示数据。
set /p answer=确认请输入 Y 后回车：
if /i not "%answer%"=="Y" goto cancel
echo.
"%~dp0venv\Scripts\python.exe" seed_demo.py --reset
echo.
echo 完成。现在可以双击 启动.bat 开始演示。
pause
exit /b

:cancel
echo.
echo 已取消，数据未改动。
pause
