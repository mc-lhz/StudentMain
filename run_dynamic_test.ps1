# 动态验证脚本：教师端 + 原版 StudentMain
$ErrorActionPreference = "Continue"

# 1. 清理残留进程
Get-Process python -ErrorAction SilentlyContinue | Stop-Process -Force
Get-Process StudentMain -ErrorAction SilentlyContinue | Stop-Process -Force
Start-Sleep -Seconds 1

$logPath = "F:\Reverse\reverse\reverse_analysis\teacher_dynamic_test.log"
$errPath = "F:\Reverse\reverse\reverse_analysis\teacher_dynamic_test.err"
if (Test-Path $logPath) { Remove-Item $logPath }
if (Test-Path $errPath) { Remove-Item $errPath }

# 2. 启动教师端（--no-console，输出重定向到日志文件）
$teacherProc = Start-Process F:\Python3.9\python.exe -ArgumentList "python_teacher\teacher_server.py --no-console" -WorkingDirectory "F:\Reverse\reverse\reverse_analysis" -RedirectStandardOutput $logPath -RedirectStandardError $errPath -WindowStyle Hidden -PassThru
Write-Host "Teacher PID: $($teacherProc.Id)"
Start-Sleep -Seconds 3

# 3. 运行原版客户端
$studentProc = Start-Process "F:\Reverse\reverse\studentmain\StudentMain.exe" -WorkingDirectory "F:\Reverse\reverse\studentmain" -WindowStyle Normal -PassThru
Write-Host "StudentMain PID: $($studentProc.Id)"
Start-Sleep -Seconds 10

# 4. 检查 StudentMain 是否还在运行
try {
    $p = Get-Process -Id $studentProc.Id -ErrorAction Stop
    Write-Host "RESULT: StudentMain is still running (PID $($p.Id))"
} catch {
    Write-Host "RESULT: StudentMain has exited"
}

# 5. 读取教师端日志
Write-Host "=== Teacher log ==="
if (Test-Path $logPath) {
    Get-Content $logPath -Encoding Default
} else {
    Write-Host "(no log file)"
}

# 6. 清理教师端
Stop-Process -Id $teacherProc.Id -Force -ErrorAction SilentlyContinue
Write-Host "=== Test finished ==="
