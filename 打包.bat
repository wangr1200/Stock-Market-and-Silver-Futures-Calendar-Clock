@echo off
chcp 65001 >nul
echo [1/5] 备份运行期配置（基准/快照/凭证）...
if exist dist\create\config.json copy /y dist\create\config.json config.runtime.json >nul

echo [2/5] 清理旧构建缓存...
rd /s /q build >nul

echo [3/5] 用 create.spec 打包（onedir 目录模式）...
pyinstaller --clean --noconfirm create.spec

if %errorlevel% neq 0 (
    echo ========================================================
    echo [错误] 打包失败！检测到文件被占用或语法错误！
    echo ========================================================
    pause
    exit /b %errorlevel%
)

echo [4/5] 还原配置与密钥到产物目录...
if exist config.runtime.json (
    copy /y config.runtime.json dist\create\config.json >nul
) else (
    copy /y config.json dist\create\config.json >nul
)
copy /y gcp-key.json dist\create\gcp-key.json >nul
copy /y remind.wav dist\create\remind.wav >nul

echo [5/5] 打包成功！运行 dist\create\create.exe，整个 create 文件夹就是发布包。
pause
