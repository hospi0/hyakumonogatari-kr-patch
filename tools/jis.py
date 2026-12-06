# -*- coding: utf-8 -*-
"""백물어 글자 코드 = JIS 순번 (구-1)*94+(점-1) = KANJI.FON 칸(32 B, 16×16 1bpp). 0x004F 줄 끝, 0x0056(＠) 쪽 넘김, 0 채움."""
import struct


def j2u(i):
    r, c = divmod(i, 94)
    try:
        return bytes([0xA1 + r, 0xA1 + c]).decode('euc_jp')
    except Exception:
        return None


def u2j(ch):
    b = ch.encode('euc_jp')
    return (b[0] - 0xA1) * 94 + (b[1] - 0xA1)


def enc(s):
    return b''.join(struct.pack('>H', u2j(c)) for c in s)
