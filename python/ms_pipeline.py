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

_THIS = 'ms_pipeline'      # this module's block ID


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


class Result(object):
    pass


def run(log_dir, out_dir, model_path=None, train=True, geometry=None, progress=print, check_offset=True,
        viewer=True, html=None, libs=None, log_clock=None):
    L, nat, N, V = _sib('ms_logs'), _sib('ms_native'), _sib('ms_network'), _sib('ms_viewer')
    g = _sib('ms_geometry')
    if geometry:
        g.GEOMETRY.update(geometry)
    t0 = time.time()
    os.makedirs(out_dir, exist_ok=True)
    progress('Engine: %s' % nat.status())
    clock = log_clock or L.LOG_CLOCK
    progress('Log times read as %s, converted to UTC' % L.CLOCKS.get(clock, clock))
    ev = L.read_events(log_dir, progress, clock)
    H = L.hour_table(ev, L.read_uptime(log_dir, clock))
    S = L.summary(ev, H)
    progress('%d echoes, %s to %s; receiver on %d of %d hours; %d interference hours (%d false echoes) removed'
             % (S['events'], S['first'], S['last'], S['hours_on'], S['hours_span'], S['hours_rfi'], S['events_rfi']))
    rates = L.rate_analysis(H)
    ident = [e for e in rates['events'] if e['code']]
    progress('Meteor rates: %d significant peaks above the sporadic background, %d of them matched to showers'
             % (len(rates['events']), len(ident)))
    for e in sorted(rates['events'], key=lambda e: -e['sig'])[:8]:
        progress('  %s  %5.1f echoes/h (x%.1f background, %.0f sigma)  %s%s' % (e['date'], e['rate'], e['factor'], e['sig'],
                 e['name'], ' (possible)' if e['match'] == 'possible' else ''))
    R, names = N.responses(H, None, progress)
    offsets = N.time_offset_check(H, None, progress) if check_offset else None
    if offsets:
        progress('Clock check: ' + N.offset_verdict(offsets)[2])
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
    res.rates = rates
    rep = {'summary': S, 'metrics': model['metrics'], 'log_clock': clock, 'time_offset_deviance': offsets,
           'clock_check': N.offset_verdict(offsets)[2] if offsets else None,
           'rate_peaks': rates['events'], 'shower_table': rates['table'],
           'physics_weights': dict(zip(names, model['w_physics'])), 'noise_gamma_per_dB': model.get('noise_gamma'),
           'engine': nat.status(), 'seconds': round(time.time() - t0, 1)}
    with open(os.path.join(out_dir, 'meteor_model_report.json'), 'w', encoding='utf-8') as fh:
        json.dump(rep, fh, indent=1, default=str)
    res.report = rep
    if viewer:
        data = V.build_data(ev, H, R, names, model, offsets, clock, rates)
        res.peaks = data['peaks']
        res.viewer, missing = V.write_viewer(os.path.join(out_dir, '3D_model'), data, html=html, progress=progress, libs=libs)
        if missing:
            progress('No internet for %s: the 3D page will load them online when opened.' % ', '.join(missing))
        progress('3D model written: %s' % res.viewer)
    progress('Finished in %.0f s' % (time.time() - t0))
    return res


if __name__ == '__main__':
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    mp = sys.argv[sys.argv.index('--model') + 1] if '--model' in sys.argv else None
    if mp in a:
        a.remove(mp)
    log_dir = a[0] if a else _sib('ms_logs').DEFAULT_LOG_DIR
    out = a[1] if len(a) > 1 else os.path.join(os.getcwd(), 'meteor_model_output')
    r = run(log_dir, out, model_path=mp, train=mp is None, log_clock='utc' if '--utc' in sys.argv else None)
    print(json.dumps(r.report['metrics'], indent=1))
