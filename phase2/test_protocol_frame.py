# 帧协议单元测试 (无需原版 exe)
# 验证 make_header/parse_header 的边界情况：
#   - 空载荷、最大载荷、校验和错误、魔数错误、不完整帧、粘包/分包

import sys, os, struct

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "python_teacher"))

from teacher_server import make_header, parse_header, MSG_LOGIN, MSG_LOGIN_ACK

MAGIC = 0xA5C3

errors = []

def check(name, condition, detail=""):
    if condition:
        print("[PASS] {}".format(name))
    else:
        print("[FAIL] {} {}".format(name, detail))
        errors.append(name)

def make_frame(msg_type, seq=0, payload=b""):
    """构建完整帧：header + checksum + payload"""
    return make_header(msg_type, seq, len(payload)) + struct.pack(">H", (sum(make_header(msg_type, seq, len(payload))) & 0xFFFF)) + payload

def test_empty_payload():
    hdr = make_header(MSG_LOGIN, seq=1, payload_len=0)
    info = parse_header(hdr)
    check("空载荷帧解析", info is not None and info["type"] == MSG_LOGIN and info["seq"] == 1 and info["len"] == 0)

def test_max_payload():
    payload = bytes(range(256)) * 10  # 2560 字节
    hdr = make_header(MSG_LOGIN_ACK, seq=100, payload_len=len(payload))
    info = parse_header(hdr)
    check("最大载荷帧解析", info is not None and info["len"] == len(payload))

def test_checksum_corruption():
    hdr = bytearray(make_header(MSG_LOGIN, seq=1, payload_len=4))
    hdr[7] = (hdr[7] + 1) & 0xFF  # 破坏校验和
    info = parse_header(bytes(hdr))
    check("校验和错误帧被拒绝", info is None)

def test_magic_corruption():
    hdr = bytearray(make_header(MSG_LOGIN, seq=1, payload_len=4))
    hdr[0] = 0x00  # 破坏魔数
    info = parse_header(bytes(hdr))
    check("魔数错误帧被拒绝", info is None)

def test_incomplete_frame():
    hdr = make_header(MSG_LOGIN, seq=1, payload_len=11)
    info = parse_header(hdr[:5])
    check("不完整帧返回 None", info is None)

def test_sticky_packets():
    # 两个帧粘在一起，应能依次解析
    hdr1 = make_header(MSG_LOGIN, seq=1, payload_len=3)
    hdr2 = make_header(MSG_LOGIN_ACK, seq=2, payload_len=3)
    combined = hdr1 + hdr2
    info1 = parse_header(combined[:9])
    check("粘包第1帧", info1 is not None and info1["len"] == 3)
    info2 = parse_header(combined[9:9+9])
    check("粘包第2帧", info2 is not None and info2["len"] == 3)

def test_checksum_correct():
    payload = b"checksum test payload"
    hdr = make_header(MSG_LOGIN, seq=42, payload_len=len(payload))
    info = parse_header(hdr)
    check("校验和正确帧解析", info is not None and info["type"] == MSG_LOGIN)

if __name__ == "__main__":
    test_empty_payload()
    test_max_payload()
    test_checksum_corruption()
    test_magic_corruption()
    test_incomplete_frame()
    test_sticky_packets()
    test_checksum_correct()
    print("\n=== 帧协议测试结果 ===")
    print("失败: {}".format(len(errors)) if errors else "全部通过")
    sys.exit(1 if errors else 0)
