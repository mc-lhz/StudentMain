# 挂起启动 TeacherMain，先用 WriteProcessMemory 修补媒体代码，再恢复线程。
import ctypes, ctypes.wintypes as wt, sys, os

DEFAULT_EXE = r"F:\Reverse\reverse\work\teacher_installed\TeacherMain.exe"
DEFAULT_CWD = r"F:\Reverse\reverse\work\teacher_installed"


class STARTUPINFOW(ctypes.Structure):
    _fields_ = [("cb", wt.DWORD), ("lpReserved", wt.LPWSTR), ("lpDesktop", wt.LPWSTR), ("lpTitle", wt.LPWSTR),
                ("dwX", wt.DWORD), ("dwY", wt.DWORD), ("dwXSize", wt.DWORD), ("dwYSize", wt.DWORD),
                ("dwXCountChars", wt.DWORD), ("dwYCountChars", wt.DWORD), ("dwFillAttribute", wt.DWORD), ("dwFlags", wt.DWORD),
                ("wShowWindow", wt.WORD), ("cbReserved2", wt.WORD), ("lpReserved2", ctypes.POINTER(wt.BYTE)),
                ("hStdInput", wt.HANDLE), ("hStdOutput", wt.HANDLE), ("hStdError", wt.HANDLE)]


class PROCESS_INFORMATION(ctypes.Structure):
    _fields_ = [("hProcess", wt.HANDLE), ("hThread", wt.HANDLE), ("dwProcessId", wt.DWORD), ("dwThreadId", wt.DWORD)]


def launch_teacher_patched(exe=DEFAULT_EXE, cwd=DEFAULT_CWD):
    k = ctypes.WinDLL("kernel32", use_last_error=True)
    si = STARTUPINFOW()
    pi = PROCESS_INFORMATION()
    si.cb = ctypes.sizeof(si)
    if not k.CreateProcessW(exe, None, None, None, False, 0x00000004, None, cwd, ctypes.byref(si), ctypes.byref(pi)):
        raise ctypes.WinError(ctypes.get_last_error())
    try:
        base = 0x400000
        patches = [
            (0xCA2D2, bytes.fromhex("7460"), bytes.fromhex("9090")),
            (0xCB553, bytes.fromhex("0F841F030000"), bytes.fromhex("909090909090")),
            (0xCAD05, bytes.fromhex("8B87B00000"), bytes.fromhex("E97701000090")),
        ]
        for rva, old, new in patches:
            addr = base + rva
            buf = ctypes.create_string_buffer(len(old))
            read = ctypes.c_size_t()
            if not k.ReadProcessMemory(pi.hProcess, ctypes.c_void_p(addr), buf, len(old), ctypes.byref(read)):
                raise ctypes.WinError(ctypes.get_last_error())
            if buf.raw not in (old, new):
                raise RuntimeError("unexpected bytes at RVA 0x%X: %s" % (rva, buf.raw.hex()))
            if buf.raw == old:
                written = ctypes.c_size_t()
                if not k.WriteProcessMemory(pi.hProcess, ctypes.c_void_p(addr), new, len(new), ctypes.byref(written)):
                    raise ctypes.WinError(ctypes.get_last_error())
        k.FlushInstructionCache(pi.hProcess, None, 0)
        if k.ResumeThread(pi.hThread) == 0xFFFFFFFF:
            raise ctypes.WinError(ctypes.get_last_error())
        return pi.dwProcessId
    except Exception:
        k.TerminateProcess(pi.hProcess, 1)
        raise
    finally:
        k.CloseHandle(pi.hThread)
        k.CloseHandle(pi.hProcess)


if __name__ == "__main__":
    exe = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_EXE
    cwd = sys.argv[2] if len(sys.argv) > 2 else os.path.dirname(exe)
    print("PID=%d" % launch_teacher_patched(exe, cwd))
