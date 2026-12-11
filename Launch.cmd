@echo off
cd /d "%~dp0"
set "PY=%USERPROFILE%\MarketAnalytics-Research\.venv\Scripts\python.exe"
if not exist "%PY%" (echo Existing Python environment not found. & pause & exit /b 1)
"%PY%" -m streamlit run app.py --server.address 127.0.0.1 --server.port 8501
pause
