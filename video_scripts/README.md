# Video scripts

These scripts make the demonstration videos from a finished run's `3D_model` folder:

1. `tts2.ps1 -Dir .` speaks each line of `script.json` into `wav\` using the Windows OneCore voices.
   - `tts_vet.ps1` voices the Hazel lines as the veteran astronomer.
2. `timeline.py` lays the lines out on 240 s and writes `narration.wav`, `timeline.js` and `captions.srt`.
   - Set the environment variable `VET` to swap in the veteran-astronomer voice.
3. `mkpage.py` copies `out/3D_model` into `page/` and adds `timeline.js`, `video.css` and `director.js`.
4. `node capture.mjs page\index.html video_silent.mp4 30` renders the frames. Then mux the narration in with ffmpeg.
