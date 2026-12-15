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

_THIS = 'ms_network'      # this module's block ID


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


SHIFTS = (-1.0, -0.5, 0.0, 0.5, 1.0)


def time_offset_check(H, geometry=None, progress=None):
    """How well the physics fits with the (UTC) times shifted, for summer (Apr-Sep) and winter (Oct-Mar) separately.
    If the clock setting is right both seasons are best at the same shift; a PC clock on summer time read as UTC
    makes summer best about one hour earlier than winter. Returns {'all'|'summer'|'winter': {shift: deviance}}."""
    L = _sib('ms_logs')
    mon = np.array([L.to_datetime(int(h)).month for h in H.hour])
    good = H.on & ~H.rfi
    masks = {'all': good, 'summer': good & (mon >= 4) & (mon <= 9), 'winter': good & ((mon <= 3) | (mon >= 10))}
    res = dict((k, {}) for k in masks)
    for s in SHIFTS:
        R, names = responses(H, geometry, None, shift_h=s)
        for k, m in masks.items():
            if m.sum() < 200:
                continue
            A = R[m] / np.maximum(R[m].mean(0), 1e-12)
            y = H.count[m].astype(float)
            w = np.ones(A.shape[1])
            for _ in range(300):                 # multiplicative Poisson NNLS updates
                mu = A @ w + 1e-9
                w *= (A.T @ (y / mu)) / np.maximum(A.sum(0), 1e-12)
            res[k][s] = float(_poisson_dev(y, A @ w + 1e-9))
        if progress:
            progress('Time shift %+.1f h: deviance %s' % (s, ', '.join('%s %.0f' % (k, res[k][s]) for k in res if s in res[k])))
    return res


def offset_verdict(res):
    """Plain-English reading of time_offset_check: (best summer shift, best winter shift, text)."""
    if not res or not res.get('summer') or not res.get('winter'):
        return None, None, 'not checked (needs both summer and winter logs).'
    bs = min(res['summer'], key=res['summer'].get)
    bw = min(res['winter'], key=res['winter'].get)
    if bs - bw <= -0.75:
        txt = ('summer fits best %+.1f h and winter %+.1f h: summer is about an hour earlier, the mark of a clock on '
               'summer time. Set the log clock to UK local time.' % (bs, bw))
    elif bs - bw >= 0.75:
        txt = ('summer fits best %+.1f h and winter %+.1f h: summer is about an hour later, so the logs were probably '
               'converted from summer time twice. Set the log clock to UTC.' % (bs, bw))
    else:
        txt = ('summer fits best at %+.1f h and winter at %+.1f h: the seasons agree, so the log clock setting is right.'
               % (bs, bw))
        if bs != 0 or bw != 0:
            txt += ' A common shift of half an hour is within the timing accuracy of the model.'
    return bs, bw, txt


def save(model, fn):
    with open(fn, 'w', encoding='utf-8') as fh:
        json.dump(model, fh)


def load(fn):
    with open(fn, 'r', encoding='utf-8') as fh:
        m = json.load(fh)
    if m.get('format') != MODEL_VERSION:
        raise ValueError('%s is not a 143MHz Meteor Scatter Studio model (.msnn)' % fn)
    return m
