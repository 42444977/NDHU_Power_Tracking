@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo [1/3] 建立 Python 虛擬環境...
python -m venv .venv || (echo 找不到 python，請先安裝 Python 3.9 以上並勾選 Add to PATH & pause & exit /b 1)
echo [2/3] 安裝套件...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
echo [3/3] 下載 Chromium 瀏覽器...
".venv\Scripts\python.exe" -m playwright install chromium
echo.
echo 安裝完成！接著請編輯 .env 填入密碼和 Webhook 網址，再執行 test.bat 測試。
pause
