# -*- coding: utf-8 -*-
r"""해설 음성(PCM) 받아쓰기 — large-v3 낱말 시각, VAD 끔 → work/voicesub/asr/<키>.json
  C:\claude\utils\whisper-venv\Scripts\python.exe tools/vs_asr.py STORY002_PCM_001 ..."""
import json, os, sys, wave
import numpy as np
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, 'work', 'voicesub', 'asr')


def main():
    from faster_whisper import WhisperModel
    os.makedirs(OUT, exist_ok=True)
    m = WhisperModel('large-v3', device='cuda', compute_type='float16')
    for k in sys.argv[1:]:
        w = wave.open(os.path.join(ROOT, 'work', 'audio', 'wav', k + '.wav'))
        a = np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(np.float32) / 32768
        segs, _ = m.transcribe(a, language='ja', beam_size=5, condition_on_previous_text=True, vad_filter=False,
                               word_timestamps=True, no_speech_threshold=0.9,
                               initial_prompt='稲川淳二です。これは本当にあった怖い話なんですね。')
        segs = [[round(s.start, 2), round(s.end, 2), s.text.strip(), round(s.no_speech_prob, 2), round(s.avg_logprob, 2),
                 [[round(x.start, 2), round(x.end, 2), x.word] for x in (s.words or [])]] for s in segs]
        json.dump({'key': k, 'segs': segs}, open(os.path.join(OUT, k + '.json'), 'w', encoding='utf-8'), ensure_ascii=False)
        print(k, len(segs), flush=True)


if __name__ == '__main__':
    main()
