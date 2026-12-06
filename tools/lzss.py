# -*- coding: utf-8 -*-
"""백물어 TEX/HTEX 묶음 항목 압축 = 오쿠무라 LZSS(창 4096, 시작 0xFEE, 0 채움, 플래그 LSB 먼저 1=글자,
   참조 2바이트: 위치 = b0 | (b1&0xF0)<<4, 길이 = (b1&15)+3). 항목 머리 u32 압축 크기·u32 풀린 크기."""
import struct


def decompress(src, size):
    ring = bytearray(4096); r = 0xFEE; out = bytearray(); i = 0; flags = 0
    while len(out) < size and i < len(src):
        flags >>= 1
        if not flags & 0x100:
            flags = src[i] | 0xFF00; i += 1
        if flags & 1:
            c = src[i]; i += 1; out.append(c); ring[r] = c; r = (r + 1) & 4095
        else:
            a, b = src[i], src[i + 1]; i += 2
            p = a | ((b & 0xF0) << 4); n = (b & 15) + 3
            for k in range(n):
                c = ring[(p + k) & 4095]; out.append(c); ring[r] = c; r = (r + 1) & 4095
    return bytes(out[:size]), i


def entries(b):
    n = struct.unpack_from('>I', b, 0)[0]; offs = struct.unpack_from('>%dI' % n, b, 4)
    out = []
    for o in offs:
        cs, us = struct.unpack_from('>II', b, o)
        d, used = decompress(b[o + 8:o + 8 + cs], us)
        out.append((o, cs, us, d, used))
    return out
