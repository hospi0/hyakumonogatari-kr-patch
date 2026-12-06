# -*- coding: utf-8 -*-
r"""백물어 동영상 대사 듣기 확인 페이지 (2026-12-06) — 기계 받아쓰기가 흐린 줄을 하스피가 들으며 적게
  1) work/movies/sub.tsv 의 ⚠ 줄: 앞뒤 1.5초 붙인 소리 + 받아쓰기 추정·지금 번역 + 입력 칸
  2) 자막 줄이 하나도 없는 영상: 소리 전체(받아쓰기가 환각만 낸 것 — 정말 말이 없는지)
  소리 = work/movies/wav (영상에서 뽑은 것) → opus 로 페이지에 넣음. «결과 복사» = «번호\t들은 말» 줄들.
  python tools/movie_listen.py → work/check/동영상대사_확인.html
"""
import base64, csv, html, json, os, subprocess, sys, tempfile, wave
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
FF = r'C:\claude\utils\ffmpeg-9.0.1-essentials_build\bin\ffmpeg.exe'
MV = os.path.join(ROOT, 'work', 'movies')

CSS = """:root{--bg:#f6f5f2;--fg:#1d1d1b;--mut:#6b6a66;--card:#fff;--line:#dedbd4;--acc:#b4441c}
@media (prefers-color-scheme:dark){:root{--bg:#1b1a19;--fg:#ece9e3;--mut:#a29e96;--card:#262523;--line:#3a3835;--acc:#e0774f}}
body{margin:0;background:var(--bg);color:var(--fg);font:15px/1.5 system-ui,"Malgun Gothic",sans-serif}
main{max-width:980px;margin:0 auto;padding:16px}h1{font-size:20px;margin:8px 0}h2{font-size:17px;margin:24px 0 4px}p.note{color:var(--mut);margin:4px 0 16px}
.bar{position:sticky;top:0;background:var(--bg);padding:8px 0;border-bottom:1px solid var(--line);display:flex;gap:12px;align-items:center;z-index:2}
button{font:inherit;padding:6px 12px;border:1px solid var(--acc);background:var(--acc);color:#fff;border-radius:6px;cursor:pointer}
.row{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:10px 12px;margin:10px 0}.row.done{opacity:.55}
.hd{display:flex;gap:10px;align-items:center;flex-wrap:wrap}.id{font-weight:600;font-family:ui-monospace,Consolas,monospace}
.meta{color:var(--mut);font-size:13px}audio{height:32px;max-width:100%}
.g{display:grid;grid-template-columns:96px 1fr;gap:4px 8px;margin-top:6px;font-size:14px}.g>span{color:var(--mut)}
input.t{font:inherit;width:100%;box-sizing:border-box;padding:5px 8px;border:1px solid var(--line);border-radius:5px;background:var(--bg);color:var(--fg)}
label{font-size:13px;color:var(--mut)}textarea{width:100%;height:140px;box-sizing:border-box;font:12px ui-monospace,Consolas,monospace;background:var(--card);color:var(--fg);border:1px solid var(--line);margin-top:12px}"""

JS = r"""function copyOut(){const L=[];document.querySelectorAll('.row').forEach(r=>{const t=r.querySelector('input.t').value.trim(),s=r.querySelector('input.s').checked;if(t||s)L.push(r.dataset.id+'\t'+(s?'(말 없음)':t))});
const txt=L.join('\n');document.getElementById('out').value=txt;
navigator.clipboard.writeText(txt).then(()=>{document.getElementById('msg').textContent=L.length+'줄 복사됨'},()=>{document.getElementById('msg').textContent='아래 칸에서 복사해 주세요'})}
document.addEventListener('input',e=>{const r=e.target.closest('.row');if(r){const t=r.querySelector('input.t').value.trim(),s=r.querySelector('input.s').checked;r.classList.toggle('done',!!(t||s))}});"""


