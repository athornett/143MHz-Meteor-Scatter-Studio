# SPDX-License-Identifier: AGPL-3.0-only
# 143MHz Meteor Scatter Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt and LICENSING.txt.
"""143MHz Meteor Scatter Studio - ms_viewer - writes the interactive 3D model (a folder with index.html, data.js and
lib/ - three.js r128 and OrbitControls) and opens it in the web browser. The folder works with no internet when
lib/ holds the two library files (the program fetches them once, or they come with the offline bundle); otherwise
the page loads them from the internet.
Builds on: ms_logs, ms_geometry, ms_network."""
import json
import os
import shutil
import sys
import webbrowser
import numpy as np

_THIS = 'ms_viewer'      # this module's block ID


def _sib(name):
    """Another embedded module of this flowgraph, by its block ID (see ms_logs)."""
    import importlib.util
    me = __name__
    pre = me[:-len(_THIS)] if me.endswith('_' + _THIS) else os.environ.get('EZG_MODULE_PREFIX', '')
    for full in ([pre + name] if pre else []) + [name]:
        if full in sys.modules:
            return sys.modules[full]
    for full in ([pre + name] if pre else []) + [name]:
        fn = os.path.join(os.path.dirname(os.path.abspath(__file__)), full + '.py')
        if os.path.exists(fn):
            spec = importlib.util.spec_from_file_location(full, fn)
            mod = importlib.util.module_from_spec(spec)
            sys.modules[full] = mod
            spec.loader.exec_module(mod)
            return mod
    raise ImportError('embedded module "%s" not found - copy that block into this flowgraph too' % name)


LIBS = {
    'three.min.js': ('https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js',),
    'OrbitControls.js': ('https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/controls/OrbitControls.js',),
}
STATION = 'Lichfield Radio Observatory'
RECEIVER = '143.050 MHz Moxon, Spectrum Lab'
CREDIT = ('143MHz Meteor Scatter Studio V1.3 BETA (experimental) - Andrew Thornett (astronomy.me.uk), with the assistance of Claude AI '
          '(Anthropic). Free software, GNU AGPL-3.0. Coastlines are approximate; shower radiants and activity from the '
          'IMO working list (about); station position approximate.')
