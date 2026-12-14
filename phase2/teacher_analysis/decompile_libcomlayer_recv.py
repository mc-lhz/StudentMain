import ida_auto, ida_funcs, ida_hexrays, idc, ida_kernwin

OUT = r"F:\Reverse\reverse\reverse_analysis\phase2\teacher_analysis\libcomlayer_recv_decompiled.txt"
TARGETS = [0x10002980, 0x10002F30, 0x10002F80, 0x100022C0, 0x100024C0, 0x10002720, 0x100027C0, 0x10002830, 0x100028A0]

def main():
    ida_auto.auto_wait()
    lines = []
    for ea in TARGETS:
        f = ida_funcs.get_func(ea)
        lines.append("\n=== 0x%08X %s ===" % (ea, ida_funcs.get_func_name(ea) if f else "<none>"))
        if not f:
            continue
        try:
            cf = ida_hexrays.decompile(f.start_ea)
            lines.append(str(cf) if cf else "<failed>")
        except Exception as e:
            lines.append("<error %r>" % e)
    open(OUT, "w", encoding="utf-8").write("\n".join(lines))
    ida_kernwin.msg("written %s\n" % OUT)
    idc.qexit(0)

main()
