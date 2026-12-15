# SPDX-License-Identifier: AGPL-3.0-only
# 143MHz Meteor Scatter Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt and LICENSING.txt.
"""143MHz Meteor Scatter Studio - the calculations (block ms_core): the Spectrum Lab logs and interference, the
forward-scatter geometry (C++ meteor_core with a numpy twin), the physics model and the neural network, the 3D
model page and the offline bundle. In the small blocks flowgraph these are the blocks ms_geometry, ms_native, ms_logs, ms_network, ms_viewer, ms_pipeline, ms_bundle."""
import os as _os
import sys as _sys


class _NS(object):
    pass


_ns = _NS()
_ns.__dict__ = globals()


def _sib(name):
    """In this one-module version every part lives in this namespace."""
    return _ns

# ============================== ms_geometry ==============================
# SPDX-License-Identifier: AGPL-3.0-only
# 143MHz Meteor Scatter Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt and LICENSING.txt.
"""143MHz Meteor Scatter Studio - ms_geometry - the forward-scatter model in numpy (the twin of meteor_core.cpp),
the meteor showers and the sporadic sources.

The link: GRAVES (143.050 MHz, Broye-les-Pesmes, France) -> Moxon at Lichfield Radio Observatory. A meteor trail
reflects GRAVES into the receiver only where it is perpendicular to the bisector of the directions from the trail to
the two stations (specular reflection). For a radiant (the direction meteors come from) the cells of the 100 km layer
where that holds form a curved band; its strength at each cell is weighted by the flux through the layer (the
radiant's elevation), the transmitter and Moxon gains and the ranges. The sum over the band is the 'response' of
the station to that radiant at that moment: it rises and falls as the Earth turns.
Builds on: nothing (numpy only)."""
import math
import numpy as np


D2R = math.pi / 180.0
RE = 6371.0

# Station and model settings (also passed to the C++ library)
GEOMETRY = {
    'tx_lat': 47.3480, 'tx_lon': 5.5151,       # GRAVES transmitter (Broye-les-Pesmes, Haute-Saone)
    'rx_lat': 52.6814, 'rx_lon': -1.8264,      # Lichfield Radio Observatory (approximate)
    'h_km': 100.0,                             # height of the meteor layer
    'rx_az': 133.0,                            # Moxon pointing (degrees from north): at GRAVES
    'rx_hlambda': 0.0,                         # Moxon height above ground in wavelengths (0: no ground lobes)
    'tx_model': 0,                             # 0 isotropic transmitter, 1 GRAVES southern sector only
    'sigma_deg': 2.0,                          # tolerance of the specular condition
}
GRID = {'lat0': 41.0, 'lat1': 57.0, 'lon0': -10.0, 'lon1': 16.0, 'step': 0.25}

# Meteor showers: code, name, RA, Dec (deg, at the peak), solar longitude of the peak, ZHR, B (activity falls as
# 10^(-B |lambda - peak|)), daytime (radio-only) shower. IMO working list values (about).
SHOWERS = [
    ('QUA', 'Quadrantids', 230.1, 48.5, 283.15, 110, 2.0, 0),
    ('LYR', 'Lyrids', 271.4, 33.6, 32.32, 18, 0.22, 0),
    ('ETA', 'eta Aquariids', 338.0, -1.0, 45.5, 50, 0.08, 0),
    ('ARI', 'Daytime Arietids', 44.0, 24.0, 76.6, 30, 0.10, 1),
    ('ZPE', 'Daytime zeta Perseids', 62.0, 23.0, 78.6, 20, 0.10, 1),
    ('SDA', 'Southern delta Aquariids', 340.0, -16.0, 127.0, 25, 0.09, 0),
    ('PER', 'Perseids', 48.0, 58.0, 140.0, 100, 0.20, 0),
    ('DSX', 'Daytime Sextantids', 152.0, 0.0, 186.0, 5, 0.10, 1),
    ('DRA', 'Draconids', 262.0, 54.0, 195.4, 10, 1.0, 0),
    ('ORI', 'Orionids', 95.0, 16.0, 208.0, 20, 0.12, 0),
    ('NTA', 'Northern Taurids', 58.0, 22.0, 230.0, 5, 0.04, 0),
    ('LEO', 'Leonids', 152.0, 22.0, 235.27, 15, 0.40, 0),
    ('GEM', 'Geminids', 112.0, 33.0, 262.2, 150, 0.40, 0),
    ('URS', 'Ursids', 217.0, 76.0, 270.7, 10, 0.90, 0),
]
# Sporadic sources in Sun-centred ecliptic coordinates: code, name, lambda - lambda_sun, beta, relative strength, spread
SPORADIC = [
    ('HE', 'Helion', 340.0, 0.0, 1.0, 10.0),
    ('AH', 'Antihelion', 200.0, 0.0, 1.0, 10.0),
    ('NA', 'North apex', 270.0, 15.0, 1.4, 10.0),
    ('SA', 'South apex', 270.0, -15.0, 1.4, 10.0),
    ('NT', 'North toroidal', 270.0, 58.0, 0.5, 10.0),
    ('ST', 'South toroidal', 270.0, -58.0, 0.5, 10.0),
]


def shower_activity(code, lam):
    """Relative activity (0..1) of a shower at solar longitude lam (degrees, scalar or array)."""
    for s in SHOWERS:
        if s[0] == code:
            d = np.abs(((np.asarray(lam, float) - s[4]) + 180.0) % 360.0 - 180.0)
            return 10.0 ** (-s[6] * d)
    raise KeyError(code)


