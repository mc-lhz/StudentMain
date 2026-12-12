# RTP 分片/重组单元测试 (无需原版 exe)
# 验证大载荷分片和重组的正确性

import sys, os, struct

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "python_student"))

from student_client import rtp_fragment, rtp_reassemble, MSG_SCREEN_STREAM

errors = []

def check(name, condition, detail=""):
    if condition:
        print("[PASS] {}".format(name))
    else:
        print("[FAIL] {} {}".format(name, detail))
        errors.append(name)

def test_single_fragment():
    payload = b"hello world"
    frags = rtp_fragment(MSG_SCREEN_STREAM, payload, seq_base=10)
    check("单片分片数量", len(frags) == 1)
    # 解析第一个分片
    import struct
    hdr_len = 9
    frag_header = struct.unpack(">H H", frags[0][hdr_len:hdr_len+4])
    check("单片 total_fragments=1", frag_header[0] == 1)
    check("单片 fragment_index=0", frag_header[1] == 0)
    # 重组
    total, idx = struct.unpack(">H H", frags[0][9:13])
    reassembled = rtp_reassemble({0: frags[0][13:]}, total)
    check("单片重组内容", reassembled == payload)

def test_multi_fragment():
    payload = bytes(i % 256 for i in range(5000))  # 5000 字节，需要多个 1400 字节分片
    frags = rtp_fragment(MSG_SCREEN_STREAM, payload, seq_base=100)
    total_frags = (len(payload) + 1396) // 1396  # 1400 - 4 字节分片头
    check("多分片数量正确", len(frags) == total_frags)
    # 收集所有分片
    frag_dict = {}
    total = None
    for frag in frags:
        total_f, idx = struct.unpack(">H H", frag[9:13])
        if total is None:
            total = total_f
        frag_dict[idx] = frag[13:]
    check("多分片 total 一致", total == total_frags)
    # 重组
    reassembled = rtp_reassemble(frag_dict, total)
    check("多分片重组内容", reassembled == payload)

def test_partial_fragment_cache():
    # 模拟分片乱序/部分到达，重组应返回 None 直到全部到齐
    payload = b"partial test data" * 100
    frags = rtp_fragment(MSG_SCREEN_STREAM, payload, seq_base=200)
    import struct
    frag_dict = {}
    total = None
    for frag in frags[:-1]:  # 故意缺少最后一个分片
        total_f, idx = struct.unpack(">H H", frag[9:13])
        if total is None:
            total = total_f
        frag_dict[idx] = frag[13:]
    reassembled = rtp_reassemble(frag_dict, total)
    check("部分分片重组返回 None", reassembled is None)

def test_fragment_header_bounds():
    # 验证分片头不会超过 RTP_MAX_PAYLOAD
    payload = b"x" * 100000
    frags = rtp_fragment(MSG_SCREEN_STREAM, payload, seq_base=300)
    import struct
    for frag in frags:
        hdr = struct.unpack(">H B H H", frag[:7])
        plen = hdr[3]
        # 9 字节帧头 + 载荷 <= 9 + 1400
        check("分片大小在限制内", len(frag) <= 9 + 1400 + 4)

if __name__ == "__main__":
    test_single_fragment()
    test_multi_fragment()
    test_partial_fragment_cache()
    test_fragment_header_bounds()
    print("\n=== RTP 分片/重组测试结果 ===")
    print("失败: {}".format(len(errors)) if errors else "全部通过")
    sys.exit(1 if errors else 0)
