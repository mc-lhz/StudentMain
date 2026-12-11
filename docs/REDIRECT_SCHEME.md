# 注册表 / IP 重定向方案 — 使学生客户端连接 Python 教师端
#
# 原客户端从注册表读取服务器地址：
#   HKLM/HKCU\Software\TopDomain\e-Learning Class V6.0
#     ComlayerAddress   -> 控制面服务器 IP
#     ComlayerPort      -> 控制面端口
#     SetWebPort        -> Web 端口
#     ProxyServer       -> 代理服务器
#
# 重定向目标：Python 教师端 (127.0.0.1:8090 控制面, 9090 媒体面)
#
# 无需安装服务/驱动，不污染环境。仅写当前用户注册表 + hosts。
# 适用于 Win7 + Python 3.7/3.9。

# ============================================================
# 方案 A：修改注册表（推荐，最直接）
# ============================================================
# 保存为 redirect_reg.bat，双击运行即可（无需管理员，写 HKCU）
@echo off
setlocal
reg add "HKCU\Software\TopDomain\e-Learning Class V6.0" /v ComlayerAddress /t REG_SZ /d 127.0.0.1 /f
reg add "HKCU\Software\TopDomain\e-Learning Class V6.0" /v ComlayerPort /t REG_DWORD /d 8090 /f
reg add "HKCU\Software\TopDomain\e-Learning Class V6.0" /v SetWebPort /t REG_DWORD /d 8090 /f
reg add "HKCU\Software\TopDomain\e-Learning Class V6.0" /v ProxyServer /t REG_SZ /d 127.0.0.1:8090 /f
reg add "HKCU\Software\TopDomain\e-Learning Class V6.0" /v AutoLogin /t REG_DWORD /d 0 /f
echo 已将学生客户端服务器地址重定向到 127.0.0.1:8090
pause

# ============================================================
# 方案 B：Python 脚本修改注册表（可在 Python 教师端启动时自动执行）
# ============================================================
# 保存为 set_registry.py，用 Python 3.7/3.9 运行

import _winreg  # Python 2
# Python 3 使用 winreg：
try:
    import winreg
except ImportError:
    import _winreg as winreg

REG_PATH = r"Software\TopDomain\e-Learning Class V6.0"

def set_reg():
    try:
        key = winreg.CreateKey(winreg.HKEY_CURRENT_USER, REG_PATH)
        winreg.SetValueEx(key, "ComlayerAddress", 0, winreg.REG_SZ, "127.0.0.1")
        winreg.SetValueEx(key, "ComlayerPort", 0, winreg.REG_DWORD, 8090)
        winreg.SetValueEx(key, "SetWebPort", 0, winreg.REG_DWORD, 8090)
        winreg.SetValueEx(key, "ProxyServer", 0, winreg.REG_SZ, "127.0.0.1:8090")
        winreg.SetValueEx(key, "AutoLogin", 0, winreg.REG_DWORD, 0)
        winreg.CloseKey(key)
        print("[OK] 注册表已重定向到 127.0.0.1:8090")
    except Exception as e:
        print("[ERR] 注册表写入失败: {}".format(e))

if __name__ == "__main__":
    set_reg()

# ============================================================
# 方案 C：hosts 文件重定向（若客户端使用域名而非 IP）
# ============================================================
# 若客户端通过域名（如 teacher.mythware.com）连接，可在 hosts 中映射：
#   127.0.0.1  teacher.mythware.com
# hosts 路径：C:\Windows\System32\drivers\etc\hosts（需管理员）
#
# 由于静态分析显示客户端使用注册表 ComlayerAddress（IP 直接），
# hosts 方案为备选，仅在客户端使用域名时生效。

# ============================================================
# 方案 D：IP 别名（网卡绑定多个 IP）
# ============================================================
# 若客户端硬编码连接某固定 IP（如组播 224.x.x.x 或特定教师 IP），
# 可在本机网卡绑定该 IP 的别名，使流量送到本机 Python 教师端：
#   netsh interface ip add address "本地连接" 192.168.x.x 255.255.255.0
#
# 静态分析未发现硬编码单播服务器 IP（仅组播发现 IP），
# 因此 IP 别名为备选，主要场景是组播探测拦截。

# ============================================================
# 验证步骤
# ============================================================
# 1. 启动 Python 教师端：
#      set TEACHER_CONTROL_HOST=0.0.0.0
#      set TEACHER_CONTROL_PORT=8090
#      set TEACHER_MEDIA_PORT=9090
#      python python_teacher\teacher_server.py
# 2. 应用注册表重定向（运行 redirect_reg.bat 或 set_registry.py）
# 3. 启动原版 StudentMain.exe（断网，冷启动）
# 4. 观察登录屏（若渲染完整 = 本地资源齐全，仅登录层被重定向）
# 5. 在教师端控制台执行：broadcast on（向学生推流）
# 6. 学生端应弹出可缩放窗口显示老师画面
# 7. 学生端屏幕画面应回传到教师端（控制台 list 可查看连接状态）