# Coastlines (lon, lat), simplified by hand: Great Britain, Ireland, the coast from Spain to Denmark, the
# Mediterranean coast of Spain, France and Italy, Corsica.
COAST = [
    [[1.4, 51.4], [1.75, 52.5], [1.7, 52.75], [0.6, 52.95], [0.3, 53.1], [0.1, 53.6], [-0.1, 54.0], [-0.6, 54.5],
     [-1.2, 54.65], [-1.5, 55.1], [-1.6, 55.6], [-2.0, 55.9], [-2.6, 56.0], [-2.8, 56.2], [-2.5, 56.6], [-2.0, 57.2],
     [-1.8, 57.6], [-2.5, 57.7], [-3.8, 57.6], [-3.4, 58.0], [-3.1, 58.6], [-4.4, 58.55], [-5.0, 58.6], [-5.2, 58.2],
     [-5.6, 57.6], [-5.7, 57.0], [-5.8, 56.6], [-5.5, 56.0], [-5.0, 55.7], [-4.9, 55.2], [-5.1, 54.8], [-4.4, 54.85],
     [-3.6, 54.9], [-3.2, 54.5], [-3.4, 54.2], [-2.9, 54.1], [-3.0, 53.7], [-3.1, 53.3], [-3.6, 53.3], [-4.3, 53.4],
     [-4.6, 53.2], [-4.2, 52.9], [-4.1, 52.5], [-4.0, 52.2], [-4.9, 52.0], [-5.2, 51.75], [-4.3, 51.6], [-3.4, 51.4],
     [-3.0, 51.5], [-3.3, 51.2], [-4.2, 51.2], [-5.0, 50.6], [-5.7, 50.05], [-5.0, 50.0], [-4.2, 50.35],
     [-3.5, 50.35], [-3.0, 50.7], [-2.0, 50.6], [-1.3, 50.75], [-0.4, 50.8], [0.3, 50.75], [1.0, 50.95],
     [1.4, 51.2], [1.4, 51.4]],
    [[-6.0, 52.2], [-6.2, 53.0], [-6.1, 53.6], [-6.0, 54.0], [-5.5, 54.4], [-5.8, 54.8], [-6.2, 55.2], [-7.3, 55.35],
     [-8.2, 55.1], [-8.6, 54.6], [-8.2, 54.4], [-9.0, 54.2], [-10.0, 54.2], [-9.9, 53.8], [-9.6, 53.4], [-9.9, 53.0],
     [-9.3, 52.6], [-9.9, 52.1], [-10.3, 51.8], [-9.6, 51.5], [-8.5, 51.6], [-7.5, 52.0], [-6.4, 52.2], [-6.0, 52.2]],
    [[-9.3, 43.0], [-8.0, 43.7], [-5.8, 43.6], [-3.8, 43.45], [-1.8, 43.4], [-1.4, 44.0], [-1.25, 44.6],
     [-1.2, 45.6], [-1.1, 46.2], [-2.1, 46.8], [-2.2, 47.2], [-3.0, 47.5], [-4.3, 47.8], [-4.7, 48.0], [-4.75, 48.4],
     [-4.0, 48.7], [-3.2, 48.85], [-2.4, 48.6], [-1.6, 48.65], [-1.4, 48.7], [-1.6, 49.2], [-1.9, 49.7],
     [-1.3, 49.65], [-1.1, 49.35], [-0.2, 49.3], [0.2, 49.5], [0.6, 49.85], [1.5, 50.2], [1.6, 50.9], [2.5, 51.1],
     [3.4, 51.4], [3.9, 51.6], [4.0, 52.0], [4.5, 52.5], [4.7, 53.0], [5.5, 53.4], [6.9, 53.5], [8.0, 53.6],
     [8.6, 53.9], [8.9, 54.0], [8.6, 54.5], [8.6, 55.0], [8.1, 55.6], [8.2, 56.6], [8.6, 57.1], [9.9, 57.6],
     [10.6, 57.7], [10.4, 57.0], [10.3, 56.2], [10.9, 56.3], [10.5, 55.5], [9.8, 55.0], [10.0, 54.5], [11.0, 54.0],
     [12.0, 54.2], [13.0, 54.5], [14.0, 54.0], [15.0, 54.1], [16.0, 54.3]],
    [[3.2, 41.9], [3.1, 42.4], [3.0, 43.2], [4.0, 43.5], [5.0, 43.35], [6.0, 43.1], [7.0, 43.55], [7.5, 43.8],
     [8.5, 44.4], [9.5, 44.1], [10.2, 43.9], [10.5, 43.0], [11.0, 42.5], [12.0, 41.9], [12.6, 41.4], [13.0, 41.2]],
    [[12.3, 45.3], [12.3, 44.5], [13.6, 43.5], [14.2, 42.4], [15.0, 42.0], [16.0, 41.6]],
    [[12.3, 45.3], [13.0, 45.7], [13.7, 45.6], [13.6, 45.1], [14.5, 45.2], [15.2, 44.5], [16.0, 43.5]],
    [[9.4, 43.0], [9.55, 42.1], [9.2, 41.4], [8.6, 41.7], [8.7, 42.6], [9.4, 43.0]],
]
PLACES = [('London', 51.51, -0.13), ('Paris', 48.86, 2.35), ('Dijon', 47.32, 5.04), ('Brussels', 50.85, 4.35),
          ('Lyon', 45.76, 4.84), ('Nantes', 47.22, -1.55), ('Manchester', 53.48, -2.24)]


def rates_json(A):
    """The rate analysis (ms_logs.rate_analysis) for the page: daily arrays rounded, NaN as null."""
    r = lambda a, n: [None if not np.isfinite(x) else round(float(x), n) for x in a]
    return {'d0': A['d0'], 'rate': r(A['rate'], 2), 'bg': r(A['bg'], 2), 'sig': r(A['sig'], 1),
            'hours': [int(x) for x in A['hours']], 'lam': r(A['lam'], 1), 'events': A['events'], 'table': A['table']}


