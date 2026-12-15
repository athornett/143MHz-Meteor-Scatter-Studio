# SPDX-License-Identifier: AGPL-3.0-only
# 143MHz Meteor Scatter Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt and LICENSING.txt.
"""143MHz Meteor Scatter Studio - ms_gui - the window: tabs Run, Results, Geometry, Offline bundle, About.
install(window, core) adds them to the flowgraph's window (GNU Radio Companion or the Standalone engine).
Builds on: ms_core (all the calculations), ms_viewer_html (the 3D page)."""
import os
import sys
import json
import time
import datetime
import threading
import traceback
import numpy as np
from PyQt5 import QtCore, QtGui, QtWidgets

_THIS = 'ms_gui'      # this module's block ID

SETTINGS = ('LRO', '143MHz_Meteor_Scatter_Studio')
NAVY, ACC = '#0a0f1d', '#ff5b3a'


class _Signals(QtCore.QObject):
    log = QtCore.pyqtSignal(str)
    done = QtCore.pyqtSignal(object, object)


def _canvas():
    import matplotlib
    from matplotlib.backends.backend_qt5agg import FigureCanvasQTAgg
    from matplotlib.figure import Figure
    fig = Figure(figsize=(8, 4), facecolor='#121a2e')
    return fig, FigureCanvasQTAgg(fig)


def _style_ax(ax):
    ax.set_facecolor('#0a0f1d')
    for s in ax.spines.values():
        s.set_color('#26314d')
    ax.tick_params(colors='#9fb0c8', labelsize=8)
    ax.xaxis.label.set_color('#9fb0c8')
    ax.yaxis.label.set_color('#9fb0c8')
    ax.title.set_color('#eef2f8')


