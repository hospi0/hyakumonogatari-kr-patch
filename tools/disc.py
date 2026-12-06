# -*- coding: utf-8 -*-
"""백물어 디스크 두 장 트랙 01 읽기(ISO9660) — files(n) → {경로:(lba,크기)}, read(n, 경로)"""
import os, struct
SRC = r'D:\hospi\My Documents\한글패치\SS\ss'
NAMES = ['Koden Koureijutsu - Hyaku Monogatari - Honto ni Atta Kowai Hanashi (Japan) (Disc 1) (Joukan)',
         'Koden Koureijutsu - Hyaku Monogatari - Honto ni Atta Kowai Hanashi (Japan) (Disc 2) (Gekan)']


def bin_path(n):
    return os.path.join(SRC, NAMES[n], NAMES[n] + ' (Track 01).bin')


def rd(fh, lba, n):
    out = bytearray()
    for i in range((n + 2047) // 2048):
        fh.seek((lba + i) * 2352 + 16); out += fh.read(2048)
    return bytes(out[:n])


def files(n):
    with open(bin_path(n), 'rb') as fh:
        pvd = rd(fh, 16, 2048); out = {}

        def walk(lba, size, base):
            d = rd(fh, lba, size); p = 0
            while p < len(d):
                L = d[p]
                if L == 0:
                    p = (p // 2048 + 1) * 2048; continue
                el, sz, fl = struct.unpack_from('<I', d, p + 2)[0], struct.unpack_from('<I', d, p + 10)[0], d[p + 25]
                nm = d[p + 33:p + 33 + d[p + 32]]
                if nm not in (bytes([0]), bytes([1])):
                    name = nm.decode('ascii', 'replace').split(';')[0]
                    if fl & 2:
                        walk(el, sz, base + name + '/')
                    else:
                        out[base + name] = (el, sz)
                p += L
        walk(struct.unpack_from('<I', pvd, 158)[0], struct.unpack_from('<I', pvd, 166)[0], '/')
    return out


def read(n, path, fs=None):
    fs = fs or files(n)
    with open(bin_path(n), 'rb') as fh:
        return rd(fh, *fs[path])
