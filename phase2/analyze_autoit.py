import re, sys, os

path = r"F:\Reverse\reverse\reverse_analysis\autoit_dump\SCRIPT"
data = open(path, "rb").read()
print("size", len(data))

# AutoIt 编译脚本格式: magic 或加密的 mycode
print("head:", " ".join("{:02X}".format(b) for b in data[:32]))

strs = re.findall(rb"[\x20-\x7e]{5,}", data)
print("ascii string count", len(strs))
for s in strs[:40]:
    print("  ", s[:100].decode("latin-1"))

# UTF-16LE 字符串
wstrs = re.findall(rb"(?:[\x20-\x7e]\x00){5,}", data)
print("utf16 string count", len(wstrs))
for s in wstrs[:40]:
    try:
        print("  W:", s.decode("utf-16le")[:100])
    except Exception:
        pass

kws = ["StudentMain", "install", "Install", ".exe", "Program Files", "TopDomain", "Uninstall", "Run", "GATESRV"]
print("\n--- keyword hits ---")
alltext = data.decode("latin-1")
for k in kws:
    idxs = [m.start() for m in re.finditer(re.escape(k), alltext)][:5]
    if idxs:
        print(k, "count", alltext.count(k), "first offs", [hex(i) for i in idxs])
