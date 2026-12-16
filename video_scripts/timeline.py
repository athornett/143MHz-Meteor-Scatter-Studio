"""Lay the narration out on a 240 s timeline: timeline.json (for the page), narration.wav, captions.srt."""
import json, os, sys, wave
import numpy as np

V = os.path.dirname(os.path.abspath(__file__))
TOTAL, LEAD, TAIL, GAP_IN = 240.0, 2.5, 5.0, 0.5
script = json.load(open(os.path.join(V, 'script.json'), encoding='utf-8'))
CLONE = os.environ.get('CLONE')          # folder with cloned male-narrator lines (replaces George)
TEMPO = float(os.environ.get('TEMPO', '1'))  # speed-up for cloned lines if needed

clips = []
for i, sc in enumerate(script):
    for j, _ in enumerate(sc['lines']):
        cl = CLONE and script[i]['lines'][j][2] == 'George'
        vt = os.environ.get('VET') and script[i]['lines'][j][2] == 'Hazel'
        fn = os.path.join(V, CLONE if cl else (os.environ['VET'] if vt else 'wav'), '%02d_%02d.wav' % (i, j))
        if cl and TEMPO != 1:
            import subprocess
            tf = fn[:-4] + '_t.wav'
            subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', fn, '-af', 'atempo=%g' % TEMPO, tf], check=True)
            fn = tf
        with wave.open(fn) as w:
            rate, ch, sw = w.getframerate(), w.getnchannels(), w.getsampwidth()
            a = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16).astype(np.float32)
            if ch > 1:
                a = a.reshape(-1, ch).mean(1)
        # trim SAPI's leading/trailing silence
        nz = np.flatnonzero(np.abs(a) > 300)
        a = a[max(0, nz[0] - int(0.03 * rate)): nz[-1] + int(0.08 * rate)]
        clips.append((i, j, a, rate))

# loudness-match every line to the same speech RMS (cloned lines come out louder)
def srms(a):
    b = a[np.abs(a) > 300]
    return np.sqrt(np.mean(b ** 2)) if len(b) else 1.0
ref = np.median([srms(c[2]) for c in clips if script[c[0]]['lines'][c[1]][2] == 'Hazel'])
clips = [(i, j, a * (ref / srms(a)), r) for i, j, a, r in clips]

rate = clips[0][3]
speech = sum(len(c[2]) for c in clips) / rate
n_in = sum(len(sc['lines']) - 1 for sc in script)
n_between = len(script) - 1
gap_between = (TOTAL - LEAD - TAIL - speech - n_in * GAP_IN) / n_between
print('speech %.1f s, gap between scenes %.2f s' % (speech, gap_between))
assert gap_between > 0.8, 'narration too long'

t = LEAD
out = np.zeros(int(TOTAL * rate) + rate, np.float32)
scenes, srt = [], []
for i, sc in enumerate(script):
    s0 = 0.0 if i == 0 else t - gap_between / 2
    lines = []
    for j, ln in enumerate(sc['lines']):
        a = [c for c in clips if c[0] == i and c[1] == j][0][2]
        k = int(t * rate)
        out[k:k + len(a)] += a
        lines.append({'t0': round(t, 3), 't1': round(t + len(a) / rate, 3), 'text': ln[0], 'who': ln[2] if len(ln) > 2 else ''})
        srt.append((t, t + len(a) / rate, ln[0]))
        t += len(a) / rate + (GAP_IN if j < len(sc['lines']) - 1 else 0)
    t_end = TOTAL if i == len(script) - 1 else t + gap_between / 2
    scenes.append({'id': sc['id'], 'title': sc['title'], 't0': round(s0, 3), 't1': round(t_end, 3), 'lines': lines})
    t += gap_between

out = out[:int(TOTAL * rate)]
peak = np.abs(out).max()
out = out / peak * 0.89 * 32767
with wave.open(os.path.join(V, 'narration.wav'), 'wb') as w:
    w.setnchannels(1); w.setsampwidth(2); w.setframerate(rate)
    w.writeframes(out.astype(np.int16).tobytes())

json.dump({'total': TOTAL, 'scenes': scenes}, open(os.path.join(V, 'timeline.json'), 'w', encoding='utf-8'), indent=1)
with open(os.path.join(V, 'timeline.js'), 'w', encoding='utf-8') as fh:
    fh.write('window.TL=' + json.dumps({'total': TOTAL, 'scenes': scenes}) + ';\n')


def ts(x):
    ms = int(round(x * 1000))
    return '%02d:%02d:%02d,%03d' % (ms // 3600000, ms // 60000 % 60, ms // 1000 % 60, ms % 1000)


with open(os.path.join(V, 'captions.srt'), 'w', encoding='utf-8') as fh:
    for n, (a, b, x) in enumerate(srt, 1):
        fh.write('%d\n%s --> %s\n%s\n\n' % (n, ts(a), ts(b), x))
for s in scenes:
    print('%-9s %6.1f - %6.1f  (%4.1f s)' % (s['id'], s['t0'], s['t1'], s['t1'] - s['t0']))
