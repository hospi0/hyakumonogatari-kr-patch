# -*- coding: utf-8 -*-
r"""백물어 해설 음성 자막 훅 (2026-12-06 하스피 «음성자막훅») — VDP1 스프라이트 자막
배경(조사 docs/00_초기조사.md «해설 음성 자막»):
  해설 이야기 15편(002·009·019·028·035·044·052·059·066·074·082·087·090·099·102)은 대사 파일이 없고(0.BIN 깃발 표
  0x0607D16F[이야기] = 1 → TEXT.DAT 안 읽음) PCM 해설 + 그림 명령만 시계(0x0608BD14, 프레임)에 맞춰 돈다.
  글자 층 NBG0 은 이 이야기들에서 «그림 층»으로도 쓰여(0x08 w4=0, 0x03/0x04 켜고 끔) 대사 찍기(0x14)로는 가려진다.
방법:
  ① 깃발 표를 0 으로 → 그 폴더에 넣은 TEXT.DAT(자막 자료, 머리 'SUB1')가 0x002AA000 에 실린다.
  ② 이야기 매 프레임 루프 끝 slSynch 호출(0x0600F1E6 mov.l → 리터럴 0x0600F2C0 = 0x06051176)의 리터럴을 이 코드로.
     이 코드는 할 일 뒤 slSynch 로 꼬리 점프(PR 그대로) — 원래 코드 한 줄도 안 옮김.
  ③ 자막이 바뀌면 KANJI.FON(상주 0x002C3000) 글자로 4bpp 텍스처(VDP1 VRAM 0x76000, 296×34, 흰 글자 + 검은 1px 테두리)를
     그리고, 매 프레임 SGL slPushUnitMatrix → slDispSprite(위치·SPR_ATTR) → slPopMatrix 로 스프라이트를 넣는다.
     텍스처 번호 = (0x06074F00 − 현재 텍스처 표 주소 @0x060FFC3C)/8 — 0x06074F00 은 참조 없는 SGL 판 문자열 자리,
     빌더가 0.BIN 에 TEXTURE{296,34,0x76000/8,HV} 를 박는다. 색 = LUT(0x75FE0, RGB: 1 흰·2 검정).
  ④ 스프라이트(RGB) 우선순위 = PRISA S0(그림자 0x060FFDB0, 원래 6 < NBG0 7) → 자막 보이는 동안만 7, 끝나면 되돌림.
자료(TEXT.DAT, 빅엔디언): 'SUB1' · id u32 · N u32 · N×(시작 u32, 끝 u32, 글 위치 u32) · 글 = u16 글꼴 번호, 0 = 반칸 공백(8px),
  0xFFFE = 줄 바꿈(최대 2줄), 0xFFFF = 끝. 한 줄 ≤ 296px(글자 16px·공백 8px).
python tools/vs_hook.py test → 흉내기로 그리기·흐름 대조"""
import os, struct, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE); sys.path.insert(0, HERE)
import sh2asm
from name_hook import far, labels

NARR = [2, 9, 19, 28, 35, 44, 52, 59, 66, 74, 82, 87, 90, 99, 102]
FLAGS = 0x0607D16F                  # 0.BIN 대사 깃발 표[이야기 번호]
SYNC_LIT = 0x0600F2C0               # 루프 끝 slSynch 리터럴(0x0600F1E6 mov.l 하나만 참조)
SLSYNCH = 0x06051176
PUSHUNIT, POPM, DISPSPR = 0x06051F8A, 0x060523EC, 0x060515F6
TEXPTR = 0x060FFC3C                 # SGL GBR(0x060FFC00)+0x3C = 텍스처 표 주소
PRISA = 0x060FFDB0                  # SGL VDP2 그림자(0x060FFCC0)+0xF0
CLOCK = 0x0608BD14
SUBDATA = 0x002AA000
FONT = 0x002C3000
TEXX = 0x06074F00                   # 0.BIN «Ver-2.10 -g … SEGASATURN» 문자열 안(참조 0)
TEX_V = 0x76000; LUT_V = 0x75FE0    # VDP1 VRAM (이야기 텍스처 최대 0x5BAC0·동영상 0x70000 까지)
TW, TH, LINE = 296, 34, 18
STRIDE = TW // 2
POS_Y = 84                          # 화면 가운데(112)에서 아래로 — 텍스처 가운데 y = 196 (아래 여백 11px)
MAGIC = 0x53554231
# 18번 이야기 «거울 글» 켬/끔(2026-12-06 하스피 «z, 다음 쪽부터»): 원본은 이야기 번호 == 18 이면 글자를 좌우로 뒤집어 그림
#   (0x06006A72 글자 그리기 · 0x0600F964 넘김 아이콘 위치, 둘 다 CMP/EQ #0x12,R0). 훅이 Z(SGL 패드 push 비트 4, 0 = 눌림)로 깃발을 바꾸고,
#   쪽 찍는 중(0x0608B8B1 = 1)이 아닐 때만 두 비교값 바이트를 0x12(거울)/0x7F(맞는 이야기 없음 = 바로)로 다시 쓴다 → 다음 쪽부터.
#   이야기가 바뀌면 거울 켬(원본대로)으로 되돌림. SH-2 캐시는 명령·자료 통합형이라 바이트 쓰기가 바로 반영된다.
STORY = 0x0608BD10
PERPTR = 0x0604C62C                 # SGL 패드 자료 포인터(+2 눌림, +4 새로 눌림 — 0 = 눌림)
PRINTING = 0x0608B8B1
MIR_IMM = (0x06006A73, 0x0600F965)
NL, END = 0xFFFE, 0xFFFF

