"""IDA 9.x：分析 LibBaseTrans.dll 发现事务与 CANC/OONC 报文处理。"""
import ida_auto
import ida_bytes
import ida_funcs
import ida_hexrays
import ida_idaapi
import ida_kernwin
import ida_name
import ida_nalt
import idautils
import idc
import struct

INPUT = ida_nalt.get_input_file_path()
OUT = r"F:\Reverse\reverse\reverse_analysis\phase2\teacher_analysis\libbasetrans_findteacher.txt"
DATA = open(INPUT, "rb").read()


def map_off(off):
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
    return ida_idaapi.BADADDR


def decompile_func(ea):
    f = ida_funcs.get_func(ea)
    if not f:
        return "<no func>"
    try:
        cf = ida_hexrays.decompile(f.start_ea)
        return str(cf) if cf else "<decompile failed>"
    except Exception as e:
        return "<decompile error %r>" % e


def main():
    ida_auto.auto_wait()
    lines = ["LibBaseTrans find-teacher analysis", "Input: %s" % INPUT]
    keys = [b"CANC", b"OONC", b"FINDTEACHER", b"FindTeacher"]
    for key in keys:
        lines.append("\n=== KEY %r ===" % key)
        start = 0
        while True:
            off = DATA.find(key, start)
            if off < 0:
                break
            ea = map_off(off)
            lines.append("off=0x%X EA=0x%08X" % (off, ea))
            if ea != ida_idaapi.BADADDR:
                for xr in idautils.XrefsTo(ea):
                    f = ida_funcs.get_func(xr.frm)
                    lines.append("  xref=0x%08X func=0x%08X (%s) insn=%s" % (
                        xr.frm, f.start_ea if f else ida_idaapi.BADADDR,
                        ida_funcs.get_func_name(f.start_ea) if f else "<none>",
                        idc.generate_disasm_line(xr.frm, 0)))
            start = off + 1

    targets = [
        "?OnReceiveComplete@CPassiveFindTeacherTransaction@@UAEXPAXK@Z",
        "?InsertChannel@CPassiveFindTeacherTransaction@@IAEXPAUtagFINDTEACHER_ANNOUNCE_AUTO_CONNECT@@@Z",
        "?InsertChannel@CPassiveFindTeacherTransaction@@IAEXPAUtagFINDTEACHER_ANNOUNCE_CHANNEL@@@Z",
        "?SendAskAccessible@CPassiveFindTeacherTransaction@@IAEXK@Z",
        "?Startup@CPassiveFindTeacherTransaction@@QAEHKPAUtagCLIENTID@@HK@Z",
        "?SetLogIn@CPassiveFindTeacherTransaction@@QAEXHK@Z",
        "?CheckChannelLastAnnounceTime@CPassiveFindTeacherTransaction@@IAEXXZ",
        "?ReportChannelArriveEvent@CPassiveFindTeacherTransaction@@IAEXPB_WKK@Z",
    ]
    mod = ida_nalt.get_module_base() if False else None
    for name in targets:
        ea = ida_name.get_name_ea(ida_idaapi.BADADDR, name)
        lines.append("\n=== DECOMPILE %s EA=0x%08X ===" % (name, ea))
        if ea != ida_idaapi.BADADDR:
            lines.append(decompile_func(ea))
        else:
            lines.append("not found")

    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    ida_kernwin.msg("written %s\n" % OUT)
    idc.qexit(0)


main()
