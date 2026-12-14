# 原版 TeacherMain.exe + StudentMain.exe 同机端到端回归（纯标准库，无 Frida）
import argparse, ctypes, json, os, subprocess, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
from auto_fill_account import windows_of, children, find_pid, u, WM_SETTEXT, BM_CLICK
from launch_teacher_patched import launch_teacher_patched
from patch_original_clients import apply_all
from teacher_member_state import member_count

DEFAULT_STUDENT_DIR = ROOT.parent / "work" / "studentmain"
DEFAULT_TEACHER_DIR = ROOT.parent / "work" / "teacher_installed"
LANG_KEY = r"HKLM\Software\WOW6432Node\TopDomain\e-Learning Class V6.0"


def reg_add(key, name, kind, value):
    r = subprocess.run(["reg", "add", key, "/v", name, "/t", kind, "/d", str(value), "/f"],
                       capture_output=True, timeout=15)
    if r.returncode != 0:
        raise RuntimeError("reg add failed: %s %s %s" % (key, name, r.stderr.decode("gbk", "replace")))


def ensure_environment(teacher_dir):
    reg_add(LANG_KEY, "RootDirectory", "REG_SZ", teacher_dir)
    reg_add(LANG_KEY, "LanguageID", "REG_DWORD", 2052)
    reg_add(LANG_KEY, "ComlayerAddress", "REG_SZ", "127.0.0.1")
    reg_add(LANG_KEY, "ComlayerPort", "REG_DWORD", 8090)
    reg_add(LANG_KEY, "AutoLogin", "REG_DWORD", 1)
    hkcu = r"HKCU\Software\TopDomain\e-Learning Class V6.0"
    reg_add(hkcu, "RootDirectory", "REG_SZ", teacher_dir)
    reg_add(hkcu, "LanguageID", "REG_DWORD", 2052)
    reg_add(hkcu, "ComlayerAddress", "REG_SZ", "127.0.0.1")
    reg_add(hkcu, "ComlayerPort", "REG_DWORD", 8090)
    reg_add(hkcu, "AutoLogin", "REG_DWORD", 1)
    reg_add(r"HKCU\Software\TopDomain\e-Learning Class\Student", "AutoLogin", "REG_DWORD", 1)
    limit = Path(os.environ.get("PUBLIC", r"C:\Users\Public")) / "Wks" / "LimitDate.dat"
    limit.parent.mkdir(parents=True, exist_ok=True)
    if not limit.exists():
        limit.write_bytes(b"")


def kill(name):
    subprocess.run(["taskkill", "/F", "/IM", name], capture_output=True)
    time.sleep(0.5)


def wait_until(fn, timeout, interval=0.25):
    deadline = time.time() + timeout
    last = None
    while time.time() < deadline:
        try:
            last = fn()
            if last:
                return last
        except Exception as exc:
            last = exc
        time.sleep(interval)
    return last if isinstance(last, Exception) else False


def init_teacher(pid, timeout=30):
    def step():
        if not find_pid("TeacherMain.exe"):
            raise RuntimeError("TeacherMain exited during initialization")
        visible = [w for w in windows_of(pid) if w["vis"]]
        kid_map = [(w, children(w["hwnd"])) for w in visible]
        # 演示版对话框优先于后面的主窗口。
        for w, kids in kid_map:
            demo = next((k for k in kids if k["cls"].lower() == "button" and k["id"] == 1357), None)
            if demo:
                u.SendMessageW(demo["hwnd"], BM_CLICK, 0, 0)
                return "demo-selected"
        for w, kids in kid_map:
            edits = [k for k in kids if k["cls"].lower() == "edit" and k["vis"]]
            if len(edits) >= 3:
                values = ["admin", "123456", "123456"]
                for e, value in zip(edits[:3], values):
                    u.SendMessageW(e["hwnd"], WM_SETTEXT, 0, value)
                ok = next((k for k in kids if k["cls"].lower() == "button" and k["id"] == 1), None)
                if ok:
                    u.SendMessageW(ok["hwnd"], BM_CLICK, 0, 0)
                    return "account-submitted"
        for w, kids in kid_map:
            if any(k["id"] == 34170 for k in kids):
                return "main-ready"
        return False
    state = wait_until(step, timeout)
    if isinstance(state, Exception):
        raise state
    # 账号提交后再等待演示版/主界面。
    if state == "account-submitted":
        time.sleep(2.0)
        state = wait_until(step, timeout)
    if state == "demo-selected":
        time.sleep(2.0)
        state = wait_until(step, timeout)
    if state != "main-ready":
        raise RuntimeError("teacher initialization did not reach main window: %r" % (state,))