ASM = r'''
entry:
  sts.l pr,@-r15
  mov.l r8,@-r15
  mov.l r9,@-r15
  mov.l r10,@-r15
  mov.l r11,@-r15
  mov.l r12,@-r15
  mov.l r13,@-r15
  mov.l r14,@-r15
  mov.l #VARS,r14
  mov.l #%(STORY)d,r1
  mov.l @r1,r2
  mov.l @(28,r14),r0
  cmp/eq r2,r0
  bt mst
  mov.l r2,@(28,r14)
  mov #1,r0
  mov.l r0,@(24,r14)
mst:
  mov.l #%(PERPTR)d,r1
  mov.l @r1,r1
  mov.w @(4,r1),r0
  mov #16,r3
  tst r3,r0
  bf mnp
  mov.l @(24,r14),r0
  mov #1,r3
  xor r3,r0
  mov.l r0,@(24,r14)
mnp:
  mov.l #%(PRINTING)d,r1
  mov.b @r1,r0
  tst r0,r0
  bf mend
  mov.l @(24,r14),r0
  tst r0,r0
  mov #18,r0
  bf mput
  mov #127,r0
mput:
  mov.l #%(MIRA)d,r1
  mov.b r0,@r1
  mov.l #%(MIRB)d,r1
  mov.b r0,@r1
mend:
  mov.l #%(SUBDATA)d,r8
  mov.l @r8,r0
  mov.l #%(MAGIC)d,r1
  cmp/eq r1,r0
  bf off
  mov.l @(4,r8),r0
  mov.l @(0,r14),r1
  cmp/eq r0,r1
  bt same
  mov.l r0,@(0,r14)
  mov #-1,r1
  mov.l r1,@(8,r14)
  mov #0,r1
  mov.l r1,@(4,r14)
same:
  mov.l #%(CLOCK)d,r1
  mov.l @r1,r9
  mov.l @(12,r14),r1
  cmp/hs r1,r9
  bt fwd
  mov #0,r1
  mov.l r1,@(4,r14)
  mov #-1,r1
  mov.l r1,@(8,r14)
fwd:
  mov.l r9,@(12,r14)
  mov.l @(8,r8),r10
  mov.l @(4,r14),r11
adv:
  cmp/hs r10,r11
  bt none
  mov r11,r0
  shll2 r0
  mov r0,r12
  shll r0
  add r0,r12
  add r8,r12
  add #12,r12
  mov.l @(4,r12),r0
  cmp/hs r0,r9
  bf chk
  add #1,r11
  bra adv
  nop
chk:
  mov.l r11,@(4,r14)
  mov.l @r12,r0
  cmp/hs r0,r9
  bf lower
  mov.l @(8,r14),r0
  cmp/eq r0,r11
  bt draw
  mov.l r11,@(8,r14)
  mov.l @(8,r12),r4
  add r8,r4
  bsr render
  nop
draw:
  mov.l #%(PRISA)d,r1
  mov.w @r1,r0
  extu.w r0,r0
  mov r0,r3
  mov #7,r2
  and r2,r0
  cmp/eq #7,r0
  bt prok
  mov.l r0,@(16,r14)
  mov #1,r0
  mov.l r0,@(20,r14)
  or r2,r3
  mov.w r3,@r1
prok:
  mov.l #%(PUSHUNIT)d,r0
  jsr @r0
  nop
  tst r0,r0
  bt out
  mov.l #%(TEXPTR)d,r1
  mov.l @r1,r1
  mov.l #%(TEXX)d,r0
  sub r1,r0
  shlr2 r0
  shlr r0
  mov.l #ATTR,r5
  mov.w r0,@r5
  mov.l #POS,r4
  mov #0,r6
  mov.l #%(DISPSPR)d,r0
  jsr @r0
  nop
  mov.l #%(POPM)d,r0
  jsr @r0
  nop
  bra out
  nop
none:
  mov.l r11,@(4,r14)
lower:
off:
  mov.l @(20,r14),r0
  tst r0,r0
  bt out
  mov #0,r0
  mov.l r0,@(20,r14)
  mov.l #%(PRISA)d,r1
  mov.w @r1,r0
  extu.w r0,r0
  mov #-8,r2
  and r2,r0
  mov.l @(16,r14),r2
  or r2,r0
  mov.w r0,@r1
out:
  mov.l @r15+,r14
  mov.l @r15+,r13
  mov.l @r15+,r12
  mov.l @r15+,r11
  mov.l @r15+,r10
  mov.l @r15+,r9
  mov.l @r15+,r8
  lds.l @r15+,pr
  mov.l #%(SLSYNCH)d,r0
  jmp @r0
  nop
  .pool

render:
  sts.l pr,@-r15
  mov.l r8,@-r15
  mov.l r9,@-r15
  mov.l r10,@-r15
  mov.l r11,@-r15
  mov.l r12,@-r15
  mov.l r13,@-r15
  mov r4,r13
  mov.l #%(TEX)d,r1
  mov.l #%(TEXL)d,r2
  mov #0,r0
clr:
  mov.l r0,@r1
  add #4,r1
  dt r2
  bf clr
  mov.l #%(LUT)d,r1
  mov.l #0x0000FFFF,r2
  mov.l r2,@r1
  mov.l #0x80000000,r2
  mov.l r2,@(4,r1)
  mov.l r0,@(8,r1)
  mov.l r0,@(12,r1)
  mov.l r0,@(16,r1)
  mov.l r0,@(20,r1)
  mov.l r0,@(24,r1)
  mov.l r0,@(28,r1)
  mov r13,r1
  mov #1,r10
  mov.l #0xFFFE,r3
cnt:
  mov.w @r1+,r0
  extu.w r0,r0
  cmp/hs r3,r0
  bf cnt
  cmp/eq r3,r0
  bf cntd
  add #1,r10
  bra cnt
  nop
cntd:
  mov #0,r12
  mov r10,r0
  cmp/eq #1,r0
  bf line
  mov.l #%(ROWB)d,r12
line:
  mov r13,r1
  mov #0,r11
wl:
  mov.w @r1+,r0
  extu.w r0,r0
  cmp/hs r3,r0
  bt wd
  tst r0,r0
  bt w8
  add #16,r11
  bra wl
  nop
w8:
  add #8,r11
  bra wl
  nop
wd:
  mov.l #%(TW)d,r0
  sub r11,r0
  shlr r0
  mov #-8,r2
  and r2,r0
  shlr r0
  mov.l #%(TEX)d,r9
  add r12,r9
  add r0,r9
dl:
  mov.w @r13+,r0
  extu.w r0,r0
  mov.l #0xFFFE,r3
  cmp/hs r3,r0
  bt dend
  tst r0,r0
  bt dsp
  mov r0,r4
  mov r9,r5
  bsr glyph
  nop
  add #8,r9
  bra dl
  nop
dsp:
  add #4,r9
  bra dl
  nop
dend:
  cmp/eq r3,r0
  bf rdone
  mov.l #%(ROWB)d,r0
  add r0,r12
  bra line
  nop
rdone:
  mov.l @r15+,r13
  mov.l @r15+,r12
  mov.l @r15+,r11
  mov.l @r15+,r10
  mov.l @r15+,r9
  mov.l @r15+,r8
  lds.l @r15+,pr
  rts
  nop
  .pool

glyph:
  mov.l r8,@-r15
  mov.l #SPTAB,r8
  shll2 r4
  shll2 r4
  shll r4
  mov.l #%(FONT)d,r0
  add r0,r4
  mov #16,r6
  mov #0,r1
  mov.w @r4+,r2
  extu.w r2,r2
grow:
  mov #0,r3
  dt r6
  bt glast
  mov.w @r4+,r3
  extu.w r3,r3
glast:
  mov r1,r0
  or r2,r0
  or r3,r0
  mov r0,r7
  shll r7
  or r0,r7
  shlr r0
  or r0,r7
  not r2,r0
  and r0,r7
  mov r7,r0
  shlr8 r0
  shll2 r0
  mov.l @(r0,r8),r1
  shll r1
  mov r2,r0
  shlr8 r0
  shll2 r0
  mov.l @(r0,r8),r0
  or r0,r1
  mov.l r1,@r5
  mov r7,r0
  extu.b r0,r0
  shll2 r0
  mov.l @(r0,r8),r1
  shll r1
  mov r2,r0
  extu.b r0,r0
  shll2 r0
  mov.l @(r0,r8),r0
  or r0,r1
  mov.l r1,@(4,r5)
  mov.l #%(STRIDE)d,r0
  add r0,r5
  mov r2,r1
  mov r3,r2
  tst r6,r6
  bf grow
  mov.l @r15+,r8
  rts
  nop
  .pool
'''
DATA_NAMES = ('VARS', 'ATTR', 'POS', 'SPTAB')


