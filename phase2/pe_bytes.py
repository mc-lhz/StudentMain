# RVA <-> 文件偏移 转换并 dump 字节，用于制定 exe 补丁
import struct, sys

def load(path):
    data = open(path, "rb").read()
    e = struct.unpack_from("<I", data, 0x3C)[0]
    coff = e + 4
    nsec, = struct.unpack_from("<H", data, coff + 2)
    optsize, = struct.unpack_from("<H", data, coff + 16)
    opt = coff + 20
    ib, = struct.unpack_from("<I", data, opt + 28)
    sec = opt + optsize
    secs = []
    for i in range(nsec):
        o = sec + i * 40
        name = data[o:o+8].rstrip(b"\0").decode("latin-1")
        vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", data, o + 8)
        secs.append((name, vaddr, vsize, rawptr, rawsize))
    return data, ib, secs

def rva2off(secs, rva):
    for name, vaddr, vsize, rawptr, rawsize in secs:
        if vaddr <= rva < vaddr + max(vsize, rawsize):
            return rawptr + (rva - vaddr), name
    return None, None

if __name__ == "__main__":
    path = sys.argv[1]
    rva = int(sys.argv[2], 16)
    n = int(sys.argv[3]) if len(sys.argv) > 3 else 48
    data, ib, secs = load(path)
    print("ImageBase=0x%X" % ib)
    for name, vaddr, vsize, rawptr, rawsize in secs:
        print("  sec %-8s vaddr=0x%08X vsize=0x%X raw=0x%X size=0x%X" % (name, vaddr, vsize, rawptr, rawsize))
    off, name = rva2off(secs, rva)
    print("\nRVA 0x%X -> off 0x%X in %s" % (rva, off, name))
    chunk = data[off:off+n]
    print("bytes:", " ".join("%02X" % b for b in chunk))
