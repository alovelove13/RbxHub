@echo off
REM RbxHub - ทางสำรอง (ปกติเปิดผ่าน Shortcut "RbxHub" จะไม่มีหน้าต่างดำเลย)
REM ถ้ารันไฟล์นี้ตรงๆ จะขอ Admin แล้วเปิดด้วย pythonw (ไม่มี console ค้าง)

net session >nul 2>&1
if %errorlevel% neq 0 (
    powershell -NoProfile -WindowStyle Hidden -Command "Start-Process -FilePath '%~f0' -Verb RunAs"
    exit /b
)

cd /d "%~dp0"
start "" pythonw "%~dp0hub.py"
exit /b