def sptab():
    out = bytearray()
    for b in range(256):
        v = 0
        for i in range(8):
            if b >> (7 - i) & 1:
                v |= 1 << (28 - 4 * i)
        out += struct.pack('>I', v)
    return bytes(out)


def blob(base):
    """코드 + 변수·SPR_ATTR·위치·펼침 표 → (bytes, 정보)"""
    vars_ = struct.pack('>9I', 0, 0, 0xFFFFFFFF, 0, 0, 0, 1, 0, 0)   # id·k·cur·last·saved·raised · 거울 켬·마지막 이야기·(예비)
    attr = struct.pack('>5H', 0, 0x0088, LUT_V >> 3, 0, 0x0002) + b'\0\0'
    pos = struct.pack('>4i', 0, POS_Y << 16, 160 << 16, 1 << 16)
    datas = (vars_, attr, pos, sptab())
    P = dict(SUBDATA=SUBDATA, MAGIC=MAGIC, CLOCK=CLOCK, PRISA=PRISA, PUSHUNIT=PUSHUNIT, TEXPTR=TEXPTR, TEXX=TEXX,
             DISPSPR=DISPSPR, POPM=POPM, SLSYNCH=SLSYNCH, TEX=0x25C00000 + TEX_V, TEXL=TW * TH // 8,
             LUT=0x25C00000 + LUT_V, ROWB=LINE * STRIDE, TW=TW, STRIDE=STRIDE, FONT=FONT,
             STORY=STORY, PERPTR=PERPTR, PRINTING=PRINTING, MIRA=MIR_IMM[0], MIRB=MIR_IMM[1])
    lay = {n: 0 for n in DATA_NAMES}
    for _ in range(4):
        txt = far(ASM % P)
        for n in DATA_NAMES:
            txt = txt.replace('#%s,' % n, '#0x%08x,' % lay[n])
        code = sh2asm.assemble(txt, base)
        o = (len(code) + 3) & ~3; new = {}
        for n, d in zip(DATA_NAMES, datas):
            new[n] = base + o; o += (len(d) + 3) & ~3
        if new == lay:
            break
        lay = new
    out = bytearray(code) + bytes(((len(code) + 3) & ~3) - len(code))
    for n, d in zip(DATA_NAMES, datas):
        out += bytes(lay[n] - base - len(out)) + d
    L = labels(txt, base); L.update(lay)
    return bytes(out), L


