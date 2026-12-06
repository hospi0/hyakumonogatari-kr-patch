# -*- coding: utf-8 -*-
r"""백물어 3D 탐색 이야기(0x2F) 화면 목록 (2026-12-06)
  EVD = 머리 12×u32 (구획 (개수<<16, 자리) ×5 + (0, 0x34 명령 표)) · 0x34~첫 구획: 28 B 명령(0x14 = 쪽 찍기, w5 시작 줄·w9 끝 줄)
  대사 기록 16 B: 0x0100 · 번호 · u32 명령 자리 · 개수 · 시작 워드 · 0x0100 · 깃발 — «시작 워드부터 명령 자리의 0x14 를 개수만큼 차례로»
  (기록 자리는 구획 포인터 표가 가리킴. 이벤트가 카운터 0x0607D1D8 = 시작 워드 로 둠, 0x06020F46)
  INSTRUCT 의 0x14 는 0x2F 앞 = 줄 0 부터, 0x2F 뒤 = EVD 가 덮은 마지막 줄 다음부터.
  screens(n, st) → [(출처, 시작 줄, 끝 줄, 위치정보)]"""
import struct, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import disc


def evd_cmds(d):
    cl = struct.unpack('>I', d[4:8])[0]
    return cl, [o for o in range(0x34, cl - 27, 28) if struct.unpack_from('>H', d, o + 4)[0] == 0x14]


def evd_recs(d, total_words):
    cl, cmds = evd_cmds(d)
    ptrs = {struct.unpack_from('>I', d, i)[0] for i in range(0, len(d) - 3, 2)}
    out = []
    for o in sorted(ptrs):
        if not (0x34 <= o <= len(d) - 16) or o % 2:
            continue
        w = struct.unpack_from('>8H', d, o); co = w[2] << 16 | w[3]
        if w[0] == 0x0100 and co in cmds and w[4] >= 1 and w[5] % 18 == 0 and w[5] < total_words:
            out.append((o, co, w[4], w[5]))
    return out


def screens(n, st, nlines, fs=None):
    fs = fs or disc.files(n)
    ins = disc.read(n, '/STORY%s/INSTRUCT.DAT' % st, fs)
    C = [struct.unpack('>14H', ins[i:i + 28]) for i in range(0, len(ins), 28)]
    out = []
    evs = sorted(k for k in fs if k.startswith('/STORY%s/' % st) and k.endswith('.EVD'))
    cov_end = 0
    for ev in evs:
        d = disc.read(n, ev, fs)
        for o, co, cnt, wo in evd_recs(d, nlines * 18):
            g = wo // 18
            for k in range(cnt):
                if co + 28 * k not in evd_cmds(d)[1]:
                    break                   # 개수가 명령 표 끝을 넘는 기록(020 109.EVD 0x334: 개수 2, 둘째는 표 밖) — 0x14 만 줄을 먹는다
                c = struct.unpack_from('>14H', d, co + 28 * k)
                out.append(('evd', g, g + c[9] - c[5], (ev, o, co + 28 * k, k)))
                g += c[9] - c[5]
            cov_end = max(cov_end, g)
    g = 0; after = False
    for i, c in enumerate(C):
        if c[2] == 0x2F:
            after = True; g = cov_end
        if c[2] == 0x14:
            out.append(('ins', g, g + c[9] - c[5], i)); g += c[9] - c[5]
    return out


def runs(d, total_words):
    """기록마다 (기록 자리, [0x14 명령 자리…], 시작 워드) — 줄을 먹는 명령만"""
    _, cmds = evd_cmds(d); out = []
    for o, co, cnt, wo in evd_recs(d, total_words):
        cs = []
        for k in range(cnt):
            if co + 28 * k not in cmds:
                break
            cs.append(co + 28 * k)
        out.append((o, cs, wo))
    return out


def rewrite(d, total_words, page_of_line, new_rec0, new_len):
    """EVD 다시 쓰기: 기록 시작 워드 = 새 쪽 시작, 그 뒤 0x14 들 = 차례로 한 쪽씩(끝 줄 = 새 쪽 줄 수). 크기 그대로.
       page_of_line: 원래 시작 줄 → 쪽 번호(쪽 경계에서만 시작해야 함)"""
    b = bytearray(d); setw = {}
    for o, cs, wo in runs(d, total_words):
        p0 = page_of_line[wo // 18]
        struct.pack_into('>H', b, o + 10, new_rec0[p0] * 18)
        for k, co in enumerate(cs):
            c = struct.unpack_from('>14H', d, co)
            assert c[5] == 0, ('EVD 0x14 시작 줄이 0 아님', hex(co))
            v = new_len[p0 + k]
            assert setw.get(co, v) == v, ('한 명령을 두 기록이 다른 쪽으로', hex(co))
            setw[co] = v; struct.pack_into('>H', b, co + 18, v)
    return bytes(b), len(setw)
