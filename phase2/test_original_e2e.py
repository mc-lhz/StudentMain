# 原版教师端 + 原版学生端端到端回归测试
import subprocess, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def main():
    cmd = [sys.executable, str(HERE / "run_original_e2e.py"), "--timeout", "45"]
    print("[test] " + " ".join(cmd), flush=True)
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(r.stdout, end="", flush=True)
    if r.stderr:
        print(r.stderr, file=sys.stderr, end="", flush=True)
    ok = r.returncode == 0 and "RESULT=E2E_OK" in r.stdout
    print("RESULT=" + ("TEST_PASS" if ok else "TEST_FAIL"), flush=True)
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
