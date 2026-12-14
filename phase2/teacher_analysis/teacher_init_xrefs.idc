#include <idc.idc>

// TeacherMain.exe 初始化失败检查点定位
// 用法：idat.exe -A -Steacher_init_xrefs.idc -Lteacher_ida.log TeacherMain_original.exe

static main() {
    auto fp, ea, xr, func, i, count;
    auto path = "F:\\Reverse\\reverse\\reverse_analysis\\phase2\\teacher_analysis\\teacher_init_xrefs.txt";
    auto asmpath = "F:\\Reverse\\reverse\\reverse_analysis\\phase2\\teacher_analysis\\TeacherMain_original.asm";
    auto keys[] = {
        "Failed to initialize",
        "Failed to load Classroom Management",
        "LimitDate.dat",
        "Rockey2.dll",
        "IESLCRT.dll",
        "softdog",
        "keypro",
        "Feature.dat",
        "TeacherResEx.dll",
        "Skin.xml",
        "Resource.xml",
        "LanguageID",
        "GATESRV.exe",
        "WGlobalConfig.xml",
        "CustomButton.xml",
        "GetFileAttributesA",
        "GetFileAttributesW",
        "CreateFileA",
        "CreateFileW",
        "LoadLibraryA",
        "LoadLibraryW",
        "RegQueryValueExA",
        "RegQueryValueExW",
        "FindResourceA",
        "FindResourceW",
        "LoadResource",
        "SizeofResource",
        "GetModuleFileNameA",
        "GetModuleFileNameW",
        "OpenProcess",
        "CreateMutexA",
        "CreateMutexW",
        "GetLastError",
        "ExitProcess"
    };

    fp = fopen(path, "w");
    if (fp == 0) {
        Message("cannot open %s\n", path);
        return;
    }
    fprintf(fp, "TeacherMain.exe initialization checkpoints\n");
    fprintf(fp, "Input: %s\n", GetInputFilePath());
    fprintf(fp, "ImageBase: 0x%08X\n", get_imagebase());

    for (i = 0; i < sizeof(keys) / sizeof(keys[0]); i++) {
        ea = 0;
        count = 0;
        while ((ea = FindText(ea, 0, 0, keys[i], 0)) != BADADDR) {
            count++;
            func = GetFunc(ea);
            fprintf(fp, "\nKEY %s\n", keys[i]);
            fprintf(fp, "  string EA=0x%08X name=%s\n", ea, GetTrueName(ea));
            xr = Rfirst(ea);
            while (xr != BADADDR) {
                func = GetFunc(xr);
                fprintf(fp, "  xref=0x%08X from_func=0x%08X (%s) type=%d insn=%s\n",
                        xr, func, func == BADADDR ? "<none>" : GetFuncName(func),
                        XrefType(), GetDisasm(xr));
                xr = Rnext(ea, xr);
            }
            ea++;
        }
        fprintf(fp, "KEYSUMMARY %s count=%d\n", keys[i], count);
    }
    fclose(fp);

    // 生成完整反汇编文本
    GenerateFile(OFILE_ASM, asmpath, 0, BADADDR, 0);
    Message("analysis complete -> %s\n", path);
}
