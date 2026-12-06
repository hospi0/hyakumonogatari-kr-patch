# -*- coding: utf-8 -*-
"""스내처 DATA.BIN 항목 압축 해제 — MAIN_L.BIN 0x060CB6FC(준비)·0x060CB548(본 루프)를 그대로 옮김.
머리: u32 풀린 크기, u16 a(비트 워드 수), u16 b(u16 수), u32 첫 비트 워드
스트림: 비트 = src+8 부터 u32(LSB 먼저, 32비트씩) · u16 = src+8+a*4 · 바이트 = src+8+a*4+b*2
  비트 0: 바이트 하나 그대로
  비트 1,1: 거리 = 바이트+1, 길이 = 다음 2비트+2
  비트 1,0: w=u16(0이면 끝). n=w&15 >0 → 거리 (w>>4)+1, 길이 n+2 / n==0 → 길이 = 바이트, 거리 = w>>4
python tools/lz.py 항목번호 [출력]
압축 compress(): 2026-12-06 압축 항목 561개 전부 왕복 일치 검산
"""
import struct, sys


def decompress(src):
    size, a, b = struct.unpack_from('>IHH', src, 0)
    wp = 8                      # 비트 워드
    hp = 8 + a * 4              # u16
    bp = hp + b * 2             # 바이트
    out = bytearray()
    cnt = 0; buf = 0

    def bit():
        nonlocal cnt, buf, wp
        if cnt == 0:
            buf = struct.unpack_from('>I', src, wp)[0]; wp += 4; cnt = 32
        r = buf & 1; buf >>= 1; cnt -= 1
        return r

    while True:
        if not bit():
            out.append(src[bp]); bp += 1; continue
        if bit():
            off = src[bp]; bp += 1
            n = (bit() << 1) | bit()
            dist, ln = off + 1, n + 2
        else:
            w = struct.unpack_from('>H', src, hp)[0]; hp += 2
            if w == 0:
                break
            n = w & 15
            if n:
                dist, ln = (w >> 4) + 1, n + 2
            else:
                ln = src[bp]; bp += 1
                dist = w >> 4
        s = len(out) - dist
        for i in range(ln):
            out.append(out[s + i])
    if len(out) != size:
        raise ValueError('크기 불일치 %d != %d' % (len(out), size))
    return bytes(out)


TOC = 0x362F4


def entry(i, data=None, main=None):
    root = 'C:/claude/project/snatcher-kr-patch/work/iso/'
    main = main or open(root + 'MAIN_L.BIN', 'rb').read()
    data = data or open(root + 'DATA.BIN', 'rb').read()
    s, n = struct.unpack_from('>HH', main, TOC + i * 4)
    return data[s * 2048:s * 2048 + n * 2]




def compress(data):
    """같은 형식으로 압축(탐욕 + 해시 사슬). 결과는 decompress 로 되풀어 검산할 것."""
    bits = []; halves = []; bys = bytearray()
    n = len(data); i = 0
    heads = {}; prev = [-1] * n
    def insert(p):
        if p + 2 < n:
            k = data[p:p + 3]
            prev[p] = heads.get(k, -1); heads[k] = p
    while i < n:
        best_len, best_d = 0, 0
        if i + 2 < n:
            p = heads.get(data[i:i + 3], -1); tries = 0
            maxl = min(255, n - i)
            while p >= 0 and tries < 256:
                d = i - p
                if d > 4095:
                    break
                l = 0
                while l < maxl and data[p + l] == data[i + l]:
                    l += 1
                if l > best_len:
                    best_len, best_d = l, d
                    if l == maxl:
                        break
                p = prev[p]; tries += 1
        if i + 1 < n and best_len < 2:
            # 길이 2 짧은 일치(거리 ≤256)
            for d in range(1, min(256, i) + 1):
                if data[i - d] == data[i] and data[i - d + 1] == data[i + 1]:
                    best_len, best_d = 2, d; break
        if best_len >= 2 and best_d <= 256 and best_len <= 5 and not (best_len >= 3 and best_d <= 4095 and best_len > 5):
            bits += [1, 1]; bys.append(best_d - 1); ln = best_len - 2
            bits += [(ln >> 1) & 1, ln & 1]
        elif best_len >= 3 and best_len <= 17:
            bits += [1, 0]; halves.append(((best_d - 1) << 4) | (best_len - 2))
        elif best_len >= 18:
            bits += [1, 0]; halves.append(best_d << 4); bys.append(best_len)
        else:
            best_len = 1
            bits.append(0); bys.append(data[i])
        for q in range(i, i + best_len):
            insert(q)
        i += best_len
    bits += [1, 0]; halves.append(0)
    while len(bits) % 32:
        bits.append(0)
    words = []
    for w in range(0, len(bits), 32):
        v = 0
        for k, b in enumerate(bits[w:w + 32]):
            v |= b << k
        words.append(v)
    out = struct.pack('>IHH', n, len(words), len(halves))
    out += b''.join(struct.pack('>I', w) for w in words)
    out += b''.join(struct.pack('>H', h) for h in halves)
    out += bytes(bys)
    if len(out) % 2:
        out += b'\0'
    return out


if __name__ == '__main__':
    raw = entry(int(sys.argv[1]))
    out = decompress(raw)
    print(len(raw), '->', len(out))
    if len(sys.argv) > 2:
        open(sys.argv[2], 'wb').write(out)