def texture_entry():
    return struct.pack('>4H', TW, TH, TEX_V >> 3, (TW // 8) << 8 | TH)


def patch_0bin(m, entry, stories):
    """0.BIN 바이트열 m(bytearray) 에: slSynch 리터럴 → entry · 자막 넣은 해설 이야기 깃발 0(TEXT.DAT 없으면 GFS 오류 — 넣은 것만) · 텍스처 표 칸"""
    o = SYNC_LIT - 0x06004000
    assert struct.unpack_from('>I', m, o)[0] == SLSYNCH, hex(struct.unpack_from('>I', m, o)[0])
    for a in MIR_IMM:
        assert m[a - 0x06004000 - 1:a - 0x06004000 + 1] == bytes.fromhex('8812'), hex(a)
    struct.pack_into('>I', m, o, entry)
    for s in stories:
        assert s in NARR
        f = FLAGS - 0x06004000 + s
        assert m[f] == 1, (s, m[f])
        m[f] = 0
    t = TEXX - 0x06004000
    assert m[t:t + 8] in (b'        ', texture_entry()), m[t - 12:t + 8]
    m[t:t + 8] = texture_entry()


def subdata(story, subs):
    """subs = [(시작 프레임, 끝 프레임, [줄 글꼴 번호 목록, …])] → TEXT.DAT"""
    subs = sorted(subs)
    for a, b in zip(subs, subs[1:]):
        assert a[1] <= b[0], ('자막 겹침', story, a[:2], b[:2])
    head = struct.pack('>III', MAGIC, 0x5100 + story, len(subs))
    tab = bytearray(); txt = bytearray()
    o0 = 12 + 12 * len(subs)
    for s, e, lines in subs:
        assert 0 < len(lines) <= 2 and s < e
        tab += struct.pack('>III', s, e, o0 + len(txt))
        for k, ln in enumerate(lines):
            w = sum(8 if c == 0 else 16 for c in ln)
            assert w <= TW and all(c < NL for c in ln), (story, s, w)
            txt += struct.pack('>%dH' % len(ln), *ln) + struct.pack('>H', NL if k < len(lines) - 1 else END)
    return head + bytes(tab) + bytes(txt)


# ---------------- 파이썬 기준 그리기 ----------------
def ref_texture(font, lines):
    """font = KANJI.FON bytes · lines = [[코드…]…] → TW×TH 값(0/1/2) 2차원"""
    img = [[0] * TW for _ in range(TH)]
    row0 = 0 if len(lines) == 2 else 1
    for k, ln in enumerate(lines):
        w = sum(8 if c == 0 else 16 for c in ln)
        x = ((TW - w) // 2) & ~7
        y0 = (row0 + k) * LINE
        for c in ln:
            if c == 0:
                x += 8; continue
            g = [struct.unpack_from('>H', font, c * 32 + 2 * yy)[0] for yy in range(16)]
            for yy in range(16):
                for xx in range(16):
                    ink = g[yy] >> (15 - xx) & 1
                    near = any(g[y2] >> (15 - x2) & 1 for y2 in range(yy - 1, yy + 2) for x2 in range(xx - 1, xx + 2)
                               if 0 <= y2 < 16 and 0 <= x2 < 16)
                    img[y0 + yy][x + xx] = 1 if ink else (2 if near else 0)
            x += 16
    return img


def test():
    sys.stdout.reconfigure(encoding='utf-8')
    import sh2sim, disc
    font = disc.read(0, '/KANJI.FON')
    base = FONT + 7000 * 32
    bl, L = blob(base)
    print('훅 %d B (%d칸) · 코드 %d B' % (len(bl), (len(bl) + 31) // 32, L['VARS'] - base))
    mem = sh2sim.Mem()
    mem.add(0x00200000, 0x100000); mem.add(0x06000000, 0x100000); mem.add(0x25C00000, 0x80000)
    for k, v in enumerate(font):
        mem.w8(FONT + k, v)
    for k, v in enumerate(bl):
        mem.w8(base + k, v)
    mem.w32(TEXPTR, 0x06069270); mem.w16(PRISA, 0x0506)
    mem.w32(PERPTR, 0x0604C868); mem.w16(0x0604C86A, 0xFFFF); mem.w16(0x0604C86C, 0xFFFF)
    for a in MIR_IMM:
        mem.w8(a - 1, 0x88); mem.w8(a, 0x12)
    # 자막 셋: 두 줄 · 한 줄(공백 섞임) · 한 줄 꽉
    import random
    random.seed(3)
    codes = [c for c in range(1410, 7800) if any(font[c * 32:c * 32 + 32])]
    S = [(100, 200, [random.sample(codes, 12), random.sample(codes, 7)]),
         (250, 300, [random.sample(codes, 5) + [0] + random.sample(codes, 4)]),
         (300, 400, [random.sample(codes, 18)])]
    dat = subdata(2, S)
    for k, v in enumerate(dat):
        mem.w8(SUBDATA + k, v)
    calls_log = []

    def push(r, m):
        r[0] = 1; calls_log.append('push')

    def disp(r, m):
        calls_log.append(('disp', m.r16(r[5]), m.r16(r[5] + 2), m.r16(r[5] + 4), m.r16(r[5] + 8),
                          [m.r32(r[4] + 4 * i) for i in range(4)], m.r16(PRISA)))

    def pop(r, m):
        calls_log.append('pop')

    def sync(r, m):
        calls_log.append('sync'); raise StopIteration
    calls = {PUSHUNIT: push, DISPSPR: disp, POPM: pop, SLSYNCH: sync}
    bad = 0
    for clock in (0, 99, 100, 150, 199, 200, 249, 250, 299, 300, 350, 399, 400, 1000, 120, 0):
        mem.w32(CLOCK, clock); calls_log.clear()
        regs = [0] * 16; regs[15] = 0x060FE000
        for i in range(8, 15):
            regs[i] = 0x1000 + i
        try:
            rr, _ = sh2sim.run(mem, L['entry'], regs=regs, calls=calls, stop=0xDEAD0000)
        except StopIteration:
            pass
        vis = next((i for i, s in enumerate(S) if s[0] <= clock < s[1]), None)
        drew = [c for c in calls_log if isinstance(c, tuple)]
        ok = (vis is None) == (not drew)
        if drew:
            d = drew[0]
            ok &= d[1] == (TEXX - 0x06069270) // 8 and d[2] == 0x0088 and d[3] == LUT_V >> 3 and d[4] == 2
            ok &= d[6] & 7 == 7
            img = [[0] * TW for _ in range(TH)]
            for y in range(TH):
                for x in range(TW):
                    b = mem.r8(0x25C00000 + TEX_V + y * STRIDE + x // 2)
                    img[y][x] = (b >> 4) if x % 2 == 0 else (b & 15)
            ok &= img == ref_texture(font, S[vis][2])
            ok &= mem.r32(0x25C00000 + LUT_V) == 0x0000FFFF and mem.r32(0x25C00000 + LUT_V + 4) == 0x80000000
        else:
            ok &= mem.r16(PRISA) == 0x0506
        ok &= calls_log[-1] == 'sync'
        print('시계 %4d 보임 %s → %s %s' % (clock, vis, 'OK' if ok else '틀림', [c if isinstance(c, str) else c[:5] for c in calls_log]))
        bad += not ok
    # 거울 켬/끔: (이야기, Z 새로 눌림, 찍는 중) → 기대 비교값
    def step(story, z, printing):
        mem.w32(STORY, story); mem.w16(0x0604C86C, 0xFFEF if z else 0xFFFF); mem.w8(PRINTING, printing)
        regs = [0] * 16; regs[15] = 0x060FE000
        try:
            sh2sim.run(mem, L['entry'], regs=regs, calls=calls, stop=0xDEAD0000)
        except StopIteration:
            pass
        return [mem.r8(a) for a in MIR_IMM]
    seq = [((18, 0, 0), 0x12), ((18, 1, 1), 0x12), ((18, 0, 1), 0x12), ((18, 0, 0), 0x7F), ((18, 0, 0), 0x7F),
           ((18, 1, 0), 0x12), ((18, 1, 0), 0x7F), ((5, 0, 0), 0x12), ((18, 0, 0), 0x12)]
    for (st, z, pr), want in seq:
        got = step(st, z, pr); ok = got == [want, want]
        print('거울 이야기 %d Z %d 찍는중 %d → %s %s' % (st, z, pr, [hex(g) for g in got], 'OK' if ok else '틀림'))
        bad += not ok
    print('틀림 %d' % bad)
    return bad


if __name__ == '__main__':
    if sys.argv[1:] == ['test']:
        sys.exit(test())


# ---------------- 빌더 연결 ----------------
def pcm_starts(n, story):
    """INSTRUCT 0x0D(소리 재생) 시각 → {PCM 번호: 시작 프레임}"""
    import disc
    fs = disc.files(n)
    ins = disc.read(n, '/STORY%03d/INSTRUCT.DAT' % story, fs)
    out = {}; ev = []; first = {}
    for i in range(0, len(ins), 28):
        w = struct.unpack('>14H', ins[i:i + 28])
        if w[2] in (0x0D, 0x0F, 0x10):
            ev.append((w[0] << 16 | w[1], w[2], w[3]))
        if w[2] == 0x0D and w[3] not in out:
            out[w[3]] = w[0] << 16 | w[1]; first[w[3]] = len(ev) - 1
    pcm_starts.stop = {}
    for pc, t in out.items():                       # 재생 창 끝 = 명령 순서상 그 뒤 첫 정지·다음 재생·끝 명령
        nx = [e for e, c, a in ev[first[pc] + 1:]]
        pcm_starts.stop[pc] = min(nx) if nx else 1 << 30
    return out


def wrap_px(s):
    """한 줄 ≤ TW px(글자 16·공백 8) — 넘치면 띄어쓰기에서 두 줄(가운데 가까이)"""
    px = lambda t: sum(8 if c == ' ' else 16 for c in t)
    if px(s) <= TW:
        return [s]
    P = '，．！？〜）』」…、。'
    cuts = [(i, i + 1) for i, c in enumerate(s) if c == ' '] +            [(i + 1, i + 1) for i, c in enumerate(s[:-1]) if c in P and s[i + 1] not in P + ' ']
    best = None
    for i, j in cuts:
        a, b = s[:i].rstrip(' '), s[j:].lstrip(' ')
        if px(a) <= TW and px(b) <= TW:
            k = abs(px(a) - px(b))
            if best is None or k < best[0]:
                best = (k, [a, b])
    if best is None:                                   # 두 줄 넘음 → 앞에서부터 줄 채우기(여러 줄, 호출자가 두 줄씩 나눔)
        out = []; cur = s
        while px(cur) > TW:
            ok = [(i, j) for i, j in cuts if px(cur[:i].rstrip(' ')) <= TW and i < len(cur)]
            ok = [(i, j) for i, j in [(i - (len(s) - len(cur)), j - (len(s) - len(cur))) for i, j in cuts] if 0 < i < len(cur) and px(cur[:i].rstrip(' ')) <= TW]
            if not ok:
                raise SystemExit('⛔ 자막 낱말이 한 줄 넘음: %s' % s)
            i, j = max(ok)
            out.append(cur[:i].rstrip(' ')); cur = cur[j:].lstrip(' ')
        return out + [cur]
    return best[1]


def split_chunks(s):
    """두 줄에 안 드는 글 → 각 조각이 두 줄 안에 드는 최소 조각 수, 문장 부호 뒤 우선·길이 균형"""
    import itertools
    P = '，．！？〜）』」…、。'
    cuts = sorted(set([i for i, c in enumerate(s) if c == ' '] + [i + 1 for i, c in enumerate(s[:-1]) if c in P and s[i + 1] not in P + ' ']))
    px = lambda t: sum(8 if c == ' ' else 16 for c in t)
    for k in range(2, 6):
        best = None
        for cs in itertools.combinations(cuts, k - 1):
            parts = []; a = 0
            for c in cs + (len(s),):
                parts.append(s[a:c].strip(' ')); a = c
            if any(not p_ for p_ in parts):
                continue
            try:
                ws = [wrap_px(p_) for p_ in parts]
            except SystemExit:
                continue
            if any(len(w) > 2 for w in ws):
                continue
            L = [px(p_) for p_ in parts]
            cost = max(L) - min(L) - 600 * sum(1 for c in cs if s[c - 1] in '．！？。…')   # 문장 끝에서 자르면 큰 이득
            if best is None or cost < best[0]:
                best = (cost, ws)
        if best:
            return best[1]
    raise SystemExit('⛔ 자막 나누기 실패: %s' % s)


def load_subs():
    import csv
    import glob
    rows = []
    for p in sorted(glob.glob(os.path.join(ROOT, 'work', 'voicesub', 'sub*.tsv'))):    # sub.tsv(002) + sub_NNN.tsv
        for r in csv.reader(open(p, encoding='utf-8'), delimiter='	', quoting=csv.QUOTE_NONE):
            if r and r[0].startswith('STORY') and len(r) > 4 and r[4].strip():
                rows.append(r)
    return rows


def build_files(enc, log=print):
    """→ ({디스크 n: {경로: TEXT.DAT}}, 자막 있는 이야기 목록)"""
    import layout as L, disc
    rows = load_subs()
    by = {}
    for r in rows:
        st, pc = r[0].split('_PCM_')
        by.setdefault(int(st[5:]), []).append((int(pc), float(r[1]), float(r[2]), r[4]))
    out = {0: {}, 1: {}}; stories = []
    for st in sorted(by):
        assert st in NARR, st
        n = 0 if '/STORY%03d/INSTRUCT.DAT' % st in disc.files(0) else 1
        t0 = pcm_starts(n, st)
        lim = dict(pcm_starts.stop)
        items = []
        for pc, a, b, ko in by[st]:
            s0 = t0[pc] + round(a * 60)
            if s0 >= lim[pc] - 12:
                log('  · 재생 창 밖이라 뺌: STORY%03d PCM%d %.1f초 %s' % (st, pc, a, ko)); continue
            items.append((s0, min(t0[pc] + round(b * 60), lim[pc]), ko, lim[pc]))
        items.sort()
        subs = []
        for k, (s, e, ko, lm) in enumerate(items):
            nxt = items[k + 1][0] if k + 1 < len(items) else 1 << 30
            e = min(e + 24, nxt, lm)                       # 0.4초 여운, 다음 자막 앞까지
            txt = L.squeeze(L.fullwidth(ko.strip()))
            hang = set(v for k2, v in getattr(enc, 'cmap', {}).items())
            for ch in txt:
                if not ('가' <= ch <= '힣') and ch != ' ' and enc(ch) in hang:
                    raise SystemExit('⛔ 자막 글자 «%s» 칸이 한글로 덮임(원문이 안 쓰는 칸) — 다른 글자로: %s' % (ch, ko))
            ls = wrap_px(txt)
            if len(ls) <= 2:
                subs.append((s, e, [[enc(ch) for ch in ln] for ln in ls])); continue
            groups = split_chunks(txt)                                     # 균형 있게 나눈 이어지는 자막, 시간은 글자 수 비례
            tot = sum(len(''.join(g)) for g in groups); t = s
            for gi, g in enumerate(groups):
                t2 = e if gi == len(groups) - 1 else t + round((e - s) * len(''.join(g)) / tot)
                subs.append((t, t2, [[enc(ch) for ch in ln] for ln in g])); t = t2
            log('  · 길어서 %d개로 이음: %s' % (len(groups), ko))
        dat = subdata(st, subs)
        out[n]['/STORY%03d/TEXT.DAT' % st] = dat; stories.append(st)
        log('  해설 자막 STORY%03d: %d개 · %d B · 음성 시작 %s' % (st, len(subs), len(dat), t0))
    return out, stories


def preview(fon, dats, out_dir, bg=None, every=1):
    """빌드 산출 글꼴·TEXT.DAT 로 자막을 화면(320×224, bg 그림 위)에 얹어 2배 PNG — 텍스처 = ref_texture(흉내기와 같음 검산됨)"""
    from PIL import Image
    os.makedirs(out_dir, exist_ok=True)
    pal = {1: (255, 255, 255), 2: (0, 0, 0)}
    made = []
    for path, dat in dats.items():
        st = int(path.split('/')[1][5:])
        n = struct.unpack_from('>I', dat, 8)[0]
        for k in range(0, n, every):
            s, e, o = struct.unpack_from('>III', dat, 12 + 12 * k)
            ws = []; lines = [[]]
            while True:
                c = struct.unpack_from('>H', dat, o)[0]; o += 2
                if c == END:
                    break
                if c == NL:
                    lines.append([]); continue
                lines[-1].append(c)
            img = ref_texture(fon, lines)
            scr = (Image.open(bg).convert('RGB').resize((320, 224)) if bg else Image.new('RGB', (320, 224), (40, 60, 80)))
            x0 = 160 - TW // 2; y0 = 112 + POS_Y - TH // 2
            px = scr.load()
            for y in range(TH):
                for x in range(TW):
                    v = img[y][x]
                    if v and 0 <= x0 + x < 320 and 0 <= y0 + y < 224:
                        px[x0 + x, y0 + y] = pal[v]
            fn = os.path.join(out_dir, 'STORY%03d_%03d_%05d.png' % (st, k, s))
            scr.resize((640, 448), Image.NEAREST).save(fn); made.append(fn)
    return made
