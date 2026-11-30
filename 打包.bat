@echo off
chcp 65001 >null
echo [1/4] 正在清理旧构建缓存...
rd /s /q build >null

echo [2/4] 正在用 create.spec 打包（onedir 目录模式，启动快约 1 秒）...
pyinstaller --clean --noconfirm create.spec

if %errorlevel% neq 0 (
    echo ========================================================
    echo [错误] 打包失败！检测到文件被占用或语法错误！
    echo ========================================================
    pause
    exit /b %errorlevel%
)

echo [3/4] 正在复制配置文件到产物目录...
copy /y config.json dist\create\config.json >null
copy /y price_alerts.json dist\create\price_alerts.json >null

echo [4/4] 打包成功！运行 dist\create\create.exe，整个 create 文件夹就是发布包。
pause
