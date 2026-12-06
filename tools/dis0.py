# -*- coding: utf-8 -*-
"""백물어 0.BIN(적재 0x06004000) SH-2 역어셈블 — terra sh2_disasm 재사용.
python tools/dis0.py 시작주소 개수 | python tools/dis0.py ref 파일오프셋(리터럴 위치 → 그걸 읽는 mov.l 찾기)"""
import sys, struct, os
sys.path.insert(0, r'C:\claude\project\terra-kr-patch\tools')
sys.stdout.reconfigure(encoding='utf-8')
from sh2_disasm import disasm_sh2
B = 0x06004000
d = open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work', 'iso', '0.BIN'), 'rb').read()
if sys.argv[1] == 'ref':
    lit = int(sys.argv[2], 16)
    for pc in range(max(0, lit - 1024), lit, 2):
        w = struct.unpack_from('>H', d, pc)[0]
        if w >> 12 == 0xD and ((pc + 4) & ~3) + (w & 0xFF) * 4 == lit:
            print('%08X mov.l -> r%d' % (B + pc, (w >> 8) & 15))
else:
    s, n = int(sys.argv[1], 16), int(sys.argv[2])
    for t in disasm_sh2(d[s - B:], s, n):
        a, w, txt = t[0], t[1], t[2]
        if (w >> 12) == 0xD:
            la = ((a + 4) & ~3) + (w & 0xFF) * 4
            txt += '   ; =%08X' % struct.unpack_from('>I', d, la - B)[0]
        elif (w >> 12) == 0x9:
            la = a + 4 + (w & 0xFF) * 2
            txt += '   ; =%04X' % struct.unpack_from('>H', d, la - B)[0]
        print('%08X %04X  %s' % (a, w, txt))
