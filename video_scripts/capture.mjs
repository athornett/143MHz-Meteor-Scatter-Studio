// Drive Edge headless over the DevTools protocol: render each frame with VID.render(t), screenshot, pipe to ffmpeg.
// usage: node capture.mjs <page.html> <out.mp4|frames-dir> [fps] [t0] [t1]
import { spawn } from 'node:child_process';
import { writeFileSync, mkdirSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

const [page, out, fpsA, t0A, t1A] = process.argv.slice(2);
const FPS = +(fpsA || 30), T0 = +(t0A || 0), T1 = t1A ? +t1A : null;
const EDGE = 'C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe';
const port = 9300 + Math.floor(Math.random() * 500);
const prof = process.env.TEMP + '\\vidcap_' + port;
const edge = spawn(EDGE, ['--headless=new', `--remote-debugging-port=${port}`, `--user-data-dir=${prof}`, '--window-size=1920,1080',
  '--hide-scrollbars', '--force-device-scale-factor=1', '--allow-file-access-from-files', '--use-angle=d3d11', '--enable-gpu',
  '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader', '--no-first-run', '--mute-audio', 'about:blank'], { stdio: 'ignore' });
const sleep = ms => new Promise(r => setTimeout(r, ms));
let ws, id = 0; const pend = new Map();
for (let i = 0; i < 60; i++) {
  try { const l = await (await fetch(`http://127.0.0.1:${port}/json/list`)).json(); const p = l.find(x => x.type === 'page');
    if (p) { ws = new WebSocket(p.webSocketDebuggerUrl); break } } catch {} await sleep(250) }
await new Promise(r => ws.onopen = r);
ws.onmessage = e => { const m = JSON.parse(e.data); if (m.id && pend.has(m.id)) { pend.get(m.id)(m); pend.delete(m.id) } };
const cdp = (method, params = {}) => new Promise((res, rej) => { const i = ++id; pend.set(i, m => m.error ? rej(new Error(method + ': ' + m.error.message)) : res(m.result)); ws.send(JSON.stringify({ id: i, method, params })) });
const ev = async expr => { const r = await cdp('Runtime.evaluate', { expression: expr, awaitPromise: true, returnByValue: true }); if (r.exceptionDetails) throw new Error(JSON.stringify(r.exceptionDetails).slice(0, 800)); return r.result.value };

await cdp('Emulation.setDeviceMetricsOverride', { width: 1920, height: 1080, deviceScaleFactor: 1, mobile: false });
await cdp('Page.enable'); await cdp('Runtime.enable');
await cdp('Page.navigate', { url: pathToFileURL(page).href });
for (let i = 0; i < 240; i++) { if (await ev('!!(window.VID&&window.VID.ready)').catch(() => false)) break; await sleep(250) }
console.log('page ready; WebGL:', await ev('VID.gl()'));
await ev('document.fonts.ready.then(()=>1)');
const total = await ev('TL.total'), end = T1 ?? total, N = Math.round((end - T0) * FPS);
let ff = null; const toDir = !out.endsWith('.mp4');
if (toDir) mkdirSync(out, { recursive: true });
else ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-',
  '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', out], { stdio: ['pipe', 'inherit', 'inherit'] });
const t00 = Date.now();
for (let f = 0; f < N; f++) {
  const t = T0 + f / FPS; const sc = await ev(`VID.render(${t})`);
  const shot = await cdp('Page.captureScreenshot', { format: 'jpeg', quality: 93, clip: { x: 0, y: 0, width: 1920, height: 1080, scale: 1 } });
  const buf = Buffer.from(shot.data, 'base64');
  if (toDir) writeFileSync(`${out}/f_${t.toFixed(2)}_${sc}.jpg`, buf);
  else if (!ff.stdin.write(buf)) await new Promise(r => ff.stdin.once('drain', r));
  if (f % 150 === 0) console.log(`frame ${f}/${N} t=${t.toFixed(1)} ${sc} ${((Date.now() - t00) / 1000).toFixed(0)} s`);
}
if (ff) { ff.stdin.end(); await new Promise(r => ff.on('close', r)) }
ws.close(); edge.kill(); console.log('done', ((Date.now() - t00) / 1000).toFixed(0), 's');
process.exit(0);
