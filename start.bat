@echo on
cd /d D:\college_admission_system\college_admission_system
call venv\Scripts\activate.bat
if errorlevel 1 (
    echo venv activation failed!
    pause
    exit /b 1
)
python start_server.py
pause
