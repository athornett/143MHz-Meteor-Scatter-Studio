# SPDX-License-Identifier: AGPL-3.0-only
# Part of 143MHz Meteor Scatter Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt and LICENSING.txt.
"""143MHz Meteor Scatter Studio Standalone - runs the 143MHz Meteor Scatter Studio flowgraph without GNU Radio.

Author: Andrew Thornett, with the assistance of Claude AI (Anthropic).
This launcher and the engine (grlite) come from 143MHz Meteor Scatter Studio Standalone V1.3 / RadioScope Standalone
(Andrew Thornett).

Usage:
    python neural_studio.py [flowgraph.grc]      start 143MHz Meteor Scatter Studio
    python neural_studio.py --small-blocks       start the small blocks version
    python neural_studio.py --selftest           check the installation, the C++ library and the calculations, then exit
    python neural_studio.py --check              list which packages are available
"""
import os
import sys
import time
import argparse
import datetime
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(HERE, 'grlite', 'compat'))   # gnuradio / pmt stand-ins
sys.path.insert(0, HERE)

DEFAULT_GRC = os.path.join(ROOT, '143MHz_Meteor_Scatter_Studio_V1.3.grc')
SMALL_BLOCKS_GRC = os.path.join(ROOT, '143MHz_Meteor_Scatter_Studio_V1.3_small_blocks.grc')
VERSION = 'V1.3 BETA, experimental (16 Dec 2026)'
os.environ.setdefault('MS_ROOT', os.path.dirname(ROOT))
os.environ.setdefault('METEOR_CORE_DIR', os.path.join(ROOT, 'native'))


def log_dir():
    base = os.environ.get('LOCALAPPDATA') or os.path.expanduser('~/.local/share')
    d = os.path.join(base, 'Meteor_Scatter_Studio')
    os.makedirs(d, exist_ok=True)
    return d


class _Tee(object):
    def __init__(self, *streams):
        self.streams = [s for s in streams if s is not None]

    def write(self, s):
        for st in self.streams:
            try:
                st.write(s)
                st.flush()
            except Exception:
                pass

    def flush(self):
        pass


def setup_logging():
    fn = os.path.join(log_dir(), 'meteor_studio.log')
    fh = open(fn, 'w', encoding='utf-8', buffering=1)
    sys.stdout = _Tee(sys.__stdout__, fh)
    sys.stderr = _Tee(sys.__stderr__, fh)
    print('143MHz Meteor Scatter Studio %s  -  %s  -  Python %s' % (VERSION, datetime.datetime.now().isoformat(timespec='seconds'),
                                                            sys.version.split()[0]))
    print('Copyright (C) 2026 Andrew Thornett. Free software under the GNU AGPL-3.0, with ABSOLUTELY NO WARRANTY;'
          ' see LICENSE.txt and LICENSING.txt.')
    print('Log file:', fn)
    return fn


ESSENTIAL = ('numpy', 'scipy', 'yaml', 'PyQt5', 'matplotlib')      # 143MHz Meteor Scatter Studio cannot start without these
OPTIONAL = (('torch', 'training a new network; a saved .msnn model works without it'), ('pyqtgraph', 'not needed'))


def gui_test():
    """Opens and closes a Qt window off-screen, to show that the window can start."""
    try:
        from PyQt5 import QtWidgets
        app = QtWidgets.QApplication.instance() or QtWidgets.QApplication(['neural-studio-check'])
        w = QtWidgets.QWidget()
        w.resize(10, 10)
        w.show()
        app.processEvents()
        w.close()
        import matplotlib  # noqa: F401
        return True, ''
    except Exception as ex:
        return False, str(ex)


def check_packages(verbose=True):
    import importlib.util
    ok = {}
    for m, what in [(m, 'essential') for m in ESSENTIAL] + list(OPTIONAL):
        try:
            ok[m] = importlib.util.find_spec(m) is not None
        except Exception:
            ok[m] = False
        if verbose and m != 'pyqtgraph':
            tag = 'OK' if ok[m] else ('MISSING' if m in ESSENTIAL else '--')
            print('  %-11s: %-7s %s' % (m, tag, '' if m in ESSENTIAL else '(' + what + ')'))
    return ok


