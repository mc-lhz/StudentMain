# 轻量 PE 导入表解析（无第三方依赖）：列出依赖 DLL 与导入函数，并检查文件是否就位
import struct, os, sys

def read_pe(path):
    with open(path, "rb") as f:
        data = f.read()
    if data[:2] != b"MZ":
        raise ValueError("not PE")
    e_lfanew = struct.unpack_from("<I", data, 0x3C)[0]
    if data[e_lfanew:e_lfanew+4] != b"PE\0\0":
        raise ValueError("no PE sig")
    coff = e_lfanew + 4
    machine, nsec, _, _, _, optsize, chars = struct.unpack_from("<HHIIIHH", data, coff)
    opt = coff + 20
    magic = struct.unpack_from("<H", data, opt)[0]
    is64 = magic == 0x20B
    ddir = opt + (112 if is64 else 96)
    imp_rva, imp_size = struct.unpack_from("<II", data, ddir + 8)
    # sections
    sec = opt + optsize
    sections = []
    for i in range(nsec):
        off = sec + i * 40
        name = data[off:off+8].rstrip(b"\0").decode("latin-1")
        vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", data, off + 8)
        sections.append((name, vaddr, vsize, rawptr, rawsize))
    def rva2off(rva):
        for name, vaddr, vsize, rawptr, rawsize in sections:
            if vaddr <= rva < vaddr + max(vsize, rawsize):
                return rawptr + (rva - vaddr)
        return None
    dlls = []
    if imp_rva:
        o = rva2off(imp_rva)
        while o and o + 20 <= len(data):
            ilt, ts, fwd, name_rva, iat = struct.unpack_from("<IIIII", data, o)
            if name_rva == 0:
                break
            no = rva2off(name_rva)
            if no is None:
                break
            end = data.find(b"\0", no)
            dll = data[no:end].decode("latin-1")
            funcs = []
            t = rva2off(ilt or iat)
            if t:
                step = 8 if is64 else 4
                fmt = "<Q" if is64 else "<I"
                ordflag = (1 << 63) if is64 else (1 << 31)
                while True:
                    v = struct.unpack_from(fmt, data, t)[0]
                    if v == 0:
                        break
                    if v & ordflag:
                        funcs.append("#%d" % (v & 0xFFFF))
                    else:
                        fo = rva2off(v & 0x7FFFFFFF if not is64 else v)
                        if fo:
                            funcs.append(data[fo+2:data.find(b"\0", fo+2)].decode("latin-1"))
                    t += step
            dlls.append((dll, funcs))
            o += 20
    return dlls

if __name__ == "__main__":
    exe = sys.argv[1] if len(sys.argv) > 1 else r"F:\Reverse\reverse\studentmain\StudentMain.exe"
    base = os.path.dirname(exe)
    dlls = read_pe(exe)
    print("== %s ==" % exe)
    print("依赖 DLL 数: %d" % len(dlls))
    missing = []
    for dll, funcs in sorted(dlls):
        present = os.path.exists(os.path.join(base, dll))
        syst = os.path.exists(os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", dll))
        flag = "LOCAL" if present else ("SYS" if syst else "MISSING")
        if flag == "MISSING":
            missing.append(dll)
        print("%-28s %-8s funcs=%d" % (dll, flag, len(funcs)))
    print("\n缺失 DLL: %s" % (missing or "无"))
