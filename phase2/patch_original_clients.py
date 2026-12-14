# 幂等应用原版教师端/学生端同机互联所需补丁；只修改 work 下的工作副本。
from pathlib import Path
import argparse, json, shutil, sys

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_STUDENT = ROOT / "work" / "studentmain"
DEFAULT_TEACHER = ROOT / "work" / "teacher_installed"


def patch_offset(path, offset, old, new, backup_suffix):
    data = bytearray(path.read_bytes())
    current = bytes(data[offset:offset + len(old)])
    if current == new:
        return {"file": str(path), "offset": hex(offset), "status": "already-patched"}
    if current != old:
        raise RuntimeError("%s @ 0x%X: expected %s, got %s" % (path, offset, old.hex(), current.hex()))
    backup = Path(str(path) + backup_suffix)
    if not backup.exists():
        shutil.copy2(path, backup)
    data[offset:offset + len(old)] = new
    path.write_bytes(data)
    return {"file": str(path), "offset": hex(offset), "status": "patched", "old": old.hex(), "new": new.hex()}


def patch_pattern(path, old, new, backup_suffix):
    data = bytearray(path.read_bytes())
    if data.count(new) == 1 and old not in data:
        return {"file": str(path), "pattern": old.hex(), "status": "already-patched"}
    hits = []
    start = 0
    while True:
        i = data.find(old, start)
        if i < 0:
            break
        hits.append(i)
        start = i + 1
    if len(hits) != 1:
        raise RuntimeError("%s: pattern %s hits=%s" % (path, old.hex(), [hex(x) for x in hits]))
    backup = Path(str(path) + backup_suffix)
    if not backup.exists():
        shutil.copy2(path, backup)
    off = hits[0]
    data[off:off + len(old)] = new
    path.write_bytes(data)
    return {"file": str(path), "offset": hex(off), "status": "patched", "old": old.hex(), "new": new.hex()}


def apply_all(student_dir=DEFAULT_STUDENT, teacher_dir=DEFAULT_TEACHER, check_only=False):
    student_dir = Path(student_dir)
    teacher_dir = Path(teacher_dir)
    required = [
        student_dir / "LibComLayer.dll", student_dir / "LibBaseTrans.dll", student_dir / "StudentMain.exe",
        teacher_dir / "LibComLayer.dll", teacher_dir / "LibBaseTrans.dll", teacher_dir / "TeacherMain.exe",
    ]
    missing = [str(p) for p in required if not p.is_file()]
    if missing:
        raise RuntimeError("missing work files: " + ", ".join(missing))
    if check_only:
        return {"ok": True, "missing": [], "note": "files present; byte verification is performed by apply_all"}
    results = []
    # 发现层：同机源地址不再被 LibComLayer 直接丢弃。
    results.append(patch_pattern(student_dir / "LibComLayer.dll", bytes.fromhex("3B4604741F"), bytes.fromhex("3B46049090"), ".before_selfsource_patch"))
    results.append(patch_pattern(teacher_dir / "LibComLayer.dll", bytes.fromhex("3B4604741F"), bytes.fromhex("3B46049090"), ".before_selfsource_patch"))
    # 教师端 WACA 改为发往发现组播地址。
    results.append(patch_offset(teacher_dir / "LibBaseTrans.dll", 0x5F2A, bytes.fromhex("8B44242850"), bytes.fromhex("68E032322A"), ".before_waca_multicast_patch"))
    # 学生端每个 WACA 都上报频道到达事件。
    results.append(patch_offset(student_dir / "LibBaseTrans.dll", 0x660B, bytes.fromhex("7518"), b"\x90\x90", ".before_waca_report_patch"))
    # 学生端媒体层接收同机教师 ANNO。
    results.append(patch_offset(student_dir / "StudentMain.exe", 0x15822, bytes.fromhex("744C"), b"\x90\x90", ".before_media_selfsource_patch"))
    results.append(patch_offset(student_dir / "StudentMain.exe", 0x17481, bytes.fromhex("0F84C4020000"), b"\x90" * 6, ".before_media_selfsource_patch"))
    return {"ok": True, "patches": results}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--student-dir", default=str(DEFAULT_STUDENT))
    ap.add_argument("--teacher-dir", default=str(DEFAULT_TEACHER))
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()
    try:
        out = apply_all(args.student_dir, args.teacher_dir, args.check)
    except Exception as exc:
        print("RESULT=PATCH_FAILED")
        print(str(exc))
        return 1
    print(json.dumps(out, ensure_ascii=False, indent=2))
    print("RESULT=PATCH_OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