def find_peaks(H, min_ratio=1.8):
    """The best clean hour near each shower's peak in each year of the logs, where it beats the usual rate."""
    g, L = _sib('ms_geometry'), _sib('ms_logs')
    lam = g.solar_longitude(H.jd)
    good = H.on & ~H.rfi
    hod = H.hour % 24
    usual = np.array([np.median(H.count[good & (hod == k)]) if (good & (hod == k)).any() else 1 for k in range(24)])
    years = np.array([L.to_datetime(h).year for h in H.hour])
    out = []
    for s in g.SHOWERS:
        if s[5] < 15:
            continue
        win = 1.0 / max(s[6], 0.25)
        d = np.abs(((lam - s[4]) + 180) % 360 - 180)
        for y in np.unique(years):
            m = good & (d < win) & (years == y)
            if not m.any():
                continue
            i = np.nonzero(m)[0][np.argmax(H.count[m])]
            if H.count[i] >= max(8, min_ratio * usual[hod[i]]):
                dt = L.to_datetime(H.hour[i])
                out.append({'code': s[0], 'name': s[1], 'year': int(dt.year), 'hour': int(i), 'count': int(H.count[i])})
    out.sort(key=lambda p: p['hour'])
    return out


def build_data(ev, H, R, names, model, offsets=None, clock=None, rates=None):
    """Everything the page needs, as one dict."""
    g, L, N = _sib('ms_geometry'), _sib('ms_logs'), _sib('ms_network')
    phys, nn, contrib = N.predict(model, H, R)
    good = H.on & ~H.rfi
    tot = contrib[good].sum(0)
    share = dict((names[k], float(tot[k] / tot.sum())) for k in range(len(names)))
    gnames = dict((s[0], s[1]) for s in g.SHOWERS)
    gnames.update(dict((s[0], s[1]) for s in g.SPORADIC))
    t0 = H.h0 * 3600.0
    base = L.carrier_baseline(ev)
    count = np.where(H.on, H.count, -1).astype(int)
    Lg, Nw = _sib('ms_logs'), _sib('ms_network')
    on = ('the logs are read as %s and converted to UTC. Clock check: %s'
          % (Lg.CLOCKS.get(clock or Lg.LOG_CLOCK, clock), Nw.offset_verdict(offsets)[2] if offsets else 'not run.'))
    mt = model['metrics'].get('test', {})
    note = ('Held-out months are the last 20 %% of the logs (from %s), never seen in fitting. Hourly counts are small '
            '(about two echoes an hour), so most of their scatter is chance; daily totals show the fit better.'
            % L.to_datetime(H.h0 + int(0.8 * H.nh)).strftime('%B %Y'))
    if mt and mt.get('explained_network', 0) < mt.get('explained_physics', 0):
        note += (' On the held-out months the network does not beat the physics model: it learns the station of '
                 '2024-25 (its settings and interference) as well as the meteors.')
    w_group = (np.asarray(model['w_physics']) / np.asarray(model['scale'])).tolist()
    return {
        'h0': int(H.h0), 'nh': int(H.nh),
        'count': count.tolist(),
        'rfi': np.nonzero(H.rfi)[0].astype(int).tolist(),
        'phys': np.round(phys, 2).tolist(),
        'nn': np.round(nn, 2).tolist(),
        'ev': {'t': np.round(ev.t - t0).astype(int).tolist(),
               'snr': np.round(ev.snr * 10).astype(int).tolist(),
               'dur': np.round(ev.dur * 10).astype(int).tolist(),
               'df': np.round(ev.f - base).astype(int).tolist()},
        'peaks': find_peaks(H),
        'rates': rates_json(rates if rates is not None else L.rate_analysis(H)),
        'rel': {'apex': np.round(contrib[:, [names.index('NA'), names.index('SA')]].sum(1), 2).tolist(),
                'helion': np.round(contrib[:, [names.index('HE'), names.index('AH')]].sum(1), 2).tolist(),
                'noise': np.round(H.noise_db, 1).tolist()},
        'meta': {
            'station': STATION, 'receiver': RECEIVER, 'credit': CREDIT,
            'summary': L.summary(ev, H),
            'geometry': model.get('geometry', g.GEOMETRY), 'grid': g.GRID,
            'showers': [list(s) for s in g.SHOWERS], 'sporadic': [list(s) for s in g.SPORADIC],
            'groups': names, 'group_names': [gnames.get(n, n) for n in names],
            'w_group': w_group, 'share': share,
            'metrics': model['metrics'], 'metric_note': note, 'offset_note': on,
            'coast': COAST, 'places': PLACES,
        },
    }