def selftest():
    """The C++ library against numpy, the network's forward pass, and interference finding on synthetic logs."""
    print('\nSelf-test of the calculations:')
    try:
        import importlib.util
        import tempfile
        import datetime as dt
        import yaml
        import numpy as np
        d = yaml.safe_load(open(DEFAULT_GRC, encoding='utf-8'))
        code = [b for b in d['blocks'] if b['name'] == 'ms_core'][0]['parameters']['source_code']
        spec = importlib.util.spec_from_loader('ms_core_selftest', loader=None)
        core = importlib.util.module_from_spec(spec)
        sys.modules['ms_core_selftest'] = core
        exec(compile(code, 'ms_core', 'exec'), core.__dict__)
        print('  engine: %s' % core.status())
        good = True
        a, b, he, w, gr, names = core.radiant_list()
        jd = 2461388.7
        m_np = core.Model().specular_map(jd, a, b, he, w)
        if core.lib() is not None:
            m_c = core.Geometry().specular_map(jd, a, b, he, w)
            dif = float(np.abs(m_c - m_np).max() / m_np.max())
            print('  C++ and numpy reflection maps agree to %.1e (should be under 1e-9)' % dif)
            good &= dif < 1e-9
            rng = np.random.default_rng(1)
            sizes = [7, 5, 1]
            p = rng.standard_normal(7 * 5 + 5 + 5 + 1)
            x = rng.standard_normal((20, 7))
            o1 = core.mlp_forward(x, sizes, p)
            core.USE_NATIVE, core._tried = False, False
            o2 = core.mlp_forward(x, sizes, p)
            core.USE_NATIVE, core._tried = True, False
            dif = float(np.abs(o1 - o2).max())
            print('  network forward pass, C++ against numpy: %.1e (should be under 1e-9)' % dif)
            good &= dif < 1e-9
        else:
            print('  C++ library not found: numpy is used (slower, same results)')
        k = int(np.argmax(m_np))
        print('  strongest reflection cell: %.2f N %.2f E (should be in France / Belgium)' % (core.Model().lat[k], core.Model().lon[k]))
        good &= 44 < core.Model().lat[k] < 51.5 and -2 < core.Model().lon[k] < 8
        # synthetic logs: 10 days of meteors (diurnal), plus an interference burst
        tmp = tempfile.mkdtemp()
        rng = np.random.default_rng(2)
        t0 = dt.datetime(2026, 3, 1)
        ev, hrs = [], []
        for h in range(240):
            t = t0 + dt.timedelta(hours=h)
            hrs.append('%s,%02d,0' % (t.strftime('%Y/%m/%d'), t.hour))
            n = rng.poisson(2 + 2 * np.cos((t.hour - 6) / 24 * 2 * np.pi))
            if h in (100, 101):
                n = 300
            for i in range(n):
                tt = t + dt.timedelta(seconds=int(rng.integers(0, 3600)))
                f = 2280 + (rng.normal(0, 400) if h in (100, 101) else rng.normal(0, 15))
                snr = 18.3 if h in (100, 101) else 18 + rng.exponential(5)
                ev.append('%s,%s,1,-70,-95,%.1f,%.1f,%.1f' % (tt.strftime('%Y/%m/%d'), tt.strftime('%H:%M:%S'), snr, f, rng.exponential(0.8)))
        open(os.path.join(tmp, 'event_log_202603.csv'), 'w').write('\n'.join(ev))
        open(os.path.join(tmp, 'hourly_log_202603.csv'), 'w').write('\n'.join(hrs))
        E = core.read_events(tmp, None, 'utc')
        H = core.hour_table(E, core.read_uptime(tmp, 'utc'))
        flagged = sorted(int(i) for i in np.nonzero(H.rfi)[0])
        print('  synthetic logs: %d echoes, interference hours found %s (should be [100, 101])' % (len(E), flagged))
        good &= flagged == [100, 101]
        u = [core.local_to_utc(dt.datetime(*x), 'uk').strftime('%m-%d %H') for x in ((2026, 3, 29, 0), (2026, 3, 29, 2), (2026, 7, 1, 12), (2026, 10, 25, 1), (2026, 10, 25, 2))]
        ok_c = u == ['03-29 00', '03-29 01', '07-01 11', '10-25 00', '10-25 02']
        print('  UK local time to UTC: %s (%s)' % (', '.join(u), 'OK' if ok_c else 'WRONG'))
        good &= ok_c
        m = [core.match_shower(x) for x in (262.2, 283.15, 140.0, 330.0)]
        got = [(x[0], x[2]) if x else None for x in m]
        ok_s = got == [('GEM', 'yes'), ('QUA', 'yes'), ('PER', 'yes'), None]
        print('  shower matching by solar longitude: %s (%s)' % (got, 'OK' if ok_s else 'WRONG'))
        good &= ok_s
        A = core.rate_analysis(H)
        print('  rate analysis on the synthetic logs: %d days, %d peaks (should be 10 days)' % (len(A['rate']), len(A['events'])))
        good &= len(A['rate']) == 10
        print('  Self-test: %s' % ('OK' if good else 'FAILED'))
        return bool(good)
    except Exception:
        traceback.print_exc()
        print('  Self-test: FAILED')
        return False