class App(object):
    def __init__(self, win, core, html_mod=None, manual=''):
        self.win, self.core, self.html_mod, self.manual = win, core, html_mod, manual
        self.res = None
        self.sig = _Signals()
        self.sig.log.connect(self._append)
        self.sig.done.connect(self._finished)
        self.qs = QtCore.QSettings(*SETTINGS)
        self.tabs = QtWidgets.QTabWidget()
        self.tabs.addTab(self._tab_run(), 'Run')
        self.tabs.addTab(self._tab_results(), 'Results')
        self.tabs.addTab(self._tab_rates(), 'Meteor rates')
        self.tabs.addTab(self._tab_geometry(), 'Geometry')
        self.tabs.addTab(self._tab_bundle(), 'Offline bundle')
        self.tabs.addTab(self._tab_about(), 'About')
        win.top_layout.addWidget(self.tabs, 1)
        self._append('Engine: %s' % core.status())

    # ---------------------------------------------------------------------------------------------------------- Run
    def _row(self, lay, label, widget, button=None):
        h = QtWidgets.QHBoxLayout()
        lab = QtWidgets.QLabel(label)
        lab.setMinimumWidth(190)
        h.addWidget(lab)
        h.addWidget(widget, 1)
        if button:
            h.addWidget(button)
        lay.addLayout(h)

    def _browse(self, edit, folder=True):
        def go():
            if folder:
                d = QtWidgets.QFileDialog.getExistingDirectory(self.win, 'Choose a folder', edit.text())
            else:
                d, _ = QtWidgets.QFileDialog.getOpenFileName(self.win, 'Choose a model', edit.text(),
                                                             'Meteor models (*.msnn)')
            if d:
                edit.setText(d)
        b = QtWidgets.QPushButton('Browse...')
        b.clicked.connect(go)
        return b

    def _tab_run(self):
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        intro = QtWidgets.QLabel(
            'Reads the Spectrum Lab meteor logs (event_log_*.csv, hourly_log_*.csv), removes interference bursts, '
            'works out the forward-scatter geometry of GRAVES and the Moxon for every hour, fits the physics model '
            'and trains the neural network, then writes the interactive 3D model and opens it in your web browser.')
        intro.setWordWrap(True)
        v.addWidget(intro)
        c = self.core
        self.e_logs = QtWidgets.QLineEdit(self.qs.value('logs', c.DEFAULT_LOG_DIR))
        self._row(v, 'Log folder', self.e_logs, self._browse(self.e_logs))
        default_out = os.path.join(os.path.dirname(self.e_logs.text().rstrip('\\/')), '3D_Meteor_Model', 'output')
        self.e_out = QtWidgets.QLineEdit(self.qs.value('out', default_out))
        self._row(v, 'Output folder', self.e_out, self._browse(self.e_out))
        g = c.GEOMETRY
        self.s_az = QtWidgets.QDoubleSpinBox(); self.s_az.setRange(0, 359.9); self.s_az.setValue(float(self.qs.value('az', g['rx_az'])))
        self._row(v, 'Moxon bearing (degrees)', self.s_az)
        self.s_h = QtWidgets.QDoubleSpinBox(); self.s_h.setRange(70, 130); self.s_h.setValue(float(g['h_km']))
        self._row(v, 'Meteor layer height (km)', self.s_h)
        self.s_lat = QtWidgets.QDoubleSpinBox(); self.s_lat.setDecimals(4); self.s_lat.setRange(-90, 90); self.s_lat.setValue(float(self.qs.value('lat', g['rx_lat'])))
        self.s_lon = QtWidgets.QDoubleSpinBox(); self.s_lon.setDecimals(4); self.s_lon.setRange(-180, 180); self.s_lon.setValue(float(self.qs.value('lon', g['rx_lon'])))
        self._row(v, 'Receiver latitude (deg N)', self.s_lat)
        self._row(v, 'Receiver longitude (deg E)', self.s_lon)
        self.c_clock = QtWidgets.QComboBox(); self.c_clock.addItems(['UK local time (GMT in winter, BST in summer)', 'UTC all year'])
        self.c_clock.setCurrentIndex(1 if self.qs.value('clock', c.LOG_CLOCK) == 'utc' else 0)
        self._row(v, 'Log times (PC clock)', self.c_clock)
        self.c_tx = QtWidgets.QComboBox(); self.c_tx.addItems(['GRAVES heard in every direction (sidelobes)', 'GRAVES southern beams only'])
        self._row(v, 'Transmitter model', self.c_tx)
        self.c_mode = QtWidgets.QComboBox(); self.c_mode.addItems(['Train the network on these logs', 'Use a saved model (.msnn)'])
        self._row(v, 'Neural network', self.c_mode)
        self.e_model = QtWidgets.QLineEdit(self.qs.value('model', ''))
        self._row(v, 'Saved model', self.e_model, self._browse(self.e_model, folder=False))
        h = QtWidgets.QHBoxLayout()
        self.b_run = QtWidgets.QPushButton('Run the model')
        self.b_run.setStyleSheet('QPushButton{background:%s;color:white;font-weight:bold;padding:8px 18px}' % ACC)
        self.b_run.clicked.connect(self.run)
        self.b_open = QtWidgets.QPushButton('Open the 3D model')
        self.b_open.clicked.connect(self.open3d)
        self.b_folder = QtWidgets.QPushButton('Open the output folder')
        self.b_folder.clicked.connect(lambda: QtGui.QDesktopServices.openUrl(QtCore.QUrl.fromLocalFile(self.e_out.text())))
        for b in (self.b_run, self.b_open, self.b_folder):
            h.addWidget(b)
        h.addStretch(1)
        v.addLayout(h)
        self.logbox = QtWidgets.QPlainTextEdit()
        self.logbox.setReadOnly(True)
        self.logbox.setStyleSheet('QPlainTextEdit{background:#0a0f1d;color:#d8e2f0;font-family:Consolas,monospace}')
        v.addWidget(self.logbox, 1)
        return w

    def _append(self, s):
        self.logbox.appendPlainText('%s  %s' % (time.strftime('%H:%M:%S'), s))
        print('143MHz Meteor Scatter Studio:', s, flush=True)

    def _clock(self):
        return 'utc' if self.c_clock.currentIndex() == 1 else 'uk'

    def _geometry(self):
        return {'rx_az': self.s_az.value(), 'h_km': self.s_h.value(), 'rx_lat': self.s_lat.value(),
                'rx_lon': self.s_lon.value(), 'tx_model': self.c_tx.currentIndex()}

    def run(self):
        logs, out = self.e_logs.text().strip(), self.e_out.text().strip()
        if not os.path.isdir(logs):
            QtWidgets.QMessageBox.warning(self.win, 'Meteor Scatter Studio', 'The log folder does not exist:\n%s' % logs)
            return
        for k, val in (('logs', logs), ('out', out), ('az', self.s_az.value()), ('lat', self.s_lat.value()),
                       ('lon', self.s_lon.value()), ('model', self.e_model.text()), ('clock', self._clock())):
            self.qs.setValue(k, val)
        use_saved = self.c_mode.currentIndex() == 1
        mp = self.e_model.text().strip() if use_saved else None
        if use_saved and not os.path.exists(mp or ''):
            QtWidgets.QMessageBox.warning(self.win, 'Meteor Scatter Studio', 'Choose a saved .msnn model first.')
            return
        geo, clock = self._geometry(), self._clock()
        html = self.html_mod.page() if self.html_mod else None
        libs = self.html_mod.libs() if self.html_mod else None
        self.b_run.setEnabled(False)
        self._append('Starting: %s -> %s' % (logs, out))

        def work():
            try:
                r = self.core.run(logs, out, model_path=mp, train=not use_saved, geometry=geo,
                                  progress=lambda s: self.sig.log.emit(s), html=html, libs=libs, log_clock=clock)
                self.sig.done.emit(r, None)
            except Exception as ex:
                traceback.print_exc()
                self.sig.done.emit(None, ex)
        threading.Thread(target=work, daemon=True).start()

    def _finished(self, r, ex):
        self.b_run.setEnabled(True)
        if ex is not None:
            self._append('FAILED: %s' % ex)
            if 'torch' in str(ex):
                self._append('Training needs PyTorch: install it (see the manual), or use a saved model.')
            return
        self.res = r
        m = r.model['metrics'].get('test', {})
        self._append('Held-out months: physics explains %.1f%% of the hourly deviance, the network %.1f%%; daily '
                     'totals r = %.2f / %.2f' % (100 * m.get('explained_physics', 0), 100 * m.get('explained_network', 0),
                                                 m.get('r_daily_physics', 0), m.get('r_daily_network', 0)))
        self._draw_results()
        self.open3d()

    def open3d(self):
        fn = os.path.join(self.e_out.text().strip(), '3D_model', 'index.html')
        if os.path.exists(fn):
            self.core.open_viewer(fn)
        else:
            self._append('No 3D model yet: press Run the model first.')

    # ------------------------------------------------------------------------------------------------- Meteor rates
    def _tab_rates(self):
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        self.fig_m, self.can_m = _canvas()
        v.addWidget(self.can_m, 1)
        self.txt_m = QtWidgets.QPlainTextEdit()
        self.txt_m.setReadOnly(True)
        self.txt_m.setMaximumHeight(210)
        self.txt_m.setFont(QtGui.QFont('Consolas', 9))
        v.addWidget(self.txt_m)
        return w

    def _draw_rates(self):
        A = getattr(self.res, 'rates', None)
        if A is None:
            return
        fig = self.fig_m
        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        x = A['dates']
        rate, bg = A['rate'], A['bg']
        with np.errstate(invalid='ignore', divide='ignore'):
            f = np.nan_to_num(rate / bg, nan=1.0)
        ax.scatter(x, rate, s=6 + 10 * (f > 1.5), c=np.clip((f - 1) / 3, 0, 1), cmap='hot', vmin=-0.3, vmax=1.1,
                   linewidths=0)
        ax.plot([], [], 'o', color='#ff9a4a', ms=4, label='daily rate (brighter = further above background)')
        ax.plot(x, bg, color='#7fc4ff', lw=1.2, label='sporadic background (21-day median)')
        last = None
        lift = 0
        for e in A['events']:
            d = x[e['day']]
            lift = lift + 1 if last is not None and (d - last).days < 25 else 0
            last = d
            lab = (e['code'] + ('?' if e['match'] == 'possible' else '')) if e['code'] else '?'
            ax.annotate(lab, (d, e['rate']), xytext=(0, 8 + 11 * lift), textcoords='offset points', ha='center',
                        fontsize=7, color='#ffd9a8' if e['code'] else '#9fb0c8',
                        arrowprops=dict(arrowstyle='-', color='#ffd9a866', lw=0.6))
        ax.set_ylabel('echoes per hour')
        ax.set_title('Daily meteor rate at Lichfield, with the shower matched to each peak', color='#eef2f8', fontsize=10)
        ax.legend(fontsize=8, facecolor='#121a2e', labelcolor='#eef2f8', loc='upper center')
        _style_ax(ax)
        fig.tight_layout()
        self.can_m.draw()
        lines = ['Peaks (at least 5 sigma and 1.5x the sporadic background):',
                 '  %-10s %5s %7s %6s %6s  %s' % ('date', 'days', 'per h', 'x bg', 'sigma', 'shower')]
        for e in A['events']:
            lines.append('  %-10s %5d %7.1f %6.1f %6.0f  %s%s' % (e['date'], e['days'], e['rate'], e['factor'], e['sig'],
                         e['name'], ' (possible)' if e['match'] == 'possible' else ''))
        lines += ['', 'Every shower, every year (best day in its active window):',
                  '  %-26s %4s %-10s %7s %6s %6s  %s' % ('shower', 'year', 'best day', 'per h', 'x bg', 'sigma', 'verdict')]
        for t in A['table']:
            if t['verdict'] == 'no data':
                lines.append('  %-26s %4d %-10s %7s %6s %6s  %s' % (t['name'], t['year'], t['peak_date'], '-', '-', '-', 'no data'))
            else:
                lines.append('  %-26s %4d %-10s %7.1f %6.1f %6.0f  %s' % (t['name'], t['year'], t['best_date'], t['rate'],
                             t['factor'], t['sig'], t['verdict']))
        self.txt_m.setPlainText('\n'.join(lines))

    # ------------------------------------------------------------------------------------------------------ Results
    def _tab_results(self):
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        self.fig_r, self.can_r = _canvas()
        v.addWidget(self.can_r, 1)
        self.txt_r = QtWidgets.QPlainTextEdit()
        self.txt_r.setReadOnly(True)
        self.txt_r.setMaximumHeight(170)
        v.addWidget(self.txt_r)
        return w

    def _draw_results(self):
        r = self.res
        H, model = r.hours, r.model
        phys, nn, contrib = self.core.predict(model, H, r.R)
        good = H.on & ~H.rfi
        fig = self.fig_r
        fig.clear()
        ax = fig.add_subplot(2, 2, (1, 2))
        day = (H.hour // 24)
        u, inv = np.unique(day, return_inverse=True)
        o = np.bincount(inv, np.where(good, H.count, 0))
        p = np.bincount(inv, np.where(good, phys, 0))
        q = np.bincount(inv, np.where(good, nn, 0))
        n = np.bincount(inv, good.astype(float))
        ok = n >= 18
        x = [self.core.to_datetime(d * 24) for d in u[ok]]
        ax.plot(x, o[ok] * 24 / n[ok], color=ACC, lw=1, label='logged')
        ax.plot(x, q[ok] * 24 / n[ok], color='#7fc4ff', lw=1, label='network')
        ax.plot(x, p[ok] * 24 / n[ok], color='#8d99b3', lw=1, ls='--', label='physics')
        ax.set_ylabel('echoes per day')
        ax.legend(fontsize=8, facecolor='#121a2e', labelcolor='#eef2f8')
        _style_ax(ax)
        ax2 = fig.add_subplot(2, 2, 3)
        hod = H.hour % 24
        for months, col, lab in (((12, 1, 2), '#7fc4ff', 'Dec-Feb'), ((3, 4, 5), '#9be29b', 'Mar-May'),
                                 ((6, 7, 8), '#ffd27a', 'Jun-Aug'), ((9, 10, 11), '#ff8a6a', 'Sep-Nov')):
            mon = np.array([self.core.to_datetime(h).month for h in H.hour])
            mk = good & np.isin(mon, months)
            ax2.plot(range(24), [H.count[mk & (hod == k)].mean() for k in range(24)], color=col, label=lab)
            ax2.plot(range(24), [nn[mk & (hod == k)].mean() for k in range(24)], color=col, ls='--')
        ax2.set_xlabel('hour of day (UTC)')
        ax2.set_ylabel('echoes per hour')
        ax2.legend(fontsize=7, facecolor='#121a2e', labelcolor='#eef2f8')
        _style_ax(ax2)
        ax3 = fig.add_subplot(2, 2, 4)
        tot = contrib[good].sum(0)
        o3 = np.argsort(tot)[::-1][:10]
        ax3.barh([r.names[k] for k in o3][::-1], (tot[o3] / tot.sum() * 100)[::-1], color='#7fc4ff')
        ax3.set_xlabel('% of modelled echoes')
        _style_ax(ax3)
        fig.tight_layout()
        self.can_r.draw()
        self._draw_rates()
        self.txt_r.setPlainText(json.dumps({'summary': r.summary, 'metrics': model['metrics'],
                                            'time_offset_deviance': r.offsets, 'peaks': getattr(r, 'peaks', [])},
                                           indent=1, default=str))
        self.tabs.setCurrentIndex(1)

    # ----------------------------------------------------------------------------------------------------- Geometry
    def _tab_geometry(self):
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        h = QtWidgets.QHBoxLayout()
        self.dt = QtWidgets.QDateTimeEdit(QtCore.QDateTime(QtCore.QDate(2026, 12, 14), QtCore.QTime(4, 0), QtCore.Qt.UTC))
        self.dt.setDisplayFormat('yyyy-MM-dd HH:mm UTC')
        self.c_src = QtWidgets.QComboBox()
        self.c_src.addItem('All sporadic sources')
        for s in self.core.SHOWERS:
            self.c_src.addItem('%s (%s)' % (s[1], s[0]))
        b = QtWidgets.QPushButton('Draw the reflection map')
        b.clicked.connect(self.draw_map)
        h.addWidget(QtWidgets.QLabel('Time'))
        h.addWidget(self.dt)
        h.addWidget(QtWidgets.QLabel('Radiant'))
        h.addWidget(self.c_src, 1)
        h.addWidget(b)
        v.addLayout(h)
        self.fig_g, self.can_g = _canvas()
        v.addWidget(self.can_g, 1)
        return w

    def draw_map(self):
        c = self.core
        G = c.Geometry(self._geometry())
        a, b, he, w, gr, names = c.radiant_list()
        k = self.c_src.currentIndex()
        sel = (gr < len(c.SPORADIC)) if k == 0 else (gr == names.index(c.SHOWERS[k - 1][0]))
        qd = self.dt.dateTime().toUTC()
        t = datetime.datetime(qd.date().year(), qd.date().month(), qd.date().day(), qd.time().hour(), qd.time().minute())
        jd = 2451544.5 + (t - datetime.datetime(2000, 1, 1)).total_seconds() / 86400.0
        m = G.specular_map(jd, a[sel], b[sel], he[sel], w[sel])
        fig = self.fig_g
        fig.clear()
        ax = fig.add_subplot(1, 1, 1)
        g = G.grid
        nlat = int(round((g['lat1'] - g['lat0']) / g['step'])) + 1
        img = m.reshape(nlat, -1)
        im = ax.imshow(np.sqrt(img / max(img.max(), 1e-12)), origin='lower', cmap='inferno', aspect='auto',
                       extent=[g['lon0'], g['lon1'], g['lat0'], g['lat1']])
        try:
            for line in c.COAST:
                xy = np.array(line)
                ax.plot(xy[:, 0], xy[:, 1], color='#8fb3d9', lw=0.8)
        except Exception:
            pass
        geo = G.geo
        ax.plot(geo['tx_lon'], geo['tx_lat'], '^', color=ACC, ms=9)
        ax.plot(geo['rx_lon'], geo['rx_lat'], 'o', color='#7fc4ff', ms=8)
        ax.text(geo['tx_lon'] + 0.3, geo['tx_lat'], 'GRAVES', color='#ffd0c4', fontsize=8)
        ax.text(geo['rx_lon'] + 0.3, geo['rx_lat'], 'LRO', color='#cfe8ff', fontsize=8)
        ax.set_title('Where trails can reflect GRAVES to the receiver, %s UTC, %s, at %.0f km'
                     % (t.strftime('%Y-%m-%d %H:%M'), self.c_src.currentText(), geo['h_km']), fontsize=9)
        ax.set_xlabel('longitude')
        ax.set_ylabel('latitude')
        _style_ax(ax)
        fig.colorbar(im, ax=ax, label='relative strength (square root)')
        fig.tight_layout()
        self.can_g.draw()

    # ----------------------------------------------------------------------------------------------- Offline bundle
    def _tab_bundle(self):
        w = QtWidgets.QWidget()
        v = QtWidgets.QVBoxLayout(w)
        t = QtWidgets.QLabel(
            'Makes a folder (and a .zip) to give to someone else: the program, your 3D model and everything needed to '
            'install and run it on a Windows computer with no internet - the Miniforge Python installer, the Python '
            'packages (wheels) and the 3D library files. Making it needs an internet connection once. PyTorch '
            '(about 200 MB) is only needed for training a new network; viewing and re-running with a saved model '
            'do not need it.')
        t.setWordWrap(True)
        v.addWidget(t)
        self.e_bundle = QtWidgets.QLineEdit(self.qs.value('bundle', os.path.join(self.e_out.text(), 'offline_bundle')))
        self._row(v, 'Bundle folder', self.e_bundle, self._browse(self.e_bundle))
        self.k_torch = QtWidgets.QCheckBox('Include PyTorch (CPU), for training on the other computer')
        v.addWidget(self.k_torch)
        b = QtWidgets.QPushButton('Make the offline bundle')
        b.clicked.connect(self.make_bundle)
        v.addWidget(b)
        self.bundle_log = QtWidgets.QPlainTextEdit()
        self.bundle_log.setReadOnly(True)
        v.addWidget(self.bundle_log, 1)
        return w

    def make_bundle(self):
        dst = self.e_bundle.text().strip()
        self.qs.setValue('bundle', dst)
        out = self.e_out.text().strip()
        torch = self.k_torch.isChecked()
        sig = _Signals()
        sig.log.connect(lambda s: self.bundle_log.appendPlainText(s))
        self._bsig = sig

        def work():
            try:
                fn = self.core.make_offline_bundle(dst, out, with_torch=torch, progress=lambda s: sig.log.emit(s))
                sig.log.emit('Bundle ready: %s' % fn)
            except Exception as ex:
                traceback.print_exc()
                sig.log.emit('FAILED: %s' % ex)
        threading.Thread(target=work, daemon=True).start()

    # ------------------------------------------------------------------------------------------------------- About
    def _tab_about(self):
        t = QtWidgets.QTextBrowser()
        t.setOpenExternalLinks(True)
        t.setPlainText(self.manual or 'See README.txt')
        return t


def install(win, core, html=None, manual=''):
    return App(win, core, html, manual)
