@echo off
chcp 65001
echo ==========================================
echo   正在使用 PyInstaller 打包桌面市场日历时钟（onedir 模式）
echo ==========================================

pyinstaller --clean --noconfirm create.spec

if %errorlevel% neq 0 (
    echo [错误] 打包失败！
    pause
    exit /b %errorlevel%
)

copy /y config.json dist\create\config.json >null
copy /y price_alerts.json dist\create\price_alerts.json >null

echo.
echo 打包完成！运行 dist\create\create.exe（整个 dist\create 文件夹即发布包）。
pause
