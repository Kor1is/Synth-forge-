@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"

echo ============================================================
echo   Infinity Workbench - 一键环境部署与桌面快捷方式创建工具
echo ============================================================
echo.

set "PY_CMD="
py -3.11 --version >nul 2>&1
if %errorlevel%==0 set "PY_CMD=py -3.11"

if not defined PY_CMD (
  py -3 --version >nul 2>&1
  if %errorlevel%==0 set "PY_CMD=py -3"
)

if not defined PY_CMD (
  python --version >nul 2>&1
  if %errorlevel%==0 set "PY_CMD=python"
)

if not defined PY_CMD (
  echo [错误] 未检测到 Python 3.11+。请先安装 Python 3.11 或 3.12（安装时勾选 Add Python to PATH）。
  pause
  exit /b 1
)

echo [1/3] 使用 %PY_CMD% 检查并创建 .venv 虚拟环境...
if not exist ".venv\Scripts\python.exe" (
  %PY_CMD% -m venv .venv
  if errorlevel 1 (
    echo [错误] 创建 .venv 失败。
    pause
    exit /b 1
  )
)

echo [2/3] 安装核心依赖包（requirements.txt）...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 (
  echo [错误] 依赖安装失败，请检查网络连接后重试。
  pause
  exit /b 1
)

echo [3/3] 正在创建带专属图标的桌面快捷方式...
powershell -NoProfile -ExecutionPolicy Bypass -Command "$root = (Get-Location).Path; $desktop = [Environment]::GetFolderPath('Desktop'); $lnk = Join-Path $desktop 'Infinity Workbench.lnk'; $ws = New-Object -ComObject WScript.Shell; $sc = $ws.CreateShortcut($lnk); $sc.TargetPath = Join-Path $root '启动 Infinity Workbench.cmd'; $sc.WorkingDirectory = $root; $sc.Description = 'Infinity Workbench - 本地合成生物学研发工作台'; $ico = Join-Path $root 'docs\assets\app.ico'; if (Test-Path $ico) { $sc.IconLocation = ($ico + ',0') }; $sc.Save(); Write-Host ('已创建桌面快捷方式: ' + $lnk)"
if errorlevel 1 (
  echo [警告] 桌面快捷方式创建遇到问题，你仍可直接双击本目录下的 "启动 Infinity Workbench.cmd" 启动。
)

echo.
echo ============================================================
echo   部署完成！现在可以双击桌面的 "Infinity Workbench" 图标启动！
echo ============================================================
pause
exit /b 0
