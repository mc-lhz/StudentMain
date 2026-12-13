# 组装完整教师端运行目录：
#   基线 = work\studentmain（已能跑学生端的完整依赖集）
#   增量 = work\teacher_msi（MSI 解包，教师端专属文件）
#   规则 = Comm_ 前缀去掉；Skin.xml_ZH_CN -> skin.xml；跳过其它语言变体
import os, shutil, re, sys

BASE = r"F:\Reverse\reverse\work\studentmain"
MSI  = r"F:\Reverse\reverse\work\teacher_msi"
OUT  = r"F:\Reverse\reverse\work\teacher_full"
CRACK = r"F:\Reverse\reverse\work\teacher\TeacherMain.exe"

LANG_SUFFIX = re.compile(r"_(?:ZH_CN|zh_cn|zh_tw|en_us|en_US|RU|DE|PL|TH|TR|GR|SB|SK|sk|sq_sq|vi_vi|ko_kr|ja_ja|it_it|fa|uk|KA_GE|ES_MX|AR_LY|HU_HU|FR_FR|PT_BR|PT_PT)$", re.I)

def main():
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    os.makedirs(OUT, exist_ok=True)

    # 1. 基线
    n_base = 0
    for root, dirs, files in os.walk(BASE):
        rel = os.path.relpath(root, BASE)
        dst_root = OUT if rel == "." else os.path.join(OUT, rel)
        os.makedirs(dst_root, exist_ok=True)
        for f in files:
            try:
                shutil.copy2(os.path.join(root, f), os.path.join(dst_root, f))
                n_base += 1
            except Exception as e:
                print("  base copy fail", f, e)
    print("baseline copied:", n_base)

    # 2. 增量：MSI 中 studentmain 没有的文件
    existing = set(os.listdir(OUT))
    added, renamed, skipped = 0, [], 0
    for f in os.listdir(MSI):
        src = os.path.join(MSI, f)
        if not os.path.isfile(src):
            continue
        # Skin.xml_ZH_CN -> skin.xml
        if f == "Skin.xml_ZH_CN":
            shutil.copy2(src, os.path.join(OUT, "skin.xml"))
            renamed.append((f, "skin.xml"))
            added += 1
            continue
        if LANG_SUFFIX.search(f):
            skipped += 1
            continue
        target = f
        if f.startswith("Comm_"):
            target = f[len("Comm_"):]
            if target == "MSVC80CRT":
                target = "Microsoft.VC80.CRT.manifest"
        if target in existing:
            continue
        shutil.copy2(src, os.path.join(OUT, target))
        if target != f:
            renamed.append((f, target))
        added += 1
    print("msi added:", added, "lang-variant skipped:", skipped)
    print("renamed samples:", renamed[:10])

    # 3. 用破解版 TeacherMain 覆盖（原版可能因授权/keypro 退出）
    if os.path.exists(CRACK):
        shutil.copy2(CRACK, os.path.join(OUT, "TeacherMain.exe"))
        print("cracked TeacherMain.exe applied")

    # 4. 语言目录补齐（十进制 2052 + 十六进制 0804 + en-US 1033）
    src2052 = os.path.join(OUT, "Language", "2052")
    for lc in ("0804", "1033"):
        d = os.path.join(OUT, "Language", lc)
        if os.path.isdir(src2052) and not os.path.isdir(d):
            shutil.copytree(src2052, d)
            print("language dir created:", lc)

    total = sum(len(files) for _, _, files in os.walk(OUT))
    print("total files:", total, "->", OUT)

if __name__ == "__main__":
    main()
