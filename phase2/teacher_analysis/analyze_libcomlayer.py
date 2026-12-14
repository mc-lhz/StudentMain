"""IDA 9.x：定位 LibComLayer.dll 的 UDP 收包/解密/分发路径。"""
import ida_ida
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

OUT = r"F:\Reverse\reverse\reverse_analysis\phase2\teacher_analysis\libcomlayer_dataflow.txt"


def func_name(ea):
    f = ida_funcs.get_func(ea)
    return ida_funcs.get_func_name(f.start_ea) if f else "<none>"


def decompile(ea):
    f = ida_funcs.get_func(ea)
    if not f:
        return "<no func>"
    try:
        cf = ida_hexrays.decompile(f.start_ea)
        return str(cf) if cf else "<failed>"
    except Exception as e:
        return "<error %r>" % e


def main():
    ida_auto.auto_wait()
    lines = ["LibComLayer dataflow", "Input: %s" % ida_nalt.get_input_file_path()]
    # 导入表
    lines.append("\n=== IMPORTS ===")
    for i in range(ida_nalt.get_import_module_qty()):
        mod = ida_nalt.get_import_module_name(i)
        if not mod:
            continue
        entries = []
        def cb(ea, name, ordinal):
            entries.append((ea, name, ordinal))
            return True
        ida_nalt.enum_import_names(i, cb)
        for ea, name, ordinal in entries:
            if name and any(k in name.lower() for k in ["recv", "send", "socket", "crypt", "compress", "zlib", "event", "queue", "lock", "critical", "memcpy", "memmove"]):
                lines.append("  %s!%s ea=0x%08X" % (mod, name, ea))
                for xr in idautils.XrefsTo(ea):
                    lines.append("    used at 0x%08X func=%s insn=%s" % (xr.frm, func_name(xr.frm), idc.generate_disasm_line(xr.frm, 0)))

    # 函数清单
    lines.append("\n=== FUNCTIONS ===")
    funcs = []
    ea = ida_ida.inf_get_min_ea()
    end = ida_ida.inf_get_max_ea()
    while ea < end:
        f = ida_funcs.get_func(ea)
        if f and f.start_ea == ea:
            funcs.append((ea, ida_funcs.get_func_name(ea), f.end_ea - ea))
            ea = f.end_ea
        else:
            ea = idc.next_head(ea, end)
    for ea, name, size in funcs:
        lines.append("0x%08X size=0x%X %s" % (ea, size, name))

    # 反编译引用 recvfrom 的函数
    lines.append("\n=== DECOMPILE RECV FUNCTIONS ===")
    seen = set()
    for i in range(ida_nalt.get_import_module_qty()):
        entries = []
        def cb(ea, name, ordinal):
            entries.append((ea, name, ordinal))
            return True
        ida_nalt.enum_import_names(i, cb)
        for ea, name, ordinal in entries:
            if not name or "recvfrom" not in name.lower():
                continue
            for xr in idautils.XrefsTo(ea):
                f = ida_funcs.get_func(xr.frm)
                if f and f.start_ea not in seen:
                    seen.add(f.start_ea)
                    lines.append("\n--- func 0x%08X %s ---" % (f.start_ea, ida_funcs.get_func_name(f.start_ea)))
                    lines.append(decompile(f.start_ea))

    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    ida_kernwin.msg("written %s\n" % OUT)
    idc.qexit(0)


main()
