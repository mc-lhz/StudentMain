# 直连 LibElcBaseUI.dll 测试 ElcGetString：确认资源表是否加载、key 形式如何匹配
import ctypes, os, sys

base = r"F:\Reverse\reverse\work\studentmain"
os.chdir(base)

dll_path = os.path.join(base, "LibElcBaseUI.dll")
print("loading", dll_path)
dll = ctypes.WinDLL(dll_path)
print("loaded ok")

fn = getattr(dll, "ElcGetString")
fn.restype = ctypes.c_void_p
fn.argtypes = [ctypes.c_wchar_p]

keys = [
    "S_WEBPAGE_BLOCK_PROMPT",
    "IDS_WEBPAGE_BLOCK_PROMPT",
    "WEBPAGE_BLOCK_PROMPT",
    "S_APP_NAME",
    "IDS_APP_NAME",
    "S_OK",
    "IDS_OK",
]
for k in keys:
    try:
        r = fn(k)
    except Exception as e:
        print("%-28s EXC %r" % (k, e))
        continue
    if not r:
        print("%-28s -> NULL" % k)
    else:
        try:
            s = ctypes.wstring_at(r)
            print("%-28s -> %r" % (k, s[:60]))
        except Exception as e:
            print("%-28s -> ptr=%s (read err %r)" % (k, hex(r), e))
