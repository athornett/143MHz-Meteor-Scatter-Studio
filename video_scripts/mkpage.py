import os, shutil, re
V = os.path.dirname(os.path.abspath(__file__)); P = os.path.join(V, 'page')
shutil.rmtree(P, ignore_errors=True); shutil.copytree(os.path.join(V, '..', 'out', '3D_model'), P)
for f in ('video.css', 'timeline.js'): shutil.copy(os.path.join(V, f), P)
s = open(os.path.join(P, 'index.html'), encoding='utf-8').read()
s = s.replace('</head>', '<link rel="stylesheet" href="video.css">\n</head>', 1)
s = s.replace('<script src="data.js"></script>', '<script src="data.js"></script>\n<script src="timeline.js"></script>', 1)
d = open(os.path.join(V, 'director.js'), encoding='utf-8').read()
i = s.index('<script>\n{\nconst D=window.MS_DATA'); j = s.index('</script>', i); k = s.rindex('}', i, j)
s = s[:k] + '\n// ---- video director ----\n' + d + '\n' + s[k:]
open(os.path.join(P, 'index.html'), 'w', encoding='utf-8').write(s)
print('page built')
