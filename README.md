# Offline Game Revival — Student Client Restoration (TopDomain e-Learning Class V6.0)

将已停止服务的电子教室学生客户端还原为可离线运行的“纪念版”。

## 目标
- 安装后冷启动，无网络、无管理员权限、无额外 PC、无运行时注入即可完整播放；
- 教师端使用 Python 3.7（兼容 Win7，不安装服务/驱动，不污染环境）搭建模拟端，支持显示学生屏幕、选择时机屏幕广播、查看学生连接状态；
- 学生端使用 Python 3.7/3.9 实现：连接教师端、弹出可缩放窗口显示老师画面、将本地屏幕作为学生画面回传；
- 通过修改配置文件 / hosts / IP 别名，使客户端连接到本地 Python 教师端。

## 当前状态

- Python 纪念版：纯标准库、无服务/驱动，已端到端验证；
- **原版客户端：`TeacherMain.exe` + `StudentMain.exe` 已同机完成发现、上线和成员列表展示**；
- 原版一键回归：`python phase2\run_original_e2e.py`；
- 详细结论：`docs/PHASE5_original_teacher_student_e2e.md`。

## 目录结构
- `python_teacher/teacher_server.py` — Python 教师端（TCP 控制面 8090 + UDP 媒体面 9090）
- `python_student/student_client.py` — Python 学生客户端（tkinter GUI + ctypes 截屏 + UDP 回传）
- `phase2/test_*.py` — 握手/媒体/全流程测试脚本
- `phase2/run_original_e2e.py` — 原版教师端 + 原版学生端一键回归
- `docs/REDIRECT_SCHEME.md` — 注册表 / IP 重定向方案
- `docs/PROTOCOL_ALIGNMENT.md` — 原版真实协议与 Python 纪念版协议
- `docs/PHASE5_original_teacher_student_e2e.md` — 原版端到端最终报告
- `phase2/STATIC_ANALYSIS_REPORT.md` — IDA 静态分析报告

## 原版软件文件（从 3H3jiyudianzijiaoshi2016.rar 解压）

| 文件 | 说明 |
|------|------|
| `extracted_student/student.exe` | 原版学生客户端主程序 (17MB, AutoIt 编写, UPX 壳, ProductVersion 6.2.7.13488) |
| `extracted_student/teacher.exe` | 原版教师端主程序 (25MB) |
| `extracted_student/破解文件/TeacherMain.exe` | 破解版教师端 (6.3MB) |

原版客户端早期因缺少 `LanguageID` 崩溃；补齐注册表、教师端资源和同机发现/媒体补丁后，原版教师端与原版学生端已完成端到端互联。详见 `docs/PHASE5_original_teacher_student_e2e.md`。

## 原版端到端快速开始
```powershell
cd F:\Reverse\reverse\reverse_analysis
python phase2\run_original_e2e.py
```

成功时输出 `RESULT=E2E_OK`，并生成教师端在线截图。默认测试结束会清理双方进程；如需保留界面：

```powershell
python phase2\run_original_e2e.py --keep-running
```

## Python 纪念版快速开始
```cmd
:: 1. 启动教师端
set TEACHER_CONTROL_HOST=0.0.0.0
set TEACHER_CONTROL_PORT=8090
set TEACHER_MEDIA_PORT=9090
python python_teacher\teacher_server.py

:: 2. 应用注册表重定向（学生客户端连 127.0.0.1:8090）
reg add "HKCU\Software\TopDomain\e-Learning Class V6.0" /v ComlayerAddress /t REG_SZ /d 127.0.0.1 /f
reg add "HKCU\Software\TopDomain\e-Learning Class V6.0" /v ComlayerPort /t REG_DWORD /d 8090 /f

:: 3. 启动学生客户端
set TEACHER_HOST=127.0.0.1
set CONTROL_PORT=8090
set LOCAL_MEDIA_PORT=9100
python python_student\student_client.py

:: 4. 教师端控制台执行 broadcast on 开始推流，list 查看学生状态
```
