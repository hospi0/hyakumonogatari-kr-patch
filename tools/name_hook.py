# -*- coding: utf-8 -*-
r"""백물어 이름 입력 = 자모 조합 (2026-12-06 하스피 «자모 조합») — 코드R tools/name_hook.py·jamo.py 방식 옮김
원래(0.BIN 0x06015848~): 다 참(@0x58) → 0x06015920(상태++ = 확인으로) / 칸 글자 = 표 0x0607D444[쪽×204 + 열×12 + 줄×2]
  0xFFFF(終了) → 0x060158EC / 그 밖: 그리기 0x06006978(글자, x=@0x6C, 0x14800, 0xFF, 스택 full·1·full) → 이름[@0x64] = 글자
  → 길이(@0x4C)==7 이면 다 참=1, 아니면 @0x64+=2·@0x68+=18·@0x6C+=18·길이+=1 → 0x060158EE(효과음, r11=0).
  지우기(0x06015950~) = 밑줄 글자 0x6F 를 @0x68(마지막 글자 자리)에 R7=0 으로 그려 덮음. 칸 x = 112 + 18×칸.
훅: 0x06015848(앞 명령 0x06015846 = 0x06015844 BF/S 의 지연 슬롯 — 그대로 둠)에 «jmp 코드» 스텁. 코드·표는 KANJI.FON 의
  안 쓰는 칸(상주 0x002C3000 — 그리기 함수가 여기서 글꼴을 읽음)에.
조합: 고른 칸이 자모(코드 J0+k)이고 앞 글자가 있으면 앞 글자와 합침(jamo.combine 규칙 그대로). 받침 넘김(새 글자 N)은 다 차지 않았을 때만.
  다 찬 상태에서는 8번째 칸과만 합침(넘김 없음), 안 되면 원래대로 확인으로.
  음절 ↔ 글꼴 번호: CODES[2350](KS 순, 오름차순 — 빌더가 빈 칸을 오름차순으로 배정) 이분 검색. KEY[2350] = (초<<10|중<<5|종).
python tools/name_hook.py test  → 흉내기로 조합기 전수 대조 + 입력 순서 시험"""
import bisect, os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import sh2asm

HOOK = 0x06015848
OK_END, FFFF_END, FULL_END = 0x060158EE, 0x060158EC, 0x06015920
TABLE = 0x0607D444
DRAW = 0x06006978
UNDERLINE = 0x6F
FONT_BASE = 0x002C3000

CHO = 'ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ'
JUNG = 'ㅏㅐㅑㅒㅓㅔㅕㅖㅗㅘㅙㅚㅛㅜㅝㅞㅟㅠㅡㅢㅣ'
JONG = ' ㄱㄲㄳㄴㄵㄶㄷㄹㄺㄻㄼㄽㄾㄿㅀㅁㅂㅄㅅㅆㅇㅈㅊㅋㅌㅍㅎ'
JAMO = list(CHO) + list(JUNG)
JONG_OF_CHO = [JONG.find(c) if c in JONG else 0 for c in CHO]
COMP = [(JONG.index(a), CHO.index(b), JONG.index(c)) for a, b, c in
        ('ㄱㅅㄳ', 'ㄴㅈㄵ', 'ㄴㅎㄶ', 'ㄹㄱㄺ', 'ㄹㅁㄻ', 'ㄹㅂㄼ', 'ㄹㅅㄽ', 'ㄹㅌㄾ', 'ㄹㅍㄿ', 'ㄹㅎㅀ', 'ㅂㅅㅄ')]
SPLIT = [(0, 0)] * 28
for _t in range(1, 28):
    _h = [(a, b) for a, b, c in COMP if c == _t]
    SPLIT[_t] = _h[0] if _h else (0, CHO.index(JONG[_t]))
VCOMP = [(JUNG.index(a), JUNG.index(b), JUNG.index(c)) for a, b, c in
         ('ㅗㅏㅘ', 'ㅗㅐㅙ', 'ㅗㅣㅚ', 'ㅜㅓㅝ', 'ㅜㅔㅞ', 'ㅜㅣㅟ', 'ㅡㅣㅢ')]


def ks_hangul():
    out = []
    for hi in range(0xB0, 0xC9):
        for lo in range(0xA1, 0xFF):
            try:
                ch = bytes([hi, lo]).decode('euc_kr')
            except UnicodeDecodeError:
                continue
            if '가' <= ch <= '힣':
                out.append(ch)
    assert len(out) == 2350
    return out


