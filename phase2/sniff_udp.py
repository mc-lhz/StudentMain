# 原始套接字抓 UDP/IP 包，打印 源->目的 与载荷头部（需管理员）
import socket, struct, sys, time, json

def main():
    dur = float(sys.argv[1]) if len(sys.argv) > 1 else 20.0
    out = sys.argv[2] if len(sys.argv) > 2 else r"F:\Reverse\reverse\reverse_analysis\phase2\sniff.json"
    s = socket.socket(socket.AF_INET, socket.SOCK_RAW, socket.IPPROTO_IP)
    host = socket.gethostbyname(socket.gethostname())
    s.bind((host, 0))
    s.setsockopt(socket.IPPROTO_IP, socket.IP_HDRINCL, 1)
    try:
        s.ioctl(socket.SIO_RCVALL, socket.RCVALL_ON)
    except Exception as e:
        print("RCVALL failed:", e)
    s.settimeout(1.0)
    recs = {}
    t0 = time.time()
    while time.time() - t0 < dur:
        try:
            data, addr = s.recvfrom(65535)
        except socket.timeout:
            continue
        except Exception:
            break
        if len(data) < 20:
            continue
        ihl = (data[0] & 0x0F) * 4
        proto = data[9]
        if proto != 17:  # UDP only
            continue
        src_ip = socket.inet_ntoa(data[12:16])
        dst_ip = socket.inet_ntoa(data[16:20])
        if len(data) < ihl + 8:
            continue
        sport, dport, ulen = struct.unpack("!HHH", data[ihl:ihl+6])
        payload = data[ihl+8:ihl+max(8, ulen)]
        key = (src_ip, sport, dst_ip, dport)
        if key not in recs:
            recs[key] = {"count": 0, "first": payload[:64].hex(), "len": len(payload)}
        recs[key]["count"] += 1
    try:
        s.ioctl(socket.SIO_RCVALL, socket.RCVALL_OFF)
    except Exception:
        pass
    s.close()
    rows = [{"src": k[0], "sport": k[1], "dst": k[2], "dport": k[3], **v} for k, v in recs.items()]
    json.dump(rows, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    for r in rows:
        print("%s:%d -> %s:%d  x%d  len=%d  head=%s" % (
            r["src"], r["sport"], r["dst"], r["dport"], r["count"], r["len"], r["first"][:40]))
    print("total flows:", len(rows), "->", out)

if __name__ == "__main__":
    main()