def radiant_list(include_sporadic=True, include_showers=True):
    """Radiants for the response calculation: arrays a, b, helio, weight, group and the group names. Each sporadic
    source is spread over 7 directions (its centre and six at 'spread' degrees around it)."""
    a, b, he, w, g, names = [], [], [], [], [], []
    if include_sporadic:
        for code, name, lam, bet, strength, spread in SPORADIC:
            gi = len(names)
            names.append(code)
            pts = [(lam, bet, 1.0)]
            for k in range(6):
                ang = k * 60 * D2R
                db = spread * math.sin(ang)
                dl = spread * math.cos(ang) / max(0.2, math.cos((bet + db) * D2R))
                pts.append((lam + dl, bet + db, math.exp(-0.5)))
            tot = sum(p[2] for p in pts)
            for l, bb, ww in pts:
                a.append(l % 360.0); b.append(max(-89.9, min(89.9, bb))); he.append(1); w.append(ww / tot); g.append(gi)
    if include_showers:
        for s in SHOWERS:
            gi = len(names)
            names.append(s[0])
            a.append(s[2]); b.append(s[3]); he.append(0); w.append(1.0); g.append(gi)
    return (np.array(a, float), np.array(b, float), np.array(he, np.int32), np.array(w, float),
            np.array(g, np.int32), names)


# ---- astronomy -------------------------------------------------------------------------------------------------
def solar_longitude(jd):
    n = np.asarray(jd, float) - 2451545.0
    L = np.mod(280.460 + 0.9856474 * n, 360.0)
    g = np.mod(357.528 + 0.9856003 * n, 360.0) * D2R
    return np.mod(L + 1.915 * np.sin(g) + 0.020 * np.sin(2 * g), 360.0)


def gmst_deg(jd):
    d = np.asarray(jd, float) - 2451545.0
    t = d / 36525.0
    return np.mod(280.46061837 + 360.98564736629 * d + 0.000387933 * t * t, 360.0)


def ecl2eq(lam, bet, jd):
    eps = (23.439291 - 0.0130042 * (np.asarray(jd, float) - 2451545.0) / 36525.0) * D2R
    l, b = np.asarray(lam) * D2R, np.asarray(bet) * D2R
    x = np.cos(b) * np.cos(l)
    y = np.cos(b) * np.sin(l) * np.cos(eps) - np.sin(b) * np.sin(eps)
    z = np.cos(b) * np.sin(l) * np.sin(eps) + np.sin(b) * np.cos(eps)
    return np.mod(np.arctan2(y, x) / D2R, 360.0), np.arcsin(np.clip(z, -1, 1)) / D2R


# ---- geometry (numpy twin of meteor_core.cpp) ------------------------------------------------------------------
def _ecef(lat, lon, h):
    r = RE + h
    lat, lon = np.asarray(lat) * D2R, np.asarray(lon) * D2R
    return np.stack([r * np.cos(lat) * np.cos(lon), r * np.cos(lat) * np.sin(lon), r * np.sin(lat)], -1)


class Model(object):
    """The grid of cells and their static weights for one set of GEOMETRY / GRID settings."""

    def __init__(self, geometry=None, grid=None):
        self.geo = dict(GEOMETRY, **(geometry or {}))
        self.grid = dict(GRID, **(grid or {}))
        G, g = self.geo, self.grid
        nlat = int(math.floor((g['lat1'] - g['lat0']) / g['step'] + 1e-9)) + 1
        nlon = int(math.floor((g['lon1'] - g['lon0']) / g['step'] + 1e-9)) + 1
        self.nlat, self.nlon = nlat, nlon
        la = g['lat0'] + g['step'] * np.arange(nlat)
        lo = g['lon0'] + g['step'] * np.arange(nlon)
        LA, LO = np.meshgrid(la, lo, indexing='ij')
        self.lat, self.lon = LA.ravel(), LO.ravel()
        P = _ecef(self.lat, self.lon, G['h_km'])
        self.up = _ecef(self.lat, self.lon, 1.0 - RE)
        T = _ecef(G['tx_lat'], G['tx_lon'], 0.2)
        R = _ecef(G['rx_lat'], G['rx_lon'], 0.1)
        upT, upR = _ecef(G['tx_lat'], G['tx_lon'], 1 - RE), _ecef(G['rx_lat'], G['rx_lon'], 1 - RE)
        pt, pr = T - P, R - P
        rt, rr = np.linalg.norm(pt, axis=1), np.linalg.norm(pr, axis=1)
        ut, ur = pt / rt[:, None], pr / rr[:, None]
        bis = ut + ur
        self.bis = bis / np.linalg.norm(bis, axis=1)[:, None]
        et, er = (-ut) @ upT, (-ur) @ upR
        vis = (et >= math.sin(D2R)) & (er >= math.sin(D2R))

        def enu(lat, lon):
            e = np.array([-math.sin(lon * D2R), math.cos(lon * D2R), 0.0])
            n = np.array([-math.sin(lat * D2R) * math.cos(lon * D2R), -math.sin(lat * D2R) * math.sin(lon * D2R),
                          math.cos(lat * D2R)])
            return e, n
        eT, nT = enu(G['tx_lat'], G['tx_lon'])
        eR, nR = enu(G['rx_lat'], G['rx_lon'])
        gt = np.ones_like(rt)
        if int(G['tx_model']) == 1:
            az = np.mod(np.arctan2((-ut) @ eT, (-ut) @ nT) / D2R, 360)
            el = np.arcsin(np.clip(et, -1, 1)) / D2R
            gt = np.where((az >= 90) & (az <= 270) & (el <= 45), 1.0, 0.05)
        az = np.arctan2((-ur) @ eR, (-ur) @ nR) / D2R
        th = (az - G['rx_az']) * D2R
        ga = 0.99 * (0.5 * (1 + np.cos(th))) ** 1.5 + 0.01
        ge = 1 - er ** 2
        if G['rx_hlambda'] > 0:
            ge = ge * (0.25 + 0.75 * np.sin(2 * math.pi * G['rx_hlambda'] * er) ** 2)
        w = np.sqrt(gt * ga * ge / (rt * rr * (rt + rr))) * np.cos(self.lat * D2R)
        w = np.where(vis, w, 0.0)
        self.stat = w / w.max()
        self.inv2s2 = 1.0 / (2 * math.sin(G['sigma_deg'] * D2R) ** 2)
        self.live = np.nonzero(self.stat > 0)[0]

    def radiant_vectors(self, a, b, helio, jd):
        a, b, helio = np.asarray(a, float), np.asarray(b, float), np.asarray(helio)
        ra, dec = a.copy(), b.copy()
        if helio.any():
            r2, d2 = ecl2eq(np.mod(a + solar_longitude(jd), 360.0), b, jd)
            ra = np.where(helio > 0, r2, ra)
            dec = np.where(helio > 0, d2, dec)
        lon = (ra - gmst_deg(jd)) * D2R
        cd = np.cos(dec * D2R)
        return np.stack([cd * np.cos(lon), cd * np.sin(lon), np.sin(dec * D2R)], -1)

    def cell_response(self, d, cells=None):
        """Response of the cells (all, or the listed ones) to radiant unit vectors d (n x 3): cells x n."""
        c = self.live if cells is None else cells
        el = self.up[c] @ d.T
        s = self.bis[c] @ d.T
        return np.where(el > 0, self.stat[c, None] * el * np.exp(-s * s * self.inv2s2), 0.0)

    def specular_map(self, jd, a, b, helio, w):
        d = self.radiant_vectors(a, b, helio, jd)
        out = np.zeros(len(self.stat))
        out[self.live] = self.cell_response(d) @ np.asarray(w, float)
        return out

    def response_series(self, jd, a, b, helio, w, group, ngroup, progress=None):
        jd = np.asarray(jd, float)
        out = np.zeros((len(jd), ngroup))
        w, group = np.asarray(w, float), np.asarray(group)
        for i, t in enumerate(jd):
            d = self.radiant_vectors(a, b, helio, t)
            s = self.cell_response(d).sum(0) * w
            np.add.at(out[i], group, s)
            if progress and i % 500 == 0:
                progress('Geometry (numpy): %d of %d hours' % (i, len(jd)))
        return out


