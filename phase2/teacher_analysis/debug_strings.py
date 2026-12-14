import ida_auto, idautils, ida_bytes, idc

ida_auto.auto_wait()
items = list(idautils.Strings())
print("STRING_COUNT", len(items))
for s in items[:30]:
    raw = ida_bytes.get_strlit_contents(s.ea, -1, 0)
    print(hex(s.ea), "len", s.length, "type", s.strtype, "raw", repr(raw)[:160])
idc.qexit(0)
