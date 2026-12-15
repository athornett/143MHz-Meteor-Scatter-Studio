# SPDX-License-Identifier: AGPL-3.0-only
# 143MHz Meteor Scatter Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt and LICENSING.txt.
"""143MHz Meteor Scatter Studio - ms_logs - reading the Spectrum Lab meteor logs and finding interference.

The logs are those written by the LRO conditional-actions file (Spectrum Lab, "LRO Meteor Config File ..."):
  event_log_YYYYMM.csv   date, time (start of the echo), daily number, peak signal dB, noise dB, SNR dB, peak audio
                         frequency Hz, duration s           - one line per meteor echo
  hourly_log_YYYYMM.csv  date, hour, count                 - one line per hour while Spectrum Lab was running; it is
                                                             used here as the record of when the receiver was on
  RMOB-YYYYMM.dat, RMOB_Dur-YYYYMM.dat, daily_log_YYYYMM.csv are not needed (they repeat the same counts).
Times: Spectrum Lab writes the time of the PC clock. At LRO that is UK local time (GMT in winter, BST in summer),
which the seasonal time check of the physics model shows clearly; LOG_CLOCK = 'uk' converts it to UTC. Use 'utc' if
the PC clock runs on UTC all year. TIME_OFFSET_H adds a further fixed offset.
Builds on: ms_native (C++ hourly statistics, with a numpy fallback)."""
import csv
import glob
import os
import re
import datetime as _dt
import numpy as np

_THIS = 'ms_logs'      # this module's block ID


def _sib(name):
    """Another embedded module of this flowgraph, by its block ID. GNU Radio Companion and the Standalone version
    save each embedded module as <flowgraph id>_<block id>.py, so the block IDs of these modules must not change."""
    import sys
    import importlib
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


EPOCH = _dt.datetime(2000, 1, 1)          # hour numbers count from 2000-01-01 00:00 UTC
JD_EPOCH = 2451544.5                      # Julian date of EPOCH
TIME_OFFSET_H = 0.0                       # added to the logged times (after LOG_CLOCK) to give UTC
LOG_CLOCK = 'uk'                          # 'uk': PC clock on UK local time (GMT/BST); 'utc': PC clock on UTC
CLOCKS = {'uk': 'UK local time (GMT in winter, BST in summer)', 'utc': 'UTC all year'}


def _last_sunday(y, m):
    d = _dt.datetime(y, m + 1, 1) - _dt.timedelta(days=1) if m < 12 else _dt.datetime(y, 12, 31)
    return d - _dt.timedelta(days=(d.weekday() + 1) % 7)


def local_to_utc(t, clock=None):
    """UTC datetime for a logged (PC clock) datetime. UK clocks go forward at 01:00 UTC on the last Sunday of March
    and back at 01:00 UTC on the last Sunday of October; the repeated local hour in October is read as BST."""
    clock = clock or LOG_CLOCK
    if clock == 'uk':
        on = _last_sunday(t.year, 3).replace(hour=2)       # local time when BST starts (01:00 UTC)
        off = _last_sunday(t.year, 10).replace(hour=2)     # local time when BST ends (01:00 UTC)
        if on <= t < off:
            return t - _dt.timedelta(hours=1)
    elif clock != 'utc':
        raise ValueError('log clock must be uk or utc, not %r' % clock)
    return t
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


def _secs(d, t, clock=None):
    y, mo, da = (int(x) for x in d.split('/'))
    hh, mm, ss = (int(x) for x in t.split(':'))
    return (local_to_utc(_dt.datetime(y, mo, da, hh, mm, ss), clock) - EPOCH).total_seconds() + TIME_OFFSET_H * 3600.0


def read_events(log_dir=DEFAULT_LOG_DIR, progress=None, clock=None):
    """Reads every event_log_*.csv (times converted to UTC, see LOG_CLOCK). Lines that do not parse are skipped;
    exact repeats are dropped."""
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
                    t = _secs(r[0].strip(), r[1].strip(), clock)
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


def read_uptime(log_dir=DEFAULT_LOG_DIR, clock=None):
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
                    s = (local_to_utc(_dt.datetime(y, mo, da, h), clock) - EPOCH).total_seconds() + TIME_OFFSET_H * 3600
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


# ---------------------------------------------------------------------------------------------------------------
# Meteor rates over time and the showers in them (from the logged echoes alone, not the model)
# ---------------------------------------------------------------------------------------------------------------
def _shower_windows(s):
    """Half-widths in degrees of solar longitude: core (a clear match) and outer (a possible match)."""
    b = max(s[6], 1e-3)
    return max(1.5, min(0.5 / b, 5.0)), max(2.5, min(1.0 / b, 10.0))


