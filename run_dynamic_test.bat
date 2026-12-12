@echo off
cd /d F:\Reverse\reverse\reverse_analysis

taskkill /f /im python.exe >nul 2>&1
taskkill /f /im StudentMain.exe >nul 2>&1
timeout /t 1 >nul

del teacher_dynamic_test.log 2>nul

start "Teacher" /b cmd /c "F:\Python3.9\python.exe python_teacher\teacher_server.py --no-console > teacher_dynamic_test.log 2>&1"
timeout /t 3 >nul

cd /d F:\Reverse\reverse\studentmain
start "StudentMain" /b .\StudentMain.exe
timeout /t 10 >nul

tasklist /fi "imagename eq StudentMain.exe" >nul 2>&1
if errorlevel 1 (
    echo RESULT: StudentMain has exited
) else (
    echo RESULT: StudentMain is still running
)

echo === Teacher log ===
type teacher_dynamic_test.log

taskkill /f /im python.exe >nul 2>&1

echo === Test finished ===
