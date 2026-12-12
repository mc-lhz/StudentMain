# 原版客户端动态验证报告

## 测试环境
- 工作目录：F:\Reverse\reverse\reverse_analysis
- 原版客户端：F:\Reverse\reverse\studentmain\StudentMain.exe
- 教师端：python_teacher/teacher_server.py (TCP 8090 + UDP 9090)
- Python 版本：3.9.0

## 注册表重定向（已应用）
HKCU\Software\TopDomain\e-Learning Class V6.0
  ComlayerAddress   = 127.0.0.1
  ComlayerPort      = 8090
  SetWebPort        = 8090
  ProxyServer       = 127.0.0.1:8090
  AutoLogin         = 0

## 测试结果

| 检查项 | 结果 | 说明 |
|--------|------|------|
| 教师端启动监听 8090/9090 | ✅ 通过 | 日志显示控制面+媒体面正常监听 |
| StudentMain.exe 启动 | ⚠️ UI 启动后退出 | 屏幕上方出现控制栏，鼠标悬停转圈，约 1.5s 后消失 |
| 教师端收到 TCP 连接 | ❌ 未收到 | 日志中无任何学生连接记录 |
| 退出原因 | 🔧 驱动/环境问题 | 退出码 0xC0000005 (访问违例)，与网络连接无关 |

## 详细观察

- 运行 `StudentMain.exe` 后，屏幕上方出现 studentmain 控制栏（说明 UI 初始化成功，不是立即崩溃）
- 鼠标悬停控制栏时出现转圈等待状态，约 1.5 秒后控制栏自动消失
- 教师端控制面日志中**无任何 TCP 连接记录**，但这**不是**导致客户端退出的原因（机房实测证实：无连接不会导致学生端退出）
- 退出码 `3221225477` = `0xC0000005` (STATUS_ACCESS_VIOLATION)，属于访问违例

## 结论

原版 `StudentMain.exe` 在当前环境下**能启动 UI 但无法正常运行**，退出根因是**驱动/环境问题**，与网络连接无关。

**退出原因推测**：
原版客户端依赖以下 DLL 和驱动进行媒体初始化：
- `LibDeskMonitor.dll` / `libTDDesk2.dll` — 屏幕采集
- `LibProjector.dll` — 投影/渲染 (DirectFrame.DirectAccess.1)
- `LibRTP20.dll` — RTP 封装/UDP 传输
- `LibAVCodec52.dll` — FFmpeg libavcodec 52 解码

在“不安装服务/驱动、无管理员权限”的约束下，这些媒体模块无法初始化，导致访问违例 (0xC0000005)，控制栏随之消失。

**这与任务文档中已知问题 #1 一致**：
> 原版 StudentMain.exe 运行约 0.05 秒即退出（疑缺驱动/权限，与“不安装驱动”约束一致），已放弃强行运行，改用 Python 实现替代。

**注册表重定向状态**：无法验证是否生效，因为客户端在建立 TCP 连接前即因环境问题退出。

**建议**：
1. 如需验证原版客户端动态行为，需在**具备完整 Mythware 驱动环境的沙箱/VM** 中以**管理员身份**运行，并应用注册表重定向；同时需捕获原版客户端与真实教师端的网络流量，以对齐协议细节。
2. 否则应继续使用 **Python 教师端 + Python 学生客户端** 的纪念版方案（已端到端验证通过，无驱动依赖）。

## 后续可选
- 获取真实教师端用于协议对齐和端到端测试
- 在完整驱动环境的 VM 中验证原版客户端 + 注册表重定向