# ============================== ms_native ==============================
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


# ============================== ms_logs ==============================
# SPDX-License-Identifier: AGPL-3.0-only
# 143MHz Meteor Scatter Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt and LICENSING.txt.
"""143MHz Meteor Scatter Studio - ms_logs - reading the Spectrum Lab meteor logs and finding interference.

The logs are those written by the LRO conditional-actions file (Spectrum Lab, "LRO Meteor Config File ..."):
  event_log_YYYYMM.csv   date, time (start of the echo), daily number, peak signal dB, noise dB, SNR dB, peak audio
                         frequency Hz, duration s           - one line per meteor echo
  hourly_log_YYYYMM.csv  date, hour, count                 - one line per hour while Spectrum Lab was running; it is
                                                             used here as the record of when the receiver was on
  RMOB-YYYYMM.dat, RMOB_Dur-YYYYMM.dat, daily_log_YYYYMM.csv are not needed (they repeat the same counts).
Times are taken as UTC (Spectrum Lab's 'time'); a different offset can be set (TIME_OFFSET_H).
Builds on: ms_native (C++ hourly statistics, with a numpy fallback)."""
import csv
import glob
import os
import re
import datetime as _dt
import numpy as np



EPOCH = _dt.datetime(2000, 1, 1)          # hour numbers count from 2000-01-01 00:00 UTC
JD_EPOCH = 2451544.5                      # Julian date of EPOCH
TIME_OFFSET_H = 0.0                       # added to the logged times to give UTC
DEFAULT_LOG_DIR = r'D:\Radio_Astro_Data\UKRAA 143-049MHz Meteor Data\logs'


class Events(object):
    """All logged echoes, as numpy arrays (one element per echo)."""

    def __init__(self, t, n, sig, noise, snr, f, dur):
        o = np.argsort(t, kind='stable')
        self.t = np.asarray(t, float)[o]          # seconds since EPOCH (UTC)
        self.n = np.asarray(n, int)[o]
        self.sig = np.asarray(sig, float)[o]
        self.noise = np.asarray(noise, float)[o]
        self.snr = np.asarray(snr, float)[o]
        self.f = np.asarray(f, float)[o]
        self.dur = np.asarray(dur, float)[o]

    def __len__(self):
        return len(self.t)

    @property
    def hour(self):
        return np.floor(self.t / 3600.0).astype(np.int64)


def _secs(d, t):
    y, mo, da = (int(x) for x in d.split('/'))
    hh, mm, ss = (int(x) for x in t.split(':'))
    return (_dt.datetime(y, mo, da, hh, mm, ss) - EPOCH).total_seconds() + TIME_OFFSET_H * 3600.0


def read_events(log_dir=DEFAULT_LOG_DIR, progress=None):
    """Reads every event_log_*.csv. Lines that do not parse are skipped; exact repeats are dropped."""
    rows, seen = [], set()
    files = sorted(glob.glob(os.path.join(log_dir, 'event_log_*.csv')))
    for i, fn in enumerate(files):
        if progress:
            progress('Reading %s (%d of %d)' % (os.path.basename(fn), i + 1, len(files)))
        with open(fn, 'r', encoding='utf-8', errors='replace') as fh:
            for r in csv.reader(fh):
                if len(r) < 8:
                    continue
                try:
                    t = _secs(r[0].strip(), r[1].strip())
                    v = (t, int(float(r[2])), float(r[3]), float(r[4]), float(r[5]), float(r[6]), float(r[7]))
                except (ValueError, IndexError):
                    continue
                if v in seen:
                    continue
                seen.add(v)
                rows.append(v)
    if not rows:
        raise IOError('no meteor events found in %s (looking for event_log_*.csv)' % log_dir)
    a = np.array(rows, float)
    return Events(a[:, 0], a[:, 1], a[:, 2], a[:, 3], a[:, 4], a[:, 5], a[:, 6])


