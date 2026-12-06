#!/bin/sh
# 사용: tools/dis.sh 시작주소 개수  (MAIN_L.BIN, 적재 0x060B0000)
python "$(dirname "$0")/sh2dis.py" MAIN_L.BIN 0x060B0000 "$1" "$2" | python -c "
import sys,ast
for l in sys.stdin:
    t=ast.literal_eval(l.strip()); print('%08X %04X  %s'%(t[0],t[1],t[2]))"
