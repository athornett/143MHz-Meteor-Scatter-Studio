# SPDX-License-Identifier: AGPL-3.0-only
# 143MHz Meteor Scatter Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt and LICENSING.txt.
"""143MHz Meteor Scatter Studio - ms_native - the C++ library meteor_core (meteor_core.dll / libmeteor_core.so),
loaded with ctypes, with numpy doing the same work when it cannot be loaded.

The library is looked for in: the folder in METEOR_CORE_DIR, native/ beside the program (and one and two folders
up), and beside this file. USE_NATIVE = False forces numpy.
Builds on: ms_geometry (the numpy twin)."""
import ctypes
import os
import sys
import numpy as np

_THIS = 'ms_native'      # this module's block ID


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


USE_NATIVE = True
_lib = None
_tried = False
_where = ''


def _candidates():
    names = ['meteor_core.dll'] if os.name == 'nt' else ['libmeteor_core.so', 'libmeteor_core.dylib']
    dirs = []
    if os.environ.get('METEOR_CORE_DIR'):
        dirs.append(os.environ['METEOR_CORE_DIR'])
    here = os.path.dirname(os.path.abspath(globals().get('__file__') or os.path.join(os.getcwd(), '_')))
    for base in (os.getcwd(), here, os.path.dirname(os.path.abspath(sys.argv[0] or '.'))):
        b = base
        for _ in range(4):
            dirs += [os.path.join(b, 'native'), os.path.join(b, 'cpp'), b]
            b = os.path.dirname(b)
    return [os.path.join(d, n) for d in dirs for n in names]


def lib():
    """The loaded library, or None."""
    global _lib, _tried, _where
    if not USE_NATIVE:
        return None
    if _tried:
        return _lib
    _tried = True
    for fn in _candidates():
        if os.path.exists(fn):
            try:
                L = ctypes.CDLL(fn)
                L.mc_version.restype = ctypes.c_int
                D, I = ctypes.c_double, ctypes.c_int
                P = np.ctypeslib.ndpointer
                pd = P(dtype=np.float64, flags='C_CONTIGUOUS')
                pi = P(dtype=np.int32, flags='C_CONTIGUOUS')
                L.mc_set_geometry.argtypes = [D, D, D, D, D, D, D, I, D]
                L.mc_set_grid.argtypes = [D, D, D, D, D]
                L.mc_grid_size.restype = I
                L.mc_grid_coords.argtypes = [pd, pd]
                L.mc_static_weight.argtypes = [pd]
                L.mc_solar_longitude.argtypes = [D]
                L.mc_solar_longitude.restype = D
                L.mc_gmst_deg.argtypes = [D]
                L.mc_gmst_deg.restype = D
                L.mc_specular_map.argtypes = [D, pd, pd, pi, pd, I, pd]
                L.mc_response_series.argtypes = [pd, I, pd, pd, pi, pd, pi, I, I, pd, I]
                L.mc_hour_stats.argtypes = [pi, pd, pd, pd, I, I, pd, pd, pd, pd]
                L.mc_mlp_forward.argtypes = [pd, I, pi, I, pd, I, pd]
                _lib, _where = L, fn
                break
            except (OSError, AttributeError):
                continue
    return _lib


def status():
    L = lib()
    if L is None:
        return 'numpy (C++ library meteor_core not found or switched off)'
    v = L.mc_version()
    return 'C++ meteor_core %d.%d.%d (%s)' % (v // 10000, v // 100 % 100, v % 100, _where)


def _f(x):
    return np.ascontiguousarray(x, dtype=np.float64)


def _i(x):
    return np.ascontiguousarray(x, dtype=np.int32)


def hour_stats(hidx, snr, f, dur, nh):
    L = lib()
    if L is not None:
        c, m, q, d = (np.zeros(nh) for _ in range(4))
        L.mc_hour_stats(_i(hidx), _f(snr), _f(f), _f(dur), len(hidx), nh, c, m, q, d)
        return c, m, q, d
    c, m, q, d = (np.zeros(nh) for _ in range(4))
    order = np.argsort(hidx, kind='stable')
    hs = np.asarray(hidx)[order]
    cuts = np.searchsorted(hs, np.arange(nh + 1))
    for h in range(nh):
        ix = order[cuts[h]:cuts[h + 1]]
        c[h] = len(ix)
        if len(ix):
            m[h] = np.median(snr[ix])
            d[h] = dur[ix].mean()
            if len(ix) > 1:
                q[h] = np.percentile(f[ix], 75) - np.percentile(f[ix], 25)
    return c, m, q, d


class Geometry(object):
    """The forward-scatter model: C++ when available, else ms_geometry.Model (numpy)."""

    def __init__(self, geometry=None, grid=None):
        g = _sib('ms_geometry')
        self.geo = dict(g.GEOMETRY, **(geometry or {}))
        self.grid = dict(g.GRID, **(grid or {}))
        self.L = lib()
        if self.L is not None:
            G, r = self.geo, self.grid
            self.L.mc_set_grid(r['lat0'], r['lat1'], r['lon0'], r['lon1'], r['step'])
            self.L.mc_set_geometry(G['tx_lat'], G['tx_lon'], G['rx_lat'], G['rx_lon'], G['h_km'], G['rx_az'],
                                   G['rx_hlambda'], int(G['tx_model']), G['sigma_deg'])
            n = self.L.mc_grid_size()
            self.lat, self.lon, self.stat = np.zeros(n), np.zeros(n), np.zeros(n)
            self.L.mc_grid_coords(self.lat, self.lon)
            self.L.mc_static_weight(self.stat)
            self.np = None
        else:
            self.np = g.Model(geometry, grid)
            self.lat, self.lon, self.stat = self.np.lat, self.np.lon, self.np.stat

    def specular_map(self, jd, a, b, helio, w):
        if self.np is not None:
            return self.np.specular_map(jd, a, b, helio, w)
        out = np.zeros(len(self.stat))
        self.L.mc_specular_map(float(jd), _f(a), _f(b), _i(helio), _f(w), len(a), out)
        return out

    def response_series(self, jd, a, b, helio, w, group, ngroup, progress=None, threads=0):
        if self.np is not None:
            return self.np.response_series(jd, a, b, helio, w, group, ngroup, progress)
        jd = _f(jd)
        out = np.zeros(len(jd) * ngroup)
        self.L.mc_response_series(jd, len(jd), _f(a), _f(b), _i(helio), _f(w), _i(group), len(a), ngroup, out,
                                  int(threads))
        return out.reshape(len(jd), ngroup)


def mlp_forward(x, sizes, params, act=0):
    """Forward pass of the rate network (C++ when available)."""
    x = _f(np.atleast_2d(x))
    L = lib()
    if L is not None:
        out = np.zeros((x.shape[0], sizes[-1]))
        L.mc_mlp_forward(x, x.shape[0], _i(sizes), len(sizes) - 1, _f(params), int(act), out)
        return out
    a, p = x, 0
    for l in range(len(sizes) - 1):
        ni, no = sizes[l], sizes[l + 1]
        W = params[p:p + no * ni].reshape(no, ni)
        B = params[p + no * ni:p + no * ni + no]
        p += no * ni + no
        a = a @ W.T + B
        if l < len(sizes) - 2:
            a = np.tanh(a) if act == 0 else (np.maximum(a, 0) if act == 1 else a / (1 + np.exp(-a)))
    return a
