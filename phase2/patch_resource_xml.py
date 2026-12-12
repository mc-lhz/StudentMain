# 在 Resource.xml 中补一条 string（保留 BOM / CRLF / 原有编码）
import sys, io, re

path = r"F:\Reverse\reverse\work\studentmain\Language\2052\Resource.xml"
key = "S_WEBPAGE_BLOCK_PROMPT"
value = "网页已被禁止访问"

raw = open(path, "rb").read()
if raw[:3] == b"\xef\xbb\xbf":
    bom, body = raw[:3], raw[3:]
else:
    bom, body = b"", raw
text = body.decode("utf-8")

if 'id="%s"' % key in text:
    print("already present:", key)
    sys.exit(0)

anchor = '<string id="IDS_WEBPAGE_BLOCK_PROMPT" >'
i = text.find(anchor)
if i < 0:
    print("anchor not found")
    sys.exit(1)
j = text.find("</string>", i) + len("</string>")
insert = '\r\n    <string id="%s" ><![CDATA[%s]]></string>' % (key, value)
text = text[:j] + insert + text[j:]

open(path, "wb").write(bom + text.encode("utf-8"))
print("patched, new size", len(bom) + len(text.encode("utf-8")))
