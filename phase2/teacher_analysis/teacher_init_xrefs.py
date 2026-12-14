"""IDA 9.x IDAPython：定位 TeacherMain.exe 初始化失败相关字符串与调用点。"""
import os
import ida_auto
import ida_bytes
import ida_funcs
import ida_idaapi
import ida_kernwin
import ida_name
import ida_nalt
import idautils
import idc

OUT = r"F:\Reverse\reverse\reverse_analysis\phase2\teacher_analysis\teacher_init_xrefs.txt"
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
    "Wks", "Open.dat", "TDUninst.dat", "Predefine.xml",
]


def string_text(ea):
    raw = ida_bytes.get_strlit_contents(ea, -1, 0)
    if raw is None:
        return ""
    try:
        return raw.decode("utf-8", "replace")
    except Exception:
        return raw.decode("latin-1", "replace")


def main():
    ida_auto.auto_wait()
    lines = []
    lines.append("TeacherMain.exe initialization checkpoints")
    lines.append("Input: %s" % ida_nalt.get_input_file_path())
    lines.append("ImageBase: 0x%08X" % ida_nalt.get_imagebase())
    all_strings = []
    for s in idautils.Strings():
        try:
            txt = string_text(s.ea)
        except Exception:
            continue
        all_strings.append((s.ea, txt))
    lines.append("STRING_COUNT %d" % len(all_strings))
    for key in KEYS:
        hits = [(ea, txt) for ea, txt in all_strings if key.lower() in txt.lower()]
        lines.append("\nKEY %s hits=%d" % (key, len(hits)))
        for ea, txt in hits[:30]:
            lines.append("  string EA=0x%08X name=%s text=%r" % (ea, ida_name.get_name(ea), txt))
            for xr in idautils.XrefsTo(ea):
                func = ida_funcs.get_func(xr.frm)
                lines.append("    xref=0x%08X func=0x%08X (%s) type=%d insn=%s" % (
                    xr.frm, func.start_ea if func else ida_idaapi.BADADDR,
                    ida_funcs.get_func_name(func.start_ea) if func else "<none>", xr.type,
                    idc.generate_disasm_line(xr.frm, 0)))
                # 输出引用点前后若干条指令，便于查看判断分支
                p = xr.frm
                for _ in range(6):
                    p = idc.next_head(p, ida_idaapi.BADADDR)
                    if p == ida_idaapi.BADADDR:
                        break
                    lines.append("      + 0x%08X %s" % (p, idc.generate_disasm_line(p, 0)))
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    ida_kernwin.msg("teacher xrefs written: %s\n" % OUT)
    idc.qexit(0)


main()
