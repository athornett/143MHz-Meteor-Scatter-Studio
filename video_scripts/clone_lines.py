"""Speak the male narrator's lines in a cloned voice (Coqui XTTS-v2, on this PC).
usage: python clone_lines.py <voice sample .wav> <video folder> [line id ...]
Writes <video folder>/wav_clone/II_JJ.wav (16 kHz mono, like the other narration)."""
import json, os, re, subprocess, sys, time

sample, V = sys.argv[1], sys.argv[2]
only = set(sys.argv[3:])
os.environ.setdefault('COQUI_TOS_AGREED', '1')   # XTTS-v2 licence (CPML, non-commercial), agreed by the user
from TTS.api import TTS

script = json.load(open(os.path.join(V, 'script.json'), encoding='utf-8'))
out = os.path.join(V, 'wav_clone')
os.makedirs(out, exist_ok=True)
t0 = time.time()
tts = TTS('tts_models/multilingual/multi-dataset/xtts_v2')
print('model loaded in %.0f s' % (time.time() - t0), flush=True)


def plain(ssml):
    t = re.sub(r'<break[^>]*/>', ' ... ', ssml)
    t = re.sub(r'<[^>]+>', '', t)
    t = t.replace('U T C', 'U.T.C.').replace('C plus plus', 'C++')
    return re.sub(r'\s+', ' ', t).strip()


for i, sc in enumerate(script):
    for j, ln in enumerate(sc['lines']):
        lid = '%02d_%02d' % (i, j)
        if ln[2] != 'George' or (only and lid not in only):
            continue
        txt = plain(ln[1])
        tmp = os.path.join(out, lid + '_24k.wav')
        t1 = time.time()
        tts.tts_to_file(text=txt, speaker_wav=sample, language='en', file_path=tmp, split_sentences=True)
        subprocess.run(['ffmpeg', '-loglevel', 'error', '-y', '-i', tmp, '-ar', '16000', '-ac', '1',
                        os.path.join(out, lid + '.wav')], check=True)
        os.remove(tmp)
        print('%s  %.0f s  %s' % (lid, time.time() - t1, txt[:70]), flush=True)
print('all done in %.0f s' % (time.time() - t0))
