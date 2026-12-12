# Offline Game Revival — Student Client Restoration (TopDomain e-Learning Class V6.0)

将已停止服务的电子教室学生客户端还原为可离线运行的“纪念版”。

## 目标
- 安装后冷启动，无网络、无管理员权限、无额外 PC、无运行时注入即可完整播放；
- 教师端使用 Python 3.7（兼容 Win7，不安装服务/驱动，不污染环境）搭建模拟端，支持显示学生屏幕、选择时机屏幕广播、查看学生连接状态；
- 学生端使用 Python 3.7/3.9 实现：连接教师端、弹出可缩放窗口显示老师画面、将本地屏幕作为学生画面回传；
- 通过修改配置文件 / hosts / IP 别名，使客户端连接到本地 Python 教师端。

## 目录结构
- `python_teacher/teacher_server.py` — Python 教师端（TCP 控制面 8090 + UDP 媒体面 9090）
- `python_student/student_client.py` — Python 学生客户端（tkinter GUI + ctypes 截屏 + UDP 回传）
- `phase2/test_*.py` — 握手/媒体/全流程测试脚本
- `docs/REDIRECT_SCHEME.md` — 注册表 / IP 重定向方案
- `docs/PROTOCOL_ALIGNMENT.md` — 协议帧格式与消息类型对齐文档
- `phase2/STATIC_ANALYSIS_REPORT.md` — IDA 静态分析报告

## 原版软件文件（从 3H3jiyudianzijiaoshi2016.rar 解压）

| 文件 | 说明 |
|------|------|
| `extracted_student/student.exe` | 原版学生客户端主程序 (17MB, AutoIt 编写, UPX 壳, ProductVersion 6.2.7.13488) |
| `extracted_student/teacher.exe` | 原版教师端主程序 (25MB) |
| `extracted_student/破解文件/TeacherMain.exe` | 破解版教师端 (6.3MB) |

原版客户端在当前环境下无法正常冷启动（缺驱动/权限，退出码 0xC0000005），需在具备完整 Mythware 驱动环境的 VM 中以管理员身份运行，并应用注册表重定向（见 `docs/REDIRECT_SCHEME.md`）。

## 快速开始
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