def viewer_template_dir():
    """Folder holding index.html of the viewer (beside the program, or inside the flowgraph's embedded copy)."""
    here = os.path.dirname(os.path.abspath(globals().get('__file__') or os.path.join(os.getcwd(), '_')))
    for d in (os.path.join(here, 'viewer'), os.path.join(os.path.dirname(here), 'viewer'),
              os.path.join(os.path.dirname(os.path.dirname(here)), 'viewer'), os.path.join(os.getcwd(), 'viewer')):
        if os.path.exists(os.path.join(d, 'index.html')):
            return d
    return None


def fetch_libs(lib_dir, progress=None):
    """Downloads three.js and OrbitControls into lib_dir (only those not there yet). Returns the files missing."""
    import urllib.request
    os.makedirs(lib_dir, exist_ok=True)
    missing = []
    for fn, urls in LIBS.items():
        dst = os.path.join(lib_dir, fn)
        if os.path.exists(dst) and os.path.getsize(dst) > 1000:
            continue
        ok = False
        for u in urls:
            try:
                if progress:
                    progress('Downloading %s' % u)
                with urllib.request.urlopen(u, timeout=60) as r:
                    data = r.read()
                if len(data) > 1000:
                    with open(dst, 'wb') as fh:
                        fh.write(data)
                    ok = True
                    break
            except Exception:
                continue
        if not ok:
            missing.append(fn)
    return missing


def write_viewer(out_dir, data, html=None, lib_src=None, progress=None, download=True, libs=None):
    """Writes index.html, data.js and lib/ into out_dir. html: the page's text (else the template folder's)."""
    os.makedirs(out_dir, exist_ok=True)
    if html is None:
        src = viewer_template_dir()
        if src is None:
            raise IOError('viewer/index.html not found')
        with open(os.path.join(src, 'index.html'), 'r', encoding='utf-8') as fh:
            html = fh.read()
        if lib_src is None and os.path.isdir(os.path.join(src, 'lib')):
            lib_src = os.path.join(src, 'lib')
    with open(os.path.join(out_dir, 'index.html'), 'w', encoding='utf-8') as fh:
        fh.write(html)
    with open(os.path.join(out_dir, 'data.js'), 'w', encoding='utf-8') as fh:
        fh.write('window.MS_DATA=')
        json.dump(data, fh, separators=(',', ':'))
        fh.write(';\n')
    lib = os.path.join(out_dir, 'lib')
    os.makedirs(lib, exist_ok=True)
    if lib_src and os.path.isdir(lib_src) and os.path.abspath(lib_src) != os.path.abspath(lib):
        for fn in LIBS:
            if os.path.exists(os.path.join(lib_src, fn)):
                shutil.copy2(os.path.join(lib_src, fn), os.path.join(lib, fn))
    for fn, blob in (libs or {}).items():          # library files carried inside the flowgraph
        if not os.path.exists(os.path.join(lib, fn)):
            with open(os.path.join(lib, fn), 'wb') as fh:
                fh.write(blob)
    missing = fetch_libs(lib, progress) if download else [f for f in LIBS if not os.path.exists(os.path.join(lib, f))]
    return os.path.join(out_dir, 'index.html'), missing


def open_viewer(path):
    webbrowser.open('file:///' + os.path.abspath(path).replace('\\', '/'))