def clip_opus(nm, a=None, b=None):
    w = os.path.join(MV, 'wav', nm + '.wav')
    fd, out = tempfile.mkstemp(suffix='.ogg'); os.close(fd)
    cmd = [FF, '-y', '-loglevel', 'error']
    if a is not None:
        cmd += ['-ss', '%.2f' % a, '-to', '%.2f' % b]
    cmd += ['-i', w, '-ac', '1', '-c:a', 'libopus', '-b:a', '24k', out]
    subprocess.run(cmd, check=True)
    d = open(out, 'rb').read(); os.remove(out)
    return base64.b64encode(d).decode()


def dur(nm):
    w = wave.open(os.path.join(MV, 'wav', nm + '.wav')); return w.getnframes() / w.getframerate()


def row(rid, title, meta, b64, guess, ko, nolabel):
    return ('<div class="row" data-id="%s"><div class="hd"><span class="id">%s</span><span class="meta">%s</span>'
            '<audio controls preload="none" src="data:audio/ogg;base64,%s"></audio></div>'
            '<div class="g"><span>받아쓰기 추정</span><div>%s</div><span>지금 자막</span><div>%s</div>'
            '<span>들은 말</span><input class="t" placeholder="들은 대로 적기(일본어 또는 한국어 뜻) — 추정이 맞으면 «맞음»">'
            '<span></span><label><input class="s" type="checkbox"> %s</label></div></div>'
            % (html.escape(rid), html.escape(title), html.escape(meta), b64, html.escape(guess), html.escape(ko), nolabel))


def main():
    sys.stdout.reconfigure(encoding='utf-8')
    rows = list(csv.DictReader(open(os.path.join(MV, 'sub.tsv'), encoding='utf-8'), delimiter='\t'))
    body = ['<h2>1. 흐린 줄 (앞뒤 1.5초 포함)</h2>']; n = 0
    for i, r in enumerate(rows, 2):
        if '⚠' not in r['비고']:
            continue
        a, b = float(r['시작']), float(r['끝']); D = dur(r['파일'])
        body.append(row('%d' % i, '%s  %.1f~%.1f초' % (r['파일'], a, b), r['비고'], clip_opus(r['파일'], max(0, a - 1.5), min(D, b + 1.5)),
                        r['JP'], r['KO'], '자막 필요 없음(말 아님·소리만)'))
        n += 1
    has = {r['파일'] for r in rows}
    asr = json.load(open(os.path.join(MV, 'asr2.json'), encoding='utf-8'))
    body.append('<h2>2. 자막이 하나도 없는 영상 (받아쓰기가 «감사합니다»·«BGM» 같은 헛소리만 냄 — 정말 말이 없는지)</h2>')
    m = 0
    for f in sorted(os.listdir(os.path.join(MV, 'wav'))):
        nm = f[:-4]
        if nm in has:
            continue
        g = ' / '.join(s[2] for s in asr.get(nm, []))[:200] or '(없음)'
        body.append(row(nm, nm, '%.0f초' % dur(nm), clip_opus(nm), g, '', '말 없음(음악·효과음뿐)'))
        m += 1
    page = ('<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>백물어 동영상 대사 확인</title><style>' + CSS + '</style></head><body><main><h1>백물어 동영상 대사 확인</h1>'
            '<p class="note">기계 받아쓰기가 흐린 줄 %d개와 자막이 없는 영상 %d개입니다. 들어 보고 «들은 말»에 적거나(추정이 맞으면 «맞음»), '
            '말이 아니면 체크하세요. 다 하면 «결과 복사» → 대화창에 붙여 주세요. 다 안 해도 됩니다.</p>'
            '<div class="bar"><button onclick="copyOut()">결과 복사</button><span id="msg" class="meta"></span></div>' % (n, m) + ''.join(body) +
            '<textarea id="out" placeholder="결과 복사를 누르면 여기에도 나옵니다"></textarea></main><script>' + JS + '</script></body></html>')
    p = os.path.join(ROOT, 'work', 'check', '동영상대사_확인.html'); os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, 'w', encoding='utf-8').write(page)
    print('흐린 줄 %d · 자막 없는 영상 %d → %s (%d KB)' % (n, m, p, os.path.getsize(p) // 1024))


if __name__ == '__main__':
    main()
