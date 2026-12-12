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
| StudentMain.exe 启动 | ⚠️ 启动后崩溃 | 退出码 3221225477 (0xC0000005) |
| 教师端收到 TCP 连接 | ❌ 未收到 | 日志中无任何学生连接记录 |
| 注册表重定向生效 | ❌ 无法验证 | 客户端在连接前即崩溃 |

## 结论

原版 `StudentMain.exe` 在当前环境下无法正常冷启动，退出码 `0xC0000005` (STATUS_ACCESS_VIOLATION)。这与任务文档中已知问题 #1 一致：

> 原版 StudentMain.exe 运行约 0.05 秒即退出（疑缺驱动/权限，与“不安装驱动”约束一致），已放弃强行运行，改用 Python 实现替代。

**原因推测**：原版客户端依赖特定驱动（如屏幕采集驱动、音频虚拟设备等）或管理员权限，在“不安装服务/驱动、无管理员权限”的约束下无法初始化，导致访问违例崩溃，未能建立与 Python 教师端的 TCP 连接。

**建议**：如需验证原版客户端动态行为，需在具备完整驱动环境的沙箱/VM 中以管理员身份运行，并应用注册表重定向。否则应继续使用 Python 教师端 + Python 学生客户端的纪念版方案。

## 后续可选
- 获取真实教师端用于协议对齐和端到端测试
- 在完整驱动环境的 VM 中验证原版客户端 + 注册表重定向
