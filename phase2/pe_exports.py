# 解析 DLL 导出表，查找指定导出名（默认 ElcGetString）
import struct, os, sys

def exports(path):
    with open(path, "rb") as f:
        data = f.read()
    if data[:2] != b"MZ":
        return []
    e = struct.unpack_from("<I", data, 0x3C)[0]
    if data[e:e+4] != b"PE\0\0":
        return []
    coff = e + 4
    machine, nsec, _, _, _, optsize, _ = struct.unpack_from("<HHIIIHH", data, coff)
    opt = coff + 20
    magic = struct.unpack_from("<H", data, opt)[0]
    is64 = magic == 0x20B
    ddir = opt + (112 if is64 else 96)
    exp_rva, exp_size = struct.unpack_from("<II", data, ddir)
    sec = opt + optsize
    sections = []
    for i in range(nsec):
        off = sec + i * 40
        vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", data, off + 8)
        sections.append((vaddr, vsize, rawptr, rawsize))
    def rva2off(rva):
        for vaddr, vsize, rawptr, rawsize in sections:
            if vaddr <= rva < vaddr + max(vsize, rawsize):
                return rawptr + (rva - vaddr)
        return None
    out = []
    if not exp_rva:
        return out
    o = rva2off(exp_rva)
    if o is None:
        return out
    n_names = struct.unpack_from("<I", data, o + 24)[0]
    names_rva = struct.unpack_from("<I", data, o + 32)[0]
    no = rva2off(names_rva)
    if no is None:
        return out
    for i in range(min(n_names, 20000)):
        nr = struct.unpack_from("<I", data, no + i * 4)[0]
        so = rva2off(nr)
        if so is None:
            continue
        end = data.find(b"\0", so)
        out.append(data[so:end].decode("latin-1"))
    return out

if __name__ == "__main__":
    base = r"F:\Reverse\reverse\work\studentmain"
    needle = sys.argv[1] if len(sys.argv) > 1 else "ElcGetString"
    for fn in sorted(os.listdir(base)):
        if not fn.lower().endswith(".dll"):
            continue
        p = os.path.join(base, fn)
        try:
            ex = exports(p)
        except Exception:
            continue
        hit = [x for x in ex if needle.lower() in x.lower()]
        if hit:
            print("%-32s exports=%d  HIT: %s" % (fn, len(ex), hit[:6]))
