@echo off
chcp 65001 >nul
setlocal EnableExtensions
cd /d "%~dp0"

if not exist ".venv\Scripts\pythonw.exe" (
  echo [Infinity Workbench] 未检测到本地虚拟环境 .venv。
  echo 即将调用 "一键部署与桌面快捷方式.cmd" 为你自动配置环境并生成带图标的桌面快捷方式...
  call "%~dp0一键部署与桌面快捷方式.cmd"
  if errorlevel 1 exit /b 1
)

powershell -NoProfile -ExecutionPolicy Bypass -Command "$c = New-Object System.Net.Sockets.TcpClient; try { $iar = $c.BeginConnect('127.0.0.1', 8501, $null, $null); if ($iar.AsyncWaitHandle.WaitOne(400, $false)) { $c.EndConnect($iar); exit 0 } else { exit 1 } } catch { exit 1 } finally { $c.Close() }"
if %errorlevel%==0 (
  start "" "http://127.0.0.1:8501"
  exit /b 0
)

start "Infinity Workbench Server" /min ".venv\Scripts\pythonw.exe" -m streamlit run app.py --server.port 8501 --server.address 127.0.0.1 --server.headless true --server.fileWatcherType none --browser.gatherUsageStats false

powershell -NoProfile -ExecutionPolicy Bypass -Command "for ($i=0; $i -lt 40; $i++) { Start-Sleep -Milliseconds 500; $c = New-Object System.Net.Sockets.TcpClient; try { $iar = $c.BeginConnect('127.0.0.1', 8501, $null, $null); if ($iar.AsyncWaitHandle.WaitOne(300, $false)) { $c.EndConnect($iar); $c.Close(); exit 0 } } catch {} finally { $c.Close() } }"
start "" "http://127.0.0.1:8501"
exit /b 0