def read_uptime(log_dir=DEFAULT_LOG_DIR):
    """Set of hour numbers in which Spectrum Lab was running (from hourly_log_*.csv)."""
    hours = set()
    for fn in sorted(glob.glob(os.path.join(log_dir, 'hourly_log_*.csv'))):
        with open(fn, 'r', encoding='utf-8', errors='replace') as fh:
            for r in csv.reader(fh):
                if len(r) < 3:
                    continue
                try:
                    y, mo, da = (int(x) for x in r[0].strip().split('/'))
                    h = int(r[1])
                except ValueError:
                    continue
                if 0 <= h < 24:
                    s = (_dt.datetime(y, mo, da, h) - EPOCH).total_seconds() + TIME_OFFSET_H * 3600
                    hours.add(int(np.floor(s / 3600.0)))
    return hours


class Hours(object):
    """Hour-by-hour table from the first to the last logged hour."""
    pass


def hour_table(ev, uptime=None):
    """Counts and statistics per hour (C++ when available), the receiver-on mask and the interference flags."""
    h = ev.hour
    h0, h1 = int(h.min()), int(h.max())
    nh = h1 - h0 + 1
    nat = _sib('ms_native')
    st = nat.hour_stats((h - h0).astype(np.int32), ev.snr, ev.f, ev.dur, nh)
    H = Hours()
    H.h0, H.nh = h0, nh
    H.hour = np.arange(h0, h1 + 1)
    H.count, H.med_snr, H.f_iqr, H.mean_dur = st
    on = np.zeros(nh, bool)
    if uptime:
        idx = np.array([x - h0 for x in uptime if h0 <= x <= h1], int)
        on[idx] = True
    on |= H.count > 0                       # an echo was logged, so the receiver was on
    H.on = on
    H.rfi = flag_interference(H)
    H.noise_db = noise_track(ev, H)
    H.jd = JD_EPOCH + (H.hour + 0.5) / 24.0
    return H


def flag_interference(H, min_count=20, iqr_hz=120.0, snr_db=20.5, factor=5.0):
    """Hours whose 'echoes' are interference, not meteors: many more than usual for that time of day, spread over a
    wide range of audio frequency (meteor echoes from GRAVES all come back within a few tens of Hz of the carrier;
    noise bursts trigger all over the band) and with SNR just at the trigger level. Shower peaks pass: their echoes
    are on the carrier and strong."""
    c = H.count.astype(float)
    hod = (H.hour % 24)
    usual = np.zeros_like(c)
    for k in range(24):
        m = (hod == k) & H.on
        usual[hod == k] = np.median(c[m]) if m.any() else 0
    excess = c > np.maximum(min_count, factor * np.maximum(usual, 1))
    rfi = excess & ((H.f_iqr > iqr_hz) | (H.med_snr < snr_db))
    # an hour beside a flagged hour with an excess of its own is part of the same burst
    near = np.zeros_like(rfi)
    near[1:] |= rfi[:-1]
    near[:-1] |= rfi[1:]
    rfi |= near & (c > np.maximum(10, 3 * np.maximum(usual, 1))) & (H.f_iqr > 0.6 * iqr_hz)
    return rfi