def match_shower(lam):
    """The shower most likely active at solar longitude lam: (code, name, 'yes'|'possible', offset deg) or None."""
    g = _sib('ms_geometry')
    best = None
    for s in g.SHOWERS:
        dl = ((lam - s[4]) + 540.0) % 360.0 - 180.0
        core, outer = _shower_windows(s)
        if abs(dl) <= outer:
            a = s[5] * 10 ** (-s[6] * abs(dl))
            if best is None or a > best[0]:
                best = (a, s[0], s[1], 'yes' if abs(dl) <= core else 'possible', round(float(dl), 1))
    return best[1:] if best else None


def rate_analysis(H, min_hours=12, half_window=10, sig_min=5.0):
    """Daily meteor rate (echoes per receiver-on hour, interference removed), the sporadic background (running
    median over +-half_window days), the significance of each day above it (Poisson), the peaks found and the shower
    each belongs to, and a table of every shower in every year the logs cover."""
    g = _sib('ms_geometry')
    good = H.on & ~H.rfi
    day = H.hour // 24
    d0 = int(day[0])
    nd = int(day[-1]) - d0 + 1
    di = (day - d0).astype(int)
    cnt = np.bincount(di, weights=np.where(good, H.count, 0), minlength=nd)
    hrs = np.bincount(di, weights=good.astype(float), minlength=nd)
    ok = hrs >= min_hours
    rate = np.where(ok, cnt / np.maximum(hrs, 1), np.nan)
    bg = np.full(nd, np.nan)
    for i in range(nd):
        w = rate[max(0, i - half_window):i + half_window + 1]
        w = w[~np.isnan(w)]
        if len(w) >= 7:
            bg[i] = np.median(w)
    with np.errstate(invalid='ignore', divide='ignore'):
        sig = np.where(ok, (cnt - bg * hrs) / np.sqrt(np.maximum(bg * hrs, 1.0)), np.nan)
    jd = JD_EPOCH + np.arange(d0, d0 + nd) + 0.5
    lam = g.solar_longitude(jd)
    dates = [to_datetime((d0 + i) * 24) for i in range(nd)]
    # peaks: runs of significant days, each matched to a shower by solar longitude
    hot = np.nan_to_num(sig) >= sig_min
    hot &= np.nan_to_num(rate / bg) >= 1.5
    events, i = [], 0
    while i < nd:
        if not hot[i]:
            i += 1
            continue
        j = i
        while j + 1 < nd and (hot[j + 1] or (j + 2 < nd and hot[j + 2])):
            j += 1
        k = i + int(np.nanargmax(np.where(hot[i:j + 1], sig[i:j + 1], -1)))
        m = match_shower(float(lam[k]))
        events.append({'day': k, 'date': dates[k].strftime('%Y-%m-%d'), 'days': int(j - i + 1),
                       'rate': round(float(rate[k]), 2), 'bg': round(float(bg[k]), 2),
                       'factor': round(float(rate[k] / bg[k]), 2), 'sig': round(float(sig[k]), 1),
                       'lam': round(float(lam[k]), 1), 'hours': int(hrs[k]),
                       'code': m[0] if m else None, 'name': m[1] if m else 'unidentified',
                       'match': m[2] if m else None})
        i = j + 1
    # every shower, every year: the best day within the core window
    table = []
    for s in g.SHOWERS:
        core, _ = _shower_windows(s)
        dl = ((lam - s[4]) + 540.0) % 360.0 - 180.0
        years = sorted(set(d.year for d in dates))
        for y in years:
            sel = np.array([dates[k].year == y for k in range(nd)]) & (np.abs(dl) <= core)
            if not sel.any():
                continue
            cov = sel & ok & np.isfinite(bg) & (np.nan_to_num(bg) > 0)
            row = {'code': s[0], 'name': s[1], 'year': y, 'daytime': bool(s[7]),
                   'peak_date': dates[int(np.flatnonzero(sel)[np.argmin(np.abs(dl[sel]))])].strftime('%Y-%m-%d')}
            if not cov.any():
                row.update({'verdict': 'no data'})
            else:
                k = int(np.flatnonzero(cov)[np.nanargmax(np.where(cov, sig, -np.inf)[cov])])
                ex = float(np.nansum((cnt - bg * hrs)[cov]))
                f = float(rate[k] / bg[k]) if bg[k] > 0 else float('nan')
                v = 'detected' if sig[k] >= 5 and f >= 1.5 else 'weak' if sig[k] >= 3 else 'not seen'
                row.update({'best_date': dates[k].strftime('%Y-%m-%d'), 'rate': round(float(rate[k]), 2),
                            'bg': round(float(bg[k]), 2), 'factor': round(f, 2), 'sig': round(float(sig[k]), 1),
                            'excess': int(round(ex)), 'verdict': v})
            table.append(row)
    return {'d0': d0, 'rate': rate, 'bg': bg, 'hours': hrs, 'count': cnt, 'sig': sig, 'lam': lam,
            'dates': dates, 'events': events, 'table': table}