KS = ks_hangul()
KEY = [((ord(s) - 0xAC00) // 588 << 10) | ((ord(s) - 0xAC00) // 28 % 21 << 5) | (ord(s) - 0xAC00) % 28 for s in KS]
assert KEY == sorted(KEY)


class Ref:
    """파이썬 기준 조합기 — codes = KS 음절 2350 의 글꼴 번호(오름차순), j0 = 자모 40 첫 번호"""
    def __init__(s, codes, j0):
        assert list(codes) == sorted(codes) and len(codes) == 2350
        s.codes, s.j0 = list(codes), j0

    def syl(s, c, v, t):
        k = (c << 10) | (v << 5) | t
        i = bisect.bisect_left(KEY, k)
        return s.codes[i] if i < 2350 and KEY[i] == k else 0

    def combine(s, prev, ch, allow_split=True):
        k = ch - s.j0
        if not 0 <= k < 40:
            return None
        if s.j0 <= prev < s.j0 + 40:
            pk = prev - s.j0
            if pk < 19 and k >= 19:
                p = s.syl(pk, k - 19, 0)
                return (p, 0) if p else None
            return None
        i = bisect.bisect_left(s.codes, prev)
        if not (i < 2350 and s.codes[i] == prev):
            return None
        key = KEY[i]; c, v, t = key >> 10, key >> 5 & 31, key & 31
        if k < 19:
            if t == 0:
                jt = JONG_OF_CHO[k]
                if not jt:
                    return None
                p = s.syl(c, v, jt); return (p, 0) if p else None
            for a, b, cc in COMP:
                if a == t and b == k:
                    p = s.syl(c, v, cc); return (p, 0) if p else None
            return None
        V = k - 19
        if t == 0:
            for a, b, cc in VCOMP:
                if a == v and b == V:
                    p = s.syl(c, cc, 0); return (p, 0) if p else None
            return None
        if not allow_split:
            return None
        t1, c2 = SPLIT[t]
        p = s.syl(c, v, t1); n = s.syl(c2, V, 0)
        return (p, n) if p and n else None


ASM = r'''
entry:
  mov.l r8,@-r15
  mov.l r9,@-r15
  mov.l r10,@-r15
  mov.l r11,@-r15
  mov.l r12,@-r15
  mov.l r13,@-r15
  sts.l pr,@-r15
  mov.l #0x%(BASE)08x,r8
  bsr cellcode
  nop
  mov r0,r11
  mov.l #0xFFFF,r1
  mov #0x58,r0
  mov.l @(r0,r14),r2
  tst r2,r2
  bf full_path
  cmp/eq r1,r11
  bt go_ffff
  mov #0x4C,r0
  mov.l @(r0,r14),r12
  cmp/pl r12
  bf do_append
  add #-1,r12
  mov r12,r0
  add r0,r0
  mov.w @(r0,r14),r4
  extu.w r4,r4
  mov r11,r5
  bsr combine
  nop
  tst r0,r0
  bt do_append
  mov r1,r13
  mov r0,r5
  mov r12,r4
  bsr setcell
  nop
  tst r13,r13
  bt go_ok
  mov r13,r11
do_append:
  mov r11,r4
  bsr append
  nop
go_ok:
  mov.l #0x%(OK_END)08x,r0
  bra leave
  nop
go_ffff:
  mov.l #0x%(FFFF_END)08x,r0
  bra leave
  nop
full_path:
  cmp/eq r1,r11
  bt go_full
  mov #14,r0
  mov.w @(r0,r14),r4
  extu.w r4,r4
  mov r11,r5
  bsr combine
  nop
  tst r0,r0
  bt go_full
  tst r1,r1
  bf go_full
  mov r0,r5
  mov #7,r4
  bsr setcell
  nop
  bra go_ok
  nop
go_full:
  mov.l #0x%(FULL_END)08x,r0
leave:
  lds.l @r15+,pr
  mov.l @r15+,r13
  mov.l @r15+,r12
  mov.l @r15+,r11
  mov.l @r15+,r10
  mov.l @r15+,r9
  jmp @r0
  mov.l @r15+,r8

cellcode:
  mov #0x3C,r0
  mov.l @(r0,r14),r1
  mov.l #0x%(TABLE)08x,r2
  tst r1,r1
  bt cc_p0
  mov.l #204,r3
  add r3,r2
cc_p0:
  mov #0x44,r0
  mov.l @(r0,r14),r1
  shll2 r1
  add r1,r2
  add r1,r2
  add r1,r2
  mov #0x48,r0
  mov.l @(r0,r14),r1
  add r1,r1
  add r1,r2
  mov.w @r2,r0
  rts
  extu.w r0,r0

draw:
  sts.l pr,@-r15
  mov.l r13,@-r15
  mov #0,r1
  mov.l r1,@-r15
  mov.l r3,@-r15
  mov.l r1,@-r15
  mov.l #0x14800,r6
  mov.l #0x%(DRAW)08x,r0
  jsr @r0
  nop
  add #12,r15
  mov.l @r15+,r13
  lds.l @r15+,pr
  rts
  nop

setcell:
  sts.l pr,@-r15
  mov.l r12,@-r15
  mov.l r11,@-r15
  mov r4,r12
  mov r5,r11
  mov r12,r0
  add r0,r0
  mov.w r11,@(r0,r14)
  mov r12,r1
  shll r1
  mov r1,r5
  shll2 r1
  shll r1
  add r1,r5
  add #112,r5
  mov r5,r10
  mov #%(UNDERLINE)d,r4
  mov #0,r7
  mov #0,r3
  bsr draw
  nop
  mov r11,r4
  mov r10,r5
  mov.l #0xFF,r7
  mov #1,r3
  bsr draw
  nop
  mov.l @r15+,r11
  mov.l @r15+,r12
  lds.l @r15+,pr
  rts
  nop

append:
  sts.l pr,@-r15
  mov.l r11,@-r15
  mov r4,r11
  mov #0x6C,r0
  mov.l @(r0,r14),r5
  mov.l #0xFF,r7
  mov #1,r3
  bsr draw
  nop
  mov #0x64,r0
  mov.l @(r0,r14),r0
  mov.w r11,@(r0,r14)
  mov #0x4C,r0
  mov.l @(r0,r14),r1
  mov #7,r2
  cmp/eq r2,r1
  bf ap_more
  mov #1,r1
  mov #0x58,r0
  mov.l r1,@(r0,r14)
  bra ap_done
  nop
ap_more:
  add #1,r1
  mov.l r1,@(r0,r14)
  mov #0x64,r0
  mov.l @(r0,r14),r1
  add #2,r1
  mov.l r1,@(r0,r14)
  mov #0x68,r0
  mov.l @(r0,r14),r1
  add #18,r1
  mov.l r1,@(r0,r14)
  mov #0x6C,r0
  mov.l @(r0,r14),r1
  add #18,r1
  mov.l r1,@(r0,r14)
ap_done:
  mov.l @r15+,r11
  lds.l @r15+,pr
  rts
  nop

combine:
  sts.l pr,@-r15
  mov.l r9,@-r15
  mov.l r10,@-r15
  mov.l r11,@-r15
  mov.l r12,@-r15
  mov.l r13,@-r15
  mov.l #%(J0)d,r1
  mov r5,r9
  sub r1,r9
  mov #40,r2
  cmp/hs r2,r9
  bt c_fail
  mov r4,r3
  sub r1,r3
  cmp/hs r2,r3
  bt c_hangul
  mov #19,r2
  cmp/hs r2,r3
  bt c_fail
  cmp/hs r2,r9
  bf c_fail
  mov r3,r4
  mov r9,r5
  add #-19,r5
  mov #0,r6
  bsr syl
  nop
  bra c_ret1
  nop
c_hangul:
  bsr idxof
  nop
  cmp/pz r0
  bf c_fail
  add r0,r0
  mov.l #%(T_KEY)d,r1
  add r8,r1
  add r1,r0
  mov.w @r0,r3
  extu.w r3,r3
  mov r3,r10
  shlr8 r10
  shlr2 r10
  mov r3,r11
  shlr2 r11
  shlr2 r11
  shlr r11
  mov #31,r1
  and r1,r11
  mov r3,r12
  and r1,r12
  mov #19,r1
  cmp/hs r1,r9
  bt c_vowel
  tst r12,r12
  bf c_comp
  mov.l #%(T_JOC)d,r0
  add r8,r0
  mov.b @(r0,r9),r6
  extu.b r6,r6
  tst r6,r6
  bt c_fail
  mov r10,r4
  mov r11,r5
  bsr syl
  nop
  bra c_ret1
  nop
c_comp:
  mov.l #%(T_COMP)d,r13
  add r8,r13
  mov #%(N_COMP)d,r3
c_comp_l:
  mov.b @r13,r1
  cmp/eq r1,r12
  bf c_comp_n
  mov.b @(1,r13),r0
  cmp/eq r0,r9
  bf c_comp_n
  mov.b @(2,r13),r0
  extu.b r0,r6
  mov r10,r4
  mov r11,r5
  bsr syl
  nop
  bra c_ret1
  nop
c_comp_n:
  add #3,r13
  dt r3
  bf c_comp_l
  bra c_fail
  nop
c_vowel:
  add #-19,r9
  tst r12,r12
  bf c_split
  mov.l #%(T_VCOMP)d,r13
  add r8,r13
  mov #%(N_VCOMP)d,r3
c_v_l:
  mov.b @r13,r1
  cmp/eq r1,r11
  bf c_v_n
  mov.b @(1,r13),r0
  cmp/eq r0,r9
  bf c_v_n
  mov.b @(2,r13),r0
  extu.b r0,r5
  mov r10,r4
  mov #0,r6
  bsr syl
  nop
  bra c_ret1
  nop
c_v_n:
  add #3,r13
  dt r3
  bf c_v_l
  bra c_fail
  nop
c_split:
  mov r12,r0
  add r0,r0
  mov.l #%(T_SPLIT)d,r1
  add r8,r1
  add r0,r1
  mov.b @r1,r6
  extu.b r6,r6
  mov.b @(1,r1),r0
  extu.b r0,r13
  mov r10,r4
  mov r11,r5
  bsr syl
  nop
  tst r0,r0
  bt c_fail
  mov r0,r12
  mov r13,r4
  mov r9,r5
  mov #0,r6
  bsr syl
  nop
  tst r0,r0
  bt c_fail
  mov r0,r1
  mov r12,r0
  bra c_ret
  nop
c_ret1:
  tst r0,r0
  bt c_fail
  mov #0,r1
  bra c_ret
  nop
c_fail:
  mov #0,r0
  mov #0,r1
c_ret:
  mov.l @r15+,r13
  mov.l @r15+,r12
  mov.l @r15+,r11
  mov.l @r15+,r10
  mov.l @r15+,r9
  lds.l @r15+,pr
  rts
  nop

idxof:
  mov #0,r1
  mov.l #2350,r2
  mov.l #%(T_CODES)d,r6
  add r8,r6
i_loop:
  cmp/hs r2,r1
  bt i_none
  mov r1,r3
  add r2,r3
  shlr r3
  mov r3,r5
  add r5,r5
  mov r6,r0
  mov.w @(r0,r5),r7
  extu.w r7,r7
  cmp/eq r4,r7
  bt i_found
  cmp/hs r4,r7
  bt i_hi
  mov r3,r1
  add #1,r1
  bra i_loop
  nop
i_hi:
  mov r3,r2
  bra i_loop
  nop
i_found:
  rts
  mov r3,r0
i_none:
  rts
  mov #-1,r0

syl:
  mov r4,r7
  shll8 r7
  shll2 r7
  mov r5,r0
  shll2 r0
  shll2 r0
  shll r0
  or r0,r7
  or r6,r7
  mov #0,r1
  mov.l #2350,r2
  mov.l #%(T_KEY)d,r6
  add r8,r6
s_loop:
  cmp/hs r2,r1
  bt s_none
  mov r1,r3
  add r2,r3
  shlr r3
  mov r3,r4
  add r4,r4
  mov r6,r0
  mov.w @(r0,r4),r5
  extu.w r5,r5
  cmp/eq r7,r5
  bt s_found
  cmp/hs r7,r5
  bt s_hi
  mov r3,r1
  add #1,r1
  bra s_loop
  nop
s_hi:
  mov r3,r2
  bra s_loop
  nop
s_found:
  mov.l #%(T_CODES)d,r0
  add r8,r0
  add r4,r0
  mov.w @r0,r0
  rts
  extu.w r0,r0
s_none:
  rts
  mov #0,r0
.pool
'''


def far(text):
    """bt/bf 를 «반대 조건 건너뛰기 + bra» 로 펴서 거리 제한 없앰(코드R 과 같음)"""
    out = []; n = 0
    for ln in text.split('\n'):
        q = ln.strip().split()
        if len(q) == 2 and q[0] in ('bt', 'bf'):
            n += 1; inv = 'bf' if q[0] == 'bt' else 'bt'
            out += ['  %s _f%d' % (inv, n), '  bra %s' % q[1], '  nop', '_f%d:' % n]
        else:
            out.append(ln)
    return '\n'.join(out)


def labels(text, base):
    import re
    pc = base; L = {}
    for ln in text.split('\n'):
        s = ln.split(';')[0].strip()
        if not s:
            continue
        m = re.match(r'^(\w+):$', s)
        if m:
            L[m.group(1)] = pc; continue
        if s == '.pool':
            continue
        pc += 4 if s.startswith('.long') else 2
    return L


def blob(base, codes, j0):
    """KANJI.FON 빈 칸에 넣을 코드+표 (base = 실행 주소). → (바이트, 정보)"""
    key = b''.join(struct.pack('>H', k) for k in KEY)
    cds = b''.join(struct.pack('>H', c) for c in codes)
    joc = bytes(JONG_OF_CHO) + b'\0'
    comp = b''.join(bytes(x) for x in COMP)
    vcomp = b''.join(bytes(x) for x in VCOMP)
    split = b''.join(bytes(x) for x in SPLIT)
    P = dict(BASE=base, OK_END=OK_END, FFFF_END=FFFF_END, FULL_END=FULL_END, TABLE=TABLE, DRAW=DRAW,
             UNDERLINE=UNDERLINE, J0=j0, N_COMP=len(COMP), N_VCOMP=len(VCOMP))
    names = ('T_KEY', 'T_CODES', 'T_JOC', 'T_COMP', 'T_VCOMP', 'T_SPLIT')
    for n in names:
        P[n] = 0
    for _ in range(4):
        code = sh2asm.assemble(far(ASM % P), base)
        o = (len(code) + 3) & ~3; lay = {}
        for n, d in zip(names, (key, cds, joc, comp, vcomp, split)):
            lay[n] = o; o += len(d); o = (o + 3) & ~3
        if all(P[k] == v for k, v in lay.items()):
            break
        P.update(lay)
    out = bytearray(code) + bytes(((len(code) + 3) & ~3) - len(code))
    for n, d in zip(names, (key, cds, joc, comp, vcomp, split)):
        out += bytes(P[n] - len(out)) + d
    P['size'] = len(out)
    P['labels'] = labels(far(ASM % P), base)
    return bytes(out), P


def stub(entry):
    s = sh2asm.assemble('''
      mov.l #0x%08x,r0
      jmp @r0
      nop
      .pool
    ''' % entry, HOOK)
    assert HOOK + len(s) <= 0x06015878, hex(HOOK + len(s))     # 0x06015878 = 표 읽기(원래 몸통) — 훅이 대신하므로 덮어도 되지만 짧게
    return s


def patch_bin(b0):
    """0.BIN 의 훅 자리 원본 확인 후 스텁으로"""
    o = HOOK - 0x06004000
    orig = bytes.fromhex('3DEC6DD22DD88F67')                 # add r14,r13 · mov.l @r13,r13 · tst r13,r13 · bf/s 0x06015920
    assert b0[o:o + 8] == orig, b0[o:o + 8].hex()
    return o


# ---------------- 시험 ----------------
def test():
    sys.stdout.reconfigure(encoding='utf-8')
    import random, sh2sim
    random.seed(1)
    # 가짜 배치: 빈 칸 오름차순(띄엄띄엄)
    free = sorted(random.sample(range(1500, 7800), 2390))
    j0 = 6418; codes = [c for c in free if not j0 <= c < j0 + 40][:2350]
    R = Ref(codes, j0)
    base = FONT_BASE + 6458 * 32
    bl, P = blob(base, codes, j0)
    print('코드+표 %d B (%d칸) · 코드 %d B' % (len(bl), (len(bl) + 31) // 32, P['T_KEY']))
    mem = sh2sim.Mem(); mem.add(0x00200000, 0x100000); mem.add(0x06000000, 0x100000)
    for k, v in enumerate(bl):
        mem.w8(base + k, v)
    L = P['labels']
    # 1) combine 대조
    bad = n = 0
    prevs = [j0 + k for k in range(40)] + random.sample(codes, 800) + [0, 1, 0x6F]
    for pv in prevs:
        for k in range(40):
            ch = j0 + k
            regs = [0] * 16; regs[4] = pv; regs[5] = ch; regs[8] = base; regs[15] = 0x060FF000
            rr, _ = sh2sim.run(mem, L['combine'], regs=regs)
            got = (rr[0] & 0xFFFF, rr[1] & 0xFFFF); exp = R.combine(pv, ch) or (0, 0)
            n += 1
            if got != exp:
                bad += 1
                if bad < 8:
                    print('다름', pv, k, got, exp)
    print('combine 대조 %d건 · 다름 %d' % (n, bad))
    # 2) 입력 순서 — 프레임(r14) 흉내, 표에 자모 한 칸씩
    F = 0x060F0000
    TB = TABLE
    for i in range(408):
        mem.w8(TB + i, 0)
    drawn = []

    def drawf(r, m):
        sp = r[15]
        drawn.append((r[4], r[5], r[6], r[7] & 0xFF, m.r32(sp + 8), m.r32(sp + 4), m.r32(sp)))

    def typing(seq):
        for o in range(0, 0x78, 4):
            mem.w32(F + o, 0)
        mem.w32(F + 0x68, 94); mem.w32(F + 0x6C, 112)
        res = []; drawn.clear()
        for x in seq:
            code = 0xFFFF if x == '終' else j0 + JAMO.index(x)
            mem.w16(TB, code)                          # 쪽 0·열 0·줄 0
            regs = [0] * 16; regs[14] = F; regs[15] = 0x060FE000; regs[12] = 5; regs[8] = 0x1111
            exits = {}
            for nm, a in (('ok', OK_END), ('ffff', FFFF_END), ('full', FULL_END)):
                def mk(nm):
                    def f(r, m): raise StopIteration(nm)
                    return f
                exits[a] = mk(nm)
            calls = {DRAW: drawf}; calls.update(exits)
            try:
                sh2sim.run(mem, P['labels']['entry'], regs=regs, calls=calls, limit=2_000_000)
                res.append('?')
            except StopIteration as e:
                res.append(str(e))
        nm = [mem.r16(F + 2 * i) for i in range(8)]
        inv = {c: KS[i] for i, c in enumerate(codes)}
        s = ''.join('_' if not c else JAMO[c - j0] if j0 <= c < j0 + 40 else inv.get(c, '?') for c in nm)
        return s, res, mem.r32(F + 0x4C), mem.r32(F + 0x58)
    cases = (('ㅊㅓㄹㅅㅜ', '철수______'), ('ㄱㅣㅁㅊㅓㄹㅅㅜ', '김철수_____'), ('ㄷㅏㄹㄱ', '닭_______'), ('ㄷㅏㄹㄱㅏ', '달가______'),
             ('ㄱㅗㅏ', '과_______'), ('ㅇㅢㅅㅏ', '의사______'), ('ㅂㅏㄱㅁㅜㄹㅇㅓ', '박물어_____'),
             ('ㄱㅏㄱㅏㄱㅏㄱㅏㄱㅏㄱㅏㄱㅏㄱㅏ', '가가가가가가가가'), ('ㄱㅏㄱㅏㄱㅏㄱㅏㄱㅏㄱㅏㄱㅏㄱㅏㄴ', '가가가가가가가간'),
             ('ㄱㅏㄱㅏㄱㅏㄱㅏㄱㅏㄱㅏㄱㅏㄱㅏㄴㅏ', '가가가가가가가간'), ('ㄱㅏ終', '가_______'))
    allok = True
    for seq, exp in cases:
        got, res, ln, full = typing(seq)
        ok = got == exp; allok &= ok
        print('OK ' if ok else '다름', seq, '→', got, '길이', ln, '다참', full, '끝', ''.join(x[0] for x in res[-3:]))
    print('그리기 예(마지막 시험):', [(c, x, hex(y), z, a, b, cc) for c, x, y, z, a, b, cc in drawn[-3:]])
    return bad == 0 and allok


if __name__ == '__main__':
    if sys.argv[1:] == ['test']:
        sys.exit(0 if test() else 1)