def noise_track(ev, H, window_h=72):
    """The receiver's noise level (dB, Spectrum Lab's noise at each echo) as a running median over window_h hours,
    for every hour - a measure of the station's sensitivity, which changes with interference, gain and settings."""
    h = ev.hour - H.h0
    blk = h // window_h
    nb = int(H.nh // window_h) + 1
    med = np.full(nb, np.nan)
    for k in np.unique(blk):
        med[k] = np.median(ev.noise[blk == k])
    ok = np.isfinite(med)
    centres = np.arange(nb) * window_h + window_h / 2.0
    return np.interp(np.arange(H.nh), centres[ok], med[ok])


def carrier_baseline(ev, days=1.0):
    """The received GRAVES carrier's audio frequency, as the running median of the echo peak frequencies (Hz); the
    Doppler shift of an echo is its peak frequency minus this."""
    d = np.floor(ev.t / 86400.0 / days).astype(int)
    base = np.zeros_like(ev.f)
    for k in np.unique(d):
        m = d == k
        base[m] = np.median(ev.f[m])
    return base


def to_datetime(hour_number):
    return EPOCH + _dt.timedelta(hours=float(hour_number))


def summary(ev, H):
    good = H.on & ~H.rfi
    first, last = to_datetime(H.h0), to_datetime(H.h0 + H.nh - 1)
    return {
        'events': int(len(ev)),
        'first': first.strftime('%Y-%m-%d %H:00'),
        'last': last.strftime('%Y-%m-%d %H:00'),
        'hours_span': int(H.nh),
        'hours_on': int(H.on.sum()),
        'hours_rfi': int(H.rfi.sum()),
        'events_rfi': int(H.count[H.rfi].sum()),
        'mean_rate_clean': float(H.count[good].mean()) if good.any() else 0.0,
        'peak_hour': to_datetime(H.hour[np.argmax(np.where(good, H.count, -1))]).strftime('%Y-%m-%d %H:00'),
        'peak_count': int(np.max(np.where(good, H.count, 0))),
    }


# ============================== ms_network ==============================
# SPDX-License-Identifier: AGPL-3.0-only
# 143MHz Meteor Scatter Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt and LICENSING.txt.
"""143MHz Meteor Scatter Studio - ms_network - the physics-informed neural network of the hourly meteor rate.

Method (as in 1420MHz Neural Studio: trained with PyTorch, run with numpy or the C++ library, kept in one portable
model file - here .msnn, JSON):
  1. Physics: for every hour the geometry model gives the station's response to each sporadic source (helion,
     antihelion, north/south apex, north/south toroidal) and to each shower radiant (times the shower's activity on
     that day). A Poisson model  rate = sum_g  w_g * response_g  with w_g >= 0 is fitted: w_g is how strongly each
     source is seen at this station (the 'physics' model).
  2. Network: a small fully connected network (tanh) learns what the physics leaves out - receiver sensitivity
     through the year, the true shapes of the sources, local effects - as a factor on the physics rate:
       log rate = log(physics rate) + network(features).
  Both are fitted to the hours when the receiver was on and not affected by interference, by Poisson likelihood.
  The last months are held out as a test of prediction; a further set of weeks is used to stop training in time.
Needs torch for training only.
Builds on: ms_geometry, ms_native, ms_logs."""
import json
import math
import os
import sys
import time
import numpy as np



MODEL_VERSION = 'msnn-1'
HIDDEN = (8,)
WEIGHT_DECAY = 3e-2
MEMBERS = 5          # networks in the ensemble (different starting weights); their corrections are averaged


def responses(H, geometry=None, progress=None, shift_h=0.0):
    """Response of the station to every source, for the middle of every hour of H: (hours x groups), group names."""
    g, nat = _sib('ms_geometry'), _sib('ms_native')
    a, b, he, w, gr, names = g.radiant_list()
    G = nat.Geometry(geometry)
    if progress:
        progress('Geometry: %d hours x %d radiants (%s)' % (len(H.jd), len(a), nat.status().split(' (')[0]))
    R = G.response_series(H.jd + shift_h / 24.0, a, b, he, w, gr, len(names), progress)
    lam = g.solar_longitude(H.jd)
    for k, s in enumerate(g.SHOWERS):
        j = names.index(s[0])
        R[:, j] *= g.shower_activity(s[0], lam) * s[5] / 100.0
    return R, names


SEASONAL = False     # season as a network input: off, as with two years it mostly learns changes to the station


def features(H, R, seasonal=None):
    """Network inputs: the source responses, the receiver noise level, the time of day (and the season)."""
    g = _sib('ms_geometry')
    seasonal = SEASONAL if seasonal is None else seasonal
    hod = ((H.hour % 24) + 0.5) * 2 * math.pi / 24
    cols = [R, H.noise_db[:, None], np.sin(hod), np.cos(hod), np.sin(2 * hod), np.cos(2 * hod)]
    if seasonal:
        lam = g.solar_longitude(H.jd) * math.pi / 180
        cols += [np.sin(lam), np.cos(lam), np.sin(2 * lam), np.cos(2 * lam)]
    return np.column_stack(cols)


def split(H, test_from_hours=None, val_every=5):
    """Masks of the hours for training, stopping (every 5th week) and the held-out test (the last 20 % of time)."""
    good = H.on & ~H.rfi
    if test_from_hours is None:
        test_from_hours = H.h0 + int(0.8 * H.nh)
    test = good & (H.hour >= test_from_hours)
    week = (H.hour // (24 * 7))
    val = good & ~test & (week % val_every == 0)
    train = good & ~test & ~val
    return train, val, test


def _poisson_dev(y, mu):
    mu = np.maximum(mu, 1e-9)
    t = np.where(y > 0, y * np.log(np.maximum(y, 1e-9) / mu), 0.0)
    return float(2 * np.sum(t - (y - mu)))


def train(H, R, names, epochs=1500, seed=1, progress=None, hidden=HIDDEN, test_from_hours=None, seasonal=None,
          weight_decay=WEIGHT_DECAY, members=MEMBERS):
    """Fits the physics model and the network. Returns the model (dict, saveable as .msnn) and the metrics."""
    import torch
    torch.manual_seed(seed)
    np.random.seed(seed)
    seasonal = SEASONAL if seasonal is None else seasonal
    X = features(H, R, seasonal)
    scale = np.maximum(np.mean(R[H.on], axis=0), 1e-12)
    xmu, xsd = X.mean(0), X.std(0) + 1e-9
    y = H.count.astype(float)
    tr, va, te = split(H, test_from_hours)
    Rt = torch.tensor(R / scale, dtype=torch.float64)
    Xt = torch.tensor((X - xmu) / xsd, dtype=torch.float64)
    yt = torch.tensor(y, dtype=torch.float64)
    ng = R.shape[1]

    # 1. physics: rate = exp(gamma * (noise - noise_ref)) * sum_g w_g * R_g, w_g >= 0. Fitted by Poisson maximum
    #    likelihood: multiplicative (EM) updates of w, which keep it non-negative and converge for rare showers
    #    too, alternating with Newton steps for gamma.
    noise_ref = float(np.median(H.noise_db[H.on]))
    nzv = H.noise_db - noise_ref
    A = (R / scale)[tr]
    yy, nz_tr = y[tr], nzv[tr]
    wv, gam_v = np.ones(ng), 0.0
    for outer in range(40):
        sens = np.exp(gam_v * nz_tr)
        As = A * sens[:, None]
        den = np.maximum(As.sum(0), 1e-12)
        for _ in range(150):
            mu = As @ wv + 1e-9
            wv *= (As.T @ (yy / mu)) / den
        lin = A @ wv + 1e-12
        for _ in range(5):
            mu = lin * np.exp(gam_v * nz_tr)
            g1, g2 = np.sum((yy - mu) * nz_tr), np.sum(mu * nz_tr ** 2) + 1e-9
            gam_v += g1 / g2
    mu = (A @ wv) * np.exp(gam_v * nz_tr) + 1e-9
    loss = float(np.mean(mu - yy * np.log(mu)))
    wphys = torch.tensor(wv)
    gam = torch.tensor([gam_v])
    nz = torch.tensor(nzv, dtype=torch.float64)
    itr = torch.tensor(np.nonzero(tr)[0])
    phys = ((wphys * Rt).sum(1) * torch.exp(gam * nz) + 1e-6).detach()
    if progress:
        progress('Physics model fitted (Poisson loss %.4f, noise factor %.3f per dB)' % (loss, gam_v))

    # 2. networks on top (an ensemble: same data, different starting weights)
    sizes = [X.shape[1]] + list(hidden) + [1]
    lp = torch.log(phys)
    iva = torch.tensor(np.nonzero(va)[0])
    member_params, best_eps = [], []
    t0 = time.time()
    for mem in range(members):
        torch.manual_seed(seed + 1000 * mem)
        layers = []
        for i in range(len(sizes) - 1):
            layers.append(torch.nn.Linear(sizes[i], sizes[i + 1]).double())
            if i < len(sizes) - 2:
                layers.append(torch.nn.Tanh())
        net = torch.nn.Sequential(*layers)
        with torch.no_grad():
            net[-1].weight.zero_(); net[-1].bias.zero_()
        opt = torch.optim.Adam(net.parameters(), lr=3e-3, weight_decay=weight_decay)
        best, best_state, best_ep, bad = 1e99, None, 0, 0
        for ep in range(epochs):
            perm = itr[torch.randperm(len(itr))]
            for chunk in torch.split(perm, 1024):
                eta = lp[chunk] + net(Xt[chunk]).squeeze(1)
                loss = (torch.exp(eta) - yt[chunk] * eta).mean()
                opt.zero_grad(); loss.backward(); opt.step()
            with torch.no_grad():
                eta = lp[iva] + net(Xt[iva]).squeeze(1)
                vl = float((torch.exp(eta) - yt[iva] * eta).mean())
            if vl < best - 1e-5:
                best, best_ep, bad = vl, ep, 0
                best_state = [p.detach().clone() for p in net.parameters()]
            else:
                bad += 1
            if progress and ep % 25 == 0:
                progress('Training network %d of %d: epoch %d, stopping-set loss %.4f (best %.4f at %d)'
                         % (mem + 1, members, ep, vl, best, best_ep))
            if bad > 150:
                break
        with torch.no_grad():
            for p, st in zip(net.parameters(), best_state):
                p.copy_(st)
        member_params.append(np.concatenate([np.concatenate([lin.weight.detach().numpy().ravel(),
                                                             lin.bias.detach().numpy().ravel()])
                                             for lin in net if isinstance(lin, torch.nn.Linear)]).tolist())
        best_eps.append(best_ep)
    model = {
        'format': MODEL_VERSION,
        'created': time.strftime('%Y-%m-%d %H:%M'),
        'groups': names,
        'scale': scale.tolist(),
        'w_physics': wphys.numpy().tolist(),
        'noise_gamma': float(gam.detach()[0]), 'noise_ref': noise_ref, 'seasonal': bool(seasonal),
        'x_mean': xmu.tolist(), 'x_sd': xsd.tolist(),
        'sizes': sizes, 'act': 0, 'members': member_params,
        'best_epoch': best_eps, 'train_seconds': round(time.time() - t0, 1),
        'geometry': dict(_sib('ms_geometry').GEOMETRY),
    }
    model['metrics'] = evaluate(model, H, R, tr, va, te)
    return model


def predict(model, H, R):
    """Physics rate and network rate (events per hour) for every hour of H."""
    nat = _sib('ms_native')
    w = np.asarray(model['w_physics']) / np.asarray(model['scale'])
    sens = np.exp(model.get('noise_gamma', 0.0) * (H.noise_db - model.get('noise_ref', 0.0)))
    contrib = R * w * sens[:, None]                     # events per hour from each source (physics)
    phys = contrib.sum(1) + 1e-6
    X = (features(H, R, model.get('seasonal', False)) - np.asarray(model['x_mean'])) / np.asarray(model['x_sd'])
    mem = model.get('members') or [model['params']]
    corr = np.mean([nat.mlp_forward(X, model['sizes'], np.asarray(p, float), model.get('act', 0))[:, 0] for p in mem], 0)
    return phys, phys * np.exp(corr), contrib


def evaluate(model, H, R, tr, va, te):
    y = H.count.astype(float)
    phys, nn, _ = predict(model, H, R)
    out = {}
    for name, m in (('train', tr), ('stop', va), ('test', te)):
        if not m.any():
            continue
        null = np.full(m.sum(), y[tr].mean())
        dn = _poisson_dev(y[m], null)
        dp, dq = _poisson_dev(y[m], phys[m]), _poisson_dev(y[m], nn[m])
        # daily totals: correlation of observed and predicted
        day = H.hour[m] // 24
        u, inv = np.unique(day, return_inverse=True)
        oy, op, on = (np.bincount(inv, v) for v in (y[m], phys[m], nn[m]))
        out[name] = {
            'hours': int(m.sum()),
            'explained_physics': round(1 - dp / dn, 4),
            'explained_network': round(1 - dq / dn, 4),
            'r_daily_physics': round(float(np.corrcoef(oy, op)[0, 1]), 4),
            'r_daily_network': round(float(np.corrcoef(oy, on)[0, 1]), 4),
            'r_hourly_physics': round(float(np.corrcoef(y[m], phys[m])[0, 1]), 4),
            'r_hourly_network': round(float(np.corrcoef(y[m], nn[m])[0, 1]), 4),
        }
    return out


def time_offset_check(H, geometry=None, progress=None):
    """Which offset of the logged times best fits the physics (UTC should give 0; local summer time would give -1)."""
    res = {}
    tr = H.on & ~H.rfi
    for s in (-1.0, 0.0, 1.0):
        R, names = responses(H, geometry, None, shift_h=s)
        A = R[tr] / np.maximum(R[tr].mean(0), 1e-12)
        y = H.count[tr].astype(float)
        w = np.ones(A.shape[1])
        for _ in range(300):                 # multiplicative Poisson NNLS updates
            mu = A @ w + 1e-9
            w *= (A.T @ (y / mu)) / np.maximum(A.sum(0), 1e-12)
        res[s] = _poisson_dev(y, A @ w + 1e-9)
        if progress:
            progress('Time offset %+.0f h: deviance %.0f' % (s, res[s]))
    return res


def save(model, fn):
    with open(fn, 'w', encoding='utf-8') as fh:
        json.dump(model, fh)


def load(fn):
    with open(fn, 'r', encoding='utf-8') as fh:
        m = json.load(fh)
    if m.get('format') != MODEL_VERSION:
        raise ValueError('%s is not a 143MHz Meteor Scatter Studio model (.msnn)' % fn)
    return m


# ============================== ms_viewer ==============================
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



LIBS = {
    'three.min.js': ('https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js',),
    'OrbitControls.js': ('https://cdn.jsdelivr.net/npm/three@0.128.0/examples/js/controls/OrbitControls.js',),
}
STATION = 'Lichfield Radio Observatory'
RECEIVER = '143.050 MHz Moxon, Spectrum Lab'
CREDIT = ('143MHz Meteor Scatter Studio V1.0 BETA - Andrew Thornett (astronomy.me.uk), with the assistance of Claude AI '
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


def build_data(ev, H, R, names, model, offsets=None):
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
    if offsets:
        best = min(offsets, key=offsets.get)
        on = ('the physics fits best with no offset (deviance %.0f, against %.0f for local summer time), so the logs '
              'are in UTC.' % (offsets[0.0], offsets[-1.0])) if best == 0.0 else (
              'the physics fits a little better with the times moved by %+.0f h (deviance %.0f against %.0f at 0 h); '
              'with this geometry and two years of data that is a hint, not proof.' % (best, offsets[best], offsets[0.0]))
    else:
        on = 'not checked.'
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


# ============================== ms_pipeline ==============================
# SPDX-License-Identifier: AGPL-3.0-only
# 143MHz Meteor Scatter Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt and LICENSING.txt.
"""143MHz Meteor Scatter Studio - ms_pipeline - the whole job in one call: read the logs, find interference, run
the geometry for every hour, check the time base, fit the physics model and train the network (or load a saved
.msnn model), write the report and the 3D model folder.
Also usable from the command line:  python ms_pipeline.py [log folder] [output folder] [--model file.msnn]
Builds on: ms_logs, ms_native, ms_network, ms_viewer."""
import json
import os
import sys
import time



class Result(object):
    pass


def run(log_dir, out_dir, model_path=None, train=True, geometry=None, progress=print, check_offset=True,
        viewer=True, html=None, libs=None):
    L, nat, N, V = _sib('ms_logs'), _sib('ms_native'), _sib('ms_network'), _sib('ms_viewer')
    g = _sib('ms_geometry')
    if geometry:
        g.GEOMETRY.update(geometry)
    t0 = time.time()
    os.makedirs(out_dir, exist_ok=True)
    progress('Engine: %s' % nat.status())
    ev = L.read_events(log_dir, progress)
    H = L.hour_table(ev, L.read_uptime(log_dir))
    S = L.summary(ev, H)
    progress('%d echoes, %s to %s; receiver on %d of %d hours; %d interference hours (%d false echoes) removed'
             % (S['events'], S['first'], S['last'], S['hours_on'], S['hours_span'], S['hours_rfi'], S['events_rfi']))
    R, names = N.responses(H, None, progress)
    offsets = N.time_offset_check(H, None, progress) if check_offset else None
    if model_path and not train:
        model = N.load(model_path)
        tr, va, te = N.split(H)
        model['metrics'] = N.evaluate(model, H, R, tr, va, te)
    else:
        model = N.train(H, R, names, progress=progress)
        model_path = os.path.join(out_dir, 'meteor_rate_model.msnn')
        N.save(model, model_path)
        progress('Model saved: %s' % model_path)
    res = Result()
    res.events, res.hours, res.R, res.names, res.model, res.summary, res.offsets = ev, H, R, names, model, S, offsets
    res.model_path = model_path
    rep = {'summary': S, 'metrics': model['metrics'], 'time_offset_deviance': offsets,
           'physics_weights': dict(zip(names, model['w_physics'])), 'noise_gamma_per_dB': model.get('noise_gamma'),
           'engine': nat.status(), 'seconds': round(time.time() - t0, 1)}
    with open(os.path.join(out_dir, 'meteor_model_report.json'), 'w', encoding='utf-8') as fh:
        json.dump(rep, fh, indent=1, default=str)
    res.report = rep
    if viewer:
        data = V.build_data(ev, H, R, names, model, offsets)
        res.peaks = data['peaks']
        res.viewer, missing = V.write_viewer(os.path.join(out_dir, '3D_model'), data, html=html, progress=progress, libs=libs)
        if missing:
            progress('No internet for %s: the 3D page will load them online when opened.' % ', '.join(missing))
        progress('3D model written: %s' % res.viewer)
    progress('Finished in %.0f s' % (time.time() - t0))
    return res




# ============================== ms_bundle ==============================
# SPDX-License-Identifier: AGPL-3.0-only
# 143MHz Meteor Scatter Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt and LICENSING.txt.
"""143MHz Meteor Scatter Studio - ms_bundle - the offline bundle: a folder (and .zip) holding the program, the 3D
model and every file needed to install and run it on a Windows computer without internet:
  offline/Miniforge3-Windows-x86_64.exe   the private Python (Miniforge 25.11.0-0, Python 3.12; SHA-256 checked)
  offline/wheels/                         the Python packages for Windows 64-bit, Python 3.12 (and PyTorch CPU)
  offline/lib/                            three.js r128 and OrbitControls for the 3D page
The installer (_1_INSTALL_...) uses offline/ when it is there, so the other computer needs no internet.
Also usable from the command line:  python ms_bundle.py <bundle folder> [output folder] [--torch]
Builds on: ms_viewer (the library list)."""
import hashlib
import os
import shutil
import subprocess
import sys
import urllib.request
import zipfile



MINIFORGE_URL = 'https://github.com/conda-forge/miniforge/releases/download/25.11.0-0/Miniforge3-Windows-x86_64.exe'
MINIFORGE_SHA256 = '92df4871de8838c5651aa799aff9cdf2c770e1d0695e4654a5419640802b6b4c'
PACKAGES = ['numpy>=1.24,<3', 'scipy>=1.10,<2', 'PyQt5>=5.15,<5.16', 'pyyaml>=6,<7', 'matplotlib>=3.7,<4']
TORCH = 'torch>=2.1,<3'
TORCH_INDEX = 'https://download.pytorch.org/whl/cpu'
PACKAGE_MARKER = 'METEOR_STUDIO_PACKAGE.txt'


def package_root():
    """The folder of the complete package (it holds METEOR_STUDIO_PACKAGE.txt), or None."""
    starts = [os.environ.get('MS_ROOT', ''), os.getcwd(), os.path.dirname(os.path.abspath(sys.argv[0] or '.')),
              os.path.dirname(os.path.abspath(globals().get('__file__') or os.path.join(os.getcwd(), '_')))]
    for s in starts:
        d = s
        for _ in range(5):
            if d and os.path.exists(os.path.join(d, PACKAGE_MARKER)):
                return d
            d = os.path.dirname(d)
    return None


def _sha256(fn):
    h = hashlib.sha256()
    with open(fn, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    return h.hexdigest()


def _download(url, dst, progress):
    progress('Downloading %s' % url)
    tmp = dst + '.part'
    with urllib.request.urlopen(url, timeout=120) as r, open(tmp, 'wb') as fh:
        n = 0
        while True:
            b = r.read(1 << 20)
            if not b:
                break
            fh.write(b)
            n += len(b)
            if n % (20 << 20) < (1 << 20):
                progress('  %d MB' % (n >> 20))
    os.replace(tmp, dst)


def make_offline_bundle(dst, model_out=None, with_torch=False, progress=print, make_zip=True):
    """Builds the bundle in dst. model_out: the output folder of a run (its 3D_model and .msnn are included)."""
    os.makedirs(dst, exist_ok=True)
    root = package_root()
    if root:
        progress('Copying the program from %s' % root)
        for name in os.listdir(root):
            if name in ('offline', 'build', '__pycache__') or os.path.abspath(os.path.join(root, name)) == os.path.abspath(dst):
                continue
            s, d = os.path.join(root, name), os.path.join(dst, name)
            if os.path.isdir(s):
                shutil.copytree(s, d, dirs_exist_ok=True, ignore=shutil.ignore_patterns('__pycache__', '*.pyc', 'radioscope_modules'))
            else:
                shutil.copy2(s, d)
    else:
        progress('The program folder was not found (no %s): only the downloads and your model go in.' % PACKAGE_MARKER)
    off = os.path.join(dst, 'offline')
    wheels = os.path.join(off, 'wheels')
    os.makedirs(wheels, exist_ok=True)
    mf = os.path.join(off, 'Miniforge3-Windows-x86_64.exe')
    if not (os.path.exists(mf) and _sha256(mf) == MINIFORGE_SHA256):
        _download(MINIFORGE_URL, mf, progress)
    if _sha256(mf) != MINIFORGE_SHA256:
        os.remove(mf)
        raise IOError('the Miniforge installer downloaded is not the published 25.11.0-0 (SHA-256 differs)')
    progress('Miniforge installer: SHA-256 checked')
    base = [sys.executable, '-m', 'pip', 'download', '--only-binary=:all:', '--platform', 'win_amd64',
            '--python-version', '3.12', '--implementation', 'cp', '-d', wheels]
    progress('Downloading the Python packages (wheels for Windows, Python 3.12)')
    subprocess.check_call(base + PACKAGES)
    if with_torch:
        progress('Downloading PyTorch (CPU), about 200 MB')
        subprocess.check_call(base + ['--index-url', TORCH_INDEX, '--extra-index-url', 'https://pypi.org/simple', TORCH])
    lib = os.path.join(off, 'lib')
    missing = _sib('ms_viewer').fetch_libs(lib, progress)
    if missing:
        raise IOError('could not download %s' % ', '.join(missing))
    if model_out and os.path.isdir(model_out):
        mdst = os.path.join(dst, 'your_meteor_model')
        progress('Copying your model and 3D page from %s' % model_out)
        shutil.copytree(model_out, mdst, dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('offline_bundle*', '*.zip'))
        if os.path.isdir(os.path.join(mdst, '3D_model')):
            shutil.copytree(lib, os.path.join(mdst, '3D_model', 'lib'), dirs_exist_ok=True)
    with open(os.path.join(off, 'README_OFFLINE.txt'), 'w', encoding='utf-8') as fh:
        fh.write('143MHz Meteor Scatter Studio - offline bundle\n\n'
                 'Everything here installs without internet. On the other computer:\n'
                 '  1. Unzip the whole bundle to a folder whose path has no spaces if possible.\n'
                 '  2. Standalone version: run _1_INSTALL_..._RUN_AS_ADMINISTRATOR.bat in the Standalone folder;\n'
                 '     it finds this offline folder and installs from it.\n'
                 '  3. Run _2_RUN_....bat. The 3D model alone needs nothing: open your_meteor_model\\3D_model\\index.html\n'
                 '     in any modern web browser.\n'
                 'PyTorch is %s.\n' % ('included (training works)' if with_torch else
                                       'not included: training a new network needs it; a saved .msnn model works'))
    if not make_zip:
        return dst
    zfn = dst.rstrip('\\/') + '.zip'
    progress('Writing %s' % zfn)
    with zipfile.ZipFile(zfn, 'w', zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for d, _, files in os.walk(dst):
            for f in files:
                p = os.path.join(d, f)
                z.write(p, os.path.join(os.path.basename(dst.rstrip('\\/')), os.path.relpath(p, dst)))
    return zfn


