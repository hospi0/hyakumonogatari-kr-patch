# -*- coding: utf-8 -*-
"""스내처 SH-2 역어셈블 — terra-kr-patch/tools/sh2_disasm.py 재사용.
python tools/sh2dis.py 파일(work/iso 기준) 적재주소 시작주소 [개수]   예) MAIN_L.BIN 0x060B0000 0x060B22B4 60"""
import sys, struct
sys.path.insert(0, r'C:\claude\project\terra-kr-patch\tools')
sys.stdout.reconfigure(encoding='utf-8')
from sh2_disasm import disasm_sh2
fn, base, start = sys.argv[1], int(sys.argv[2], 16), int(sys.argv[3], 16)
n = int(sys.argv[4]) if len(sys.argv) > 4 else 80
d = open('C:/claude/project/snatcher-kr-patch/work/iso/' + fn, 'rb').read()
code = d[start - base:]
for l in disasm_sh2(code, start, n):
    # 리터럴 값 주석
    print(l)
