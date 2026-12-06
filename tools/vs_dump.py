# -*- coding: utf-8 -*-
"""받아쓰기 → 번역용 목록(시작·끝·글, 재생 창 밖 X) work/voicesub/dump/<이야기>.txt
  python -X utf8 tools/vs_dump.py 9 19 ..."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import disc, vs_hook as V
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def reseg(segs):
    """긴 구간을 낱말 시각으로 다시 자름: 쉼 ≥0.5초, 。？！ 뒤(12자↑), 、 뒤(30자↑), 45자↑"""
    out = []
    for s in segs:
        ws = s[5]
        if len(s[2]) <= 40 or not ws:
            out.append((s[0], s[1], s[2])); continue
        cur = []
        for k, (a, b, w) in enumerate(ws):
            cur.append((a, b, w))
            txt = ''.join(x[2] for x in cur).strip()
            gap = ws[k + 1][0] - b if k + 1 < len(ws) else 9
            if gap >= 0.5 or (txt[-1:] in '。？！?!' and len(txt) >= 12) or (txt[-1:] == '、' and len(txt) >= 30) or len(txt) >= 45:
                out.append((cur[0][0], cur[-1][1], txt)); cur = []
        if cur:
            out.append((cur[0][0], cur[-1][1], ''.join(x[2] for x in cur).strip()))
    return out


def main():
    os.makedirs(os.path.join(ROOT, 'work/voicesub/dump'), exist_ok=True)
    for st in [int(a) for a in sys.argv[1:]]:
        n = 0 if '/STORY%03d/INSTRUCT.DAT' % st in disc.files(0) else 1
        t0 = V.pcm_starts(n, st); lim = V.pcm_starts.stop
        out = []
        for pc in sorted(t0):
            k = 'STORY%03d_PCM_%03d' % (st, pc)
            d = json.load(open(os.path.join(ROOT, 'work/voicesub/asr', k + '.json'), encoding='utf-8'))
            win = (lim[pc] - t0[pc]) / 60
            out.append('## %s 창 %.1f초' % (k, win))
            for a, b, t in reseg(d['segs']):
                out.append('%s%.1f\t%.1f\t%s' % ('X ' if a >= win else '', a, b, t))
        open(os.path.join(ROOT, 'work/voicesub/dump/%03d.txt' % st), 'w', encoding='utf-8').write('\n'.join(out) + '\n')
        print(st, len(out))


if __name__ == '__main__':
    main()
