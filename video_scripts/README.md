# Video scripts

These scripts make the demonstration videos from a finished run's `3D_model` folder:

1. `tts2.ps1 -Dir .` speaks each line of `script.json` into `wav\` using the Windows OneCore voices.
   - `tts_vet.ps1` voices the Hazel lines as the veteran astronomer.
   - `clone_lines.py <sample.wav> .` speaks the George lines in a cloned voice, using Coqui XTTS-v2 (CPML licence: non-commercial use only). Clone only your own voice, or the voice of someone who has agreed.
2. `timeline.py` lays the lines out on 240 s and writes `narration.wav`, `timeline.js` and `captions.srt`.
   - Set the environment variables `CLONE`, `VET` and `TEMPO` to swap in the other voices.
3. `mkpage.py` copies `out/3D_model` into `page/` and adds `timeline.js`, `video.css` and `director.js`.
4. `node capture.mjs page\index.html video_silent.mp4 30` renders the frames. Then mux the narration in with ffmpeg.