BUNDLED_GRC_SHA256 = {'143MHz_Meteor_Scatter_Studio_V1.3.grc': 'd1e525c574e48fd9f5684d00647ed9047ab18dd3dc0053e9cdf5433f938ca0ab', '143MHz_Meteor_Scatter_Studio_V1.3_small_blocks.grc': '5f6c842bd84aa5e72e5314efeab9a39dfaa5c80605904591f1eb0adf3c11eaf2'}      # written by the package build


def grc_trust(path):
    """(trusted, reason): True only for the flowgraphs shipped with this program, unchanged."""
    import hashlib
    name = os.path.basename(path)
    want = BUNDLED_GRC_SHA256.get(name)
    if not want or os.path.normcase(os.path.dirname(os.path.abspath(path))) != os.path.normcase(ROOT):
        return False, 'This is not one of the flowgraphs shipped with 143MHz Meteor Scatter Studio.'
    h = hashlib.sha256()
    with open(path, 'rb') as fh:
        for b in iter(lambda: fh.read(1 << 20), b''):
            h.update(b)
    if h.hexdigest() != want:
        return False, 'This flowgraph has been changed since it was shipped (its SHA-256 differs).'
    return True, ''


def main():
    ap = argparse.ArgumentParser(description='143MHz Meteor Scatter Studio Standalone - 143MHz Meteor Scatter Studio without GNU Radio')
    ap.add_argument('grc', nargs='?', default=DEFAULT_GRC)
    ap.add_argument('--small-blocks', action='store_true', help='start the small blocks version')
    ap.add_argument('--selftest', action='store_true')
    ap.add_argument('--check', action='store_true')
    a = ap.parse_args()
    if a.small_blocks:
        a.grc = SMALL_BLOCKS_GRC
    setup_logging()
    if a.check or a.selftest:
        print('Packages:')
        ok = check_packages()
        missing = [m for m in ESSENTIAL if not ok.get(m)]
        good = not missing
        if missing:
            print('\n  MISSING essential packages: %s - 143MHz Meteor Scatter Studio cannot start without them.' % ', '.join(missing))
        headless = sys.platform.startswith('linux') and not (os.environ.get('DISPLAY') or
                                                             os.environ.get('WAYLAND_DISPLAY') or
                                                             os.environ.get('QT_QPA_PLATFORM'))
        if not missing and headless:
            print('  Window test : skipped - no display (run the check on the desktop to test the window)')
        elif not missing:
            gok, gerr = gui_test()
            print('  Window test : %s' % ('OK' if gok else 'FAILED - %s' % gerr))
            good = good and gok
        if a.selftest and not missing:
            good = selftest() and good
        print('\nAll done.' if good else '\nThe check FAILED - see the lines marked MISSING or FAILED above.')
        return 0 if good else 1
    if not os.path.exists(a.grc):
        print('Flowgraph not found:', a.grc)
        return 2
    trusted, why = grc_trust(a.grc)
    try:
        import matplotlib
        matplotlib.use('Qt5Agg')
    except Exception:
        pass
    from PyQt5 import Qt, QtCore, QtWidgets
    try:
        QtWidgets.QApplication.setAttribute(QtCore.Qt.AA_EnableHighDpiScaling, True)
    except Exception:
        pass
    app = Qt.QApplication(sys.argv)
    app.setApplicationName('143MHz Meteor Scatter Studio')
    app.setStyle('Fusion')
    if not trusted:
        # a .grc file is a program - its Python blocks and snippets run when it is opened
        r = QtWidgets.QMessageBox.warning(
            None, '143MHz Meteor Scatter Studio', '%s\n\n%s\n\nA .grc flowgraph contains Python code that runs when it '
            'is opened, with your permissions. Only open flowgraphs from people you trust.\n\nOpen it?' % (a.grc, why),
            QtWidgets.QMessageBox.Yes | QtWidgets.QMessageBox.No, QtWidgets.QMessageBox.No)
        if r != QtWidgets.QMessageBox.Yes:
            return 0
    from grlite.flowgraph import Flowgraph
    print('Loading', a.grc)
    try:
        fg = Flowgraph(a.grc)
    except SystemExit:
        return 0
    except Exception as ex:
        traceback.print_exc()
        QtWidgets.QMessageBox.critical(None, '143MHz Meteor Scatter Studio', 'Could not load the flowgraph:\n\n%s\n\nSee the log '
                                       'file in %s' % (ex, log_dir()))
        return 1
    fg.setWindowTitle(fg.windowTitle() + '   [143MHz Meteor Scatter Studio Standalone]')
    fg.start()
    fg.show()
    import signal

    def sig_handler(*args):
        fg.close()
        Qt.QApplication.quit()
    signal.signal(signal.SIGINT, sig_handler)
    timer = Qt.QTimer()
    timer.start(500)
    timer.timeout.connect(lambda: None)
    rc = app.exec_()
    fg.stop()
    return rc


if __name__ == '__main__':
    sys.exit(main())
