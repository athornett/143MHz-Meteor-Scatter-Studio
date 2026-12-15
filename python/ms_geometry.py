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

_THIS = 'ms_geometry'      # this module's block ID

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
