"""IDA 9.x：直接扫描输入文件的 ASCII/UTF-16LE 字符串，再查 xref，避免 Strings() 漏掉宽字符串。"""
import os
import struct
import ida_auto
import ida_bytes
import ida_funcs
import ida_idaapi
import ida_kernwin
import ida_name
import ida_nalt
import idautils
import idc

INPUT = ida_nalt.get_input_file_path()
OUT = r"F:\Reverse\reverse\reverse_analysis\phase2\teacher_analysis\teacher_init_xrefs_raw.txt"
KEYS = [
    "Failed to initialize", "Failed to load Classroom Management",
    "LimitDate.dat", "Rockey2.dll", "IESLCRT.dll", "softdog", "keypro",
    "Feature.dat", "TeacherResEx.dll", "Skin.xml", "Resource.xml",
    "LanguageID", "GATESRV.exe", "WGlobalConfig.xml", "CustomButton.xml",
    "GetFileAttributesA", "GetFileAttributesW", "CreateFileA", "CreateFileW",
    "LoadLibraryA", "LoadLibraryW", "RegQueryValueExA", "RegQueryValueExW",
    "FindResourceA", "FindResourceW", "LoadResource", "SizeofResource",
    "GetModuleFileNameA", "GetModuleFileNameW", "OpenProcess",
    "CreateMutexA", "CreateMutexW", "GetLastError", "ExitProcess",
    "Wks", "Open.dat", "TDUninst.dat", "Predefine.xml", "CheckLegal",
    "Hasp", "License", "Init", "TeacherResEx", "TeacInfo",
]


def map_off(off):
    # 该 PE 的 .rsrc 文件偏移与 RVA 相差 0x4000；通用解析 PE 节表
    try:
        pe = struct.unpack_from("<I", DATA, 0x3C)[0]
        nsec = struct.unpack_from("<H", DATA, pe + 6)[0]
        optsize = struct.unpack_from("<H", DATA, pe + 20)[0]
        opt = pe + 24
        imagebase = struct.unpack_from("<I", DATA, opt + 28)[0]
        sec = opt + optsize
        for i in range(nsec):
            o = sec + i * 40
            vsize, vaddr, rawsize, rawptr = struct.unpack_from("<IIII", DATA, o + 8)
            if rawptr <= off < rawptr + rawsize:
                return imagebase + vaddr + (off - rawptr)
    except Exception:
        pass
    return ida_idaapi.BADADDR


def main():
    global DATA
    ida_auto.auto_wait()
    data = open(INPUT, "rb").read()
    DATA = data
    lines = ["TeacherMain raw-string xrefs", "Input: %s" % INPUT, "size=%d" % len(data)]
    for key in KEYS:
        found = []
        for enc in ("ascii", "utf-16le"):
            kb = key.encode(enc)
            start = 0
            while True:
                off = data.find(kb, start)
                if off < 0:
                    break
                found.append((off, enc))
                start = off + 1
                if len(found) >= 50:
                    break
        lines.append("\nKEY %s raw_hits=%d" % (key, len(found)))
        for off, enc in found:
            ea = map_off(off)
            lines.append("  raw off=0x%X enc=%s EA=0x%08X" % (off, enc, ea))
            if ea == ida_idaapi.BADADDR:
                continue
            # 若命中宽字符串中间，规整到字符串起点
            sea = ea
            try:
                if ida_bytes.is_wide(sea):
                    while sea > ea - 0x200 and ida_bytes.is_wide(sea - 2):
                        sea -= 2
            except Exception:
                pass
            xcount = 0
            for xr in idautils.XrefsTo(sea):
                xcount += 1
                func = ida_funcs.get_func(xr.frm)
                lines.append("    xref=0x%08X func=0x%08X (%s) type=%d insn=%s" % (
                    xr.frm, func.start_ea if func else ida_idaapi.BADADDR,
                    ida_funcs.get_func_name(func.start_ea) if func else "<none>",
                    xr.type, idc.generate_disasm_line(xr.frm, 0)))
                p = xr.frm
                for _ in range(10):
                    p = idc.next_head(p, ida_idaapi.BADADDR)
                    if p == ida_idaapi.BADADDR:
                        break
                    lines.append("      + 0x%08X %s" % (p, idc.generate_disasm_line(p, 0)))
            if xcount == 0:
                lines.append("    (no xrefs to string start 0x%08X)" % sea)
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    ida_kernwin.msg("raw xrefs written: %s\n" % OUT)
    idc.qexit(0)


main()