def wait_udp_port(pid, port, timeout=20):
    def probe():
        r = subprocess.run(["netstat", "-ano", "-p", "udp"], capture_output=True, text=True, encoding="mbcs", errors="replace")
        for line in r.stdout.splitlines():
            parts = line.split()
            if len(parts) >= 4 and parts[-1] == str(pid):
                local = parts[1]
                if local.endswith(":%d" % port):
                    return True
        return False
    return wait_until(probe, timeout, 0.25)


def capture_teacher(out):
    r = subprocess.run([sys.executable, str(HERE / "win_capture.py"), "TeacherMain.exe", str(out)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        raise RuntimeError("teacher capture failed: " + r.stderr)


def run(args):
    student_dir = Path(args.student_dir)
    teacher_dir = Path(args.teacher_dir)
    student_exe = student_dir / "StudentMain.exe"
    teacher_exe = teacher_dir / "TeacherMain.exe"
    if not student_exe.is_file() or not teacher_exe.is_file():
        raise RuntimeError("work copies not found: %s / %s" % (student_exe, teacher_exe))
    kill("TeacherMain.exe")
    kill("StudentMain.exe")
    apply_all(student_dir, teacher_dir)
    ensure_environment(teacher_dir)
    teacher_pid = launch_teacher_patched(str(teacher_exe), str(teacher_dir))
    print("[1/4] TeacherMain patched and launched, PID=%d" % teacher_pid, flush=True)
    init_teacher(teacher_pid, args.timeout)
    print("[2/4] teacher main window ready", flush=True)
    if not wait_udp_port(teacher_pid, 5512, args.timeout):
        raise RuntimeError("teacher UDP 5512 media thread not ready")
    time.sleep(4.0)
    student = subprocess.Popen([str(student_exe)], cwd=str(student_dir))
    print("[3/4] StudentMain launched, PID=%d" % student.pid, flush=True)
    state = wait_until(lambda: member_count(teacher_pid), args.timeout, 0.5)
    if isinstance(state, Exception):
        raise state
    if not state or state.get("member_count", 0) < 1:
        raise RuntimeError("student not present in teacher member map: %r" % (state,))
    time.sleep(2)
    if student.poll() is not None:
        raise RuntimeError("StudentMain exited, code=%s" % student.returncode)
    if not find_pid("TeacherMain.exe"):
        raise RuntimeError("TeacherMain exited after student connected")
    out = Path(args.screenshot)
    capture_teacher(out)
    result = {"ok": True, "teacher_pid": teacher_pid, "student_pid": student.pid,
              "member_state": state, "screenshot": str(out)}
    print(json.dumps(result, ensure_ascii=False, indent=2), flush=True)
    print("RESULT=E2E_OK", flush=True)
    if not args.keep_running:
        kill("StudentMain.exe")
        kill("TeacherMain.exe")
    return result


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--student-dir", default=str(DEFAULT_STUDENT_DIR))
    ap.add_argument("--teacher-dir", default=str(DEFAULT_TEACHER_DIR))
    ap.add_argument("--timeout", type=int, default=40)
    ap.add_argument("--screenshot", default=str(HERE / "original_e2e_result.png"))
    ap.add_argument("--keep-running", action="store_true")
    args = ap.parse_args()
    try:
        run(args)
    except Exception as exc:
        print("RESULT=E2E_FAILED")
        print(str(exc))
        kill("StudentMain.exe")
        kill("TeacherMain.exe")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
