# SPDX-License-Identifier: AGPL-3.0-only
"""Builds the 143MHz Meteor Scatter Studio release: both flowgraphs, the Standalone folder, C++ sources and DLL,
manuals, your model, the SHA-256 manifest and the .zip files.  python build_release.py <destination folder>"""
import base64, datetime, hashlib, json, os, re, shutil, sys, textwrap, zipfile, zlib
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(HERE, 'ref_other_projects', '1420MHz_Neural_Studio_V1.1_Complete_141226')
NS_SA = os.path.join(REF, '1420MHz_Neural_Studio_Standalone_V1.1')
VER, DATE = 'V1.3', '161226'
NAME = '143MHz_Meteor_Scatter_Studio'
TITLE = '143MHz Meteor Scatter Studio'
FULLVER = '%s BETA (%s)' % (VER, DATE)
REL = '%s_%s_Complete_%s' % (NAME, VER, DATE)
GRC = '%s_%s.grc' % (NAME, VER)
GRC_S = '%s_%s_small_blocks.grc' % (NAME, VER)
FG_ID = 'Meteor_Scatter_Studio_143MHz_V1_3'
SMALL = ['ms_geometry', 'ms_native', 'ms_logs', 'ms_network', 'ms_viewer', 'ms_pipeline', 'ms_bundle']
EXP_TEXT = 'EXPERIMENTAL. 143MHz Meteor Scatter Studio is an experimental machine-learning project. Its physics model and neural\nnetworks learn from a limited set of meteor echoes logged at one observatory, and what they report are approximations\nthat can be imprecise or wrong. They are not an authoritative account of meteor astronomy or of the meteor showers,\nand they are not new measurements. Where they agree with established meteor science, that is a check on the method;\nwhere they disagree, the likeliest cause is the method or the data, not a discovery. For anything important, rely on\nestablished meteor science (for example the IMO shower calendar) and the peer-reviewed literature.\n'
B = lambda n: open(os.path.join(HERE, 'blocks', n + '.py'), encoding='utf-8').read()

MANUAL = """=====  143MHZ METEOR SCATTER STUDIO  %(v)s  =====
Radio meteor scatter from the GRAVES space-surveillance radar (143.050 MHz), modelled in 3D, with a physics-informed
neural network. Made for Lichfield Radio Observatory's 143.050 MHz Moxon and the Spectrum Lab meteor logger.
Andrew Thornett (astronomy.me.uk), with the assistance of Claude AI (Anthropic). Free software, GNU AGPL-3.0.

STATUS: EXPERIMENTAL
  143MHz Meteor Scatter Studio is an experimental machine-learning project. Its physics model and neural
  networks learn from a limited set of meteor echoes logged at one observatory, and what they report are approximations
  that can be imprecise or wrong. They are not an authoritative account of meteor astronomy or of the meteor showers,
  and they are not new measurements. Where they agree with established meteor science, that is a check on the method;
  where they disagree, the likeliest cause is the method or the data, not a discovery. For anything important, rely on
  established meteor science (for example the IMO shower calendar) and the peer-reviewed literature.

WHAT IT DOES
  * Reads the Spectrum Lab logs written by the LRO conditional-actions file (event_log_YYYYMM.csv - one line per
    echo: date, time, number, peak signal, noise, SNR, peak audio frequency, duration - and hourly_log_YYYYMM.csv,
    used as the record of when the receiver was on).
  * Finds interference: hours with many more 'echoes' than usual for that time of day, spread over hundreds of Hz
    of audio frequency and with SNR just at the trigger level. Meteor echoes from GRAVES all return within a few
    tens of Hz of the carrier, so shower peaks are kept.
  * Works out the forward-scatter geometry for every hour: a trail at about 100 km reflects GRAVES into the Moxon
    only where it is perpendicular to the bisector of the directions to the two stations. For each radiant this
    gives a band over the meteor layer, weighted by the Moxon pattern, GRAVES gain, ranges and the flux through
    the layer. Summed, it is the station's response to that radiant at that moment. This runs in C++
    (meteor_core.dll), or numpy when the DLL is missing - the two agree to 1e-13.
  * Sources: the six sporadic sources (helion, antihelion, north and south apex, north and south toroidal) and 14
    showers (Quadrantids, Lyrids, eta Aquariids, Daytime Arietids, Daytime zeta Perseids, Southern delta
    Aquariids, Perseids, Daytime Sextantids, Draconids, Orionids, Northern Taurids, Leonids, Geminids, Ursids).
  * Physics model: rate = exp(gamma x (noise - typical noise)) x sum of w x response, fitted by Poisson maximum
    likelihood. The weights w say how strongly each source is seen at your station; gamma how the echo count falls
    as the receiver noise rises (the station's sensitivity).
  * Neural network (trained as in 1420MHz Neural Studio: PyTorch, early stopping on a separate set of weeks,
    weights kept in a portable model file, run by numpy or C++): an ensemble of five small networks learns a
    correction on top of the physics from the source responses, the noise level and the time of day.
  * Converts the logged times to UTC. Spectrum Lab writes the PC clock, which at LRO is UK local time (GMT in
    winter, BST in summer); choose 'UTC all year' in the Run tab if your PC clock runs on UTC. A clock check
    fits summer and winter separately: they should be best at the same time shift; if summer is best about an
    hour earlier, the logs are on summer time and the setting is wrong.
  * Meteor rates over time, from the logs alone (no model): the daily rate (echoes per receiver-on hour,
    interference removed, days with at least 12 hours), the sporadic background (a 21-day running median), the
    days standing at least 5 sigma and 1.5 times above it, each matched to the shower active on that date (by
    solar longitude: 'possible' when it is on the edge of the shower's window), and every shower in every year
    graded detected / weak / not seen.
  * Writes an interactive 3D model (a folder: index.html, data.js, lib/) and opens it in your web browser:
      Over France    the Earth from Lichfield to GRAVES with the coast, the 100 km meteor layer glowing where
                     reflections are possible this hour, the radiants as arrows, reflection paths and a replay of
                     the logged echoes (placed where the geometry allows - one station cannot fix where a single
                     echo was). Time slider, play, jump to shower peaks, Moxon bearing, layer height.
      Two years      a landscape of echoes per hour: date along, hour of day across - observed, network,
                     physics or observed minus network.
      Every echo     all the echoes as a cloud: date, hour of day, duration / Doppler / SNR, coloured by SNR.
      Relationships  3D plots: duration x SNR x Doppler; echo rate against the apex response and the receiver
                     noise; month x hour of day; the SNR - duration distribution.
      Year by year   each calendar year of daily rates as a ribbon, side by side, so the showers line up; the
                     peaks are labelled with the shower each matches.
    Below the 3D view: meteor rates over time with every peak labelled, every shower in every year, daily echoes against the model, the average day by season, where your echoes come from
    and how well the model predicts on months it never saw.

THE WINDOW
  Run          choose the log folder and the output folder, the Moxon bearing, the layer height, the receiver
               position, the log clock (UK local time or UTC) and the transmitter model; train the network or use a saved .msnn model; Run.
               Output: meteor_rate_model.msnn (the model), meteor_model_report.json, 3D_model/ (the page).
  Results      daily echoes against the models, the average day by season, the share of each source.
  Meteor rates the daily rate against the sporadic background with the shower matched to each peak, and the
               list of peaks and of every shower in every year.
  Geometry     a map of where trails can reflect GRAVES to you, for any time and any radiant.
  Offline bundle  makes a folder and .zip to give to someone else: the program, your 3D model, the Miniforge
               Python installer, the Python packages for Windows (and PyTorch if ticked) and the 3D library files,
               so the other computer needs no internet.
  About        this manual.

THREE VERSIONS (the same program)
  %(n)s_%(v0)s_GRC/               open %(grc)s in GNU Radio Companion (3.10+)
  %(n)s_%(v0)s_small_blocks_GRC/  the same, its code split into small blocks (one per job)
  %(n)s_Standalone_%(v0)s/        no GNU Radio needed: run _1_INSTALL_... once, then _2_RUN_...
  GNU Radio versions: training needs PyTorch in GNU Radio's Python (python -m pip install torch --index-url
  https://download.pytorch.org/whl/cpu). With a saved .msnn model, nothing extra is needed.

THE C++ LIBRARY
  cpp/meteor_core.cpp: the geometry grid, the specular map, the hourly response of every radiant (threaded), solar
  longitude and sidereal time, hourly event statistics and the network's forward pass. native/meteor_core.dll is
  built with MSVC (cpp/build_windows.bat); cpp/build_linux.sh builds libmeteor_core.so. The program looks for it in
  native/ beside itself, or in the folder named by METEOR_CORE_DIR.

THE COMMAND LINE
  python python/ms_pipeline.py "<log folder>" "<output folder>" [--model saved.msnn]
  python python/ms_bundle.py "<bundle folder>" "<output folder>" [--torch]

ASSUMPTIONS (change them in the Run tab, or GEOMETRY in ms_geometry)
  GRAVES 47.3480 N, 5.5151 E; Lichfield Radio Observatory 52.6814 N, 1.8264 W (approximate); Moxon aimed at GRAVES
  (133 deg), cardioid pattern with about 20 dB front-to-back, no ground lobes; GRAVES heard in every direction
  (its sidelobes); meteor layer 100 km; specular tolerance 2 deg; shower radiants fixed at their peak positions,
  activity 10^(-B |lambda - peak|) with IMO working-list values (about); logged times are converted to UTC (see 'Log times').

WHAT THE RESULTS MEAN
  Counts are small (about two echoes an hour), so most hour-to-hour scatter is chance. The physics model reproduces
  daily totals well on months it never saw; the network adds hourly detail but learns the station's own history
  too (settings and interference of 2024-25), so on new months it is about level with the physics, not better.
  The model's shower weights are averages: a year when a shower is stronger (the 2026 Geminids) shows as the
  observed rising above the model - the 'Observed minus network' landscape shows these.
  Meteor rates: the matching is by date only. A peak marked ? matches no shower in the list (it may be a minor
  shower, interference that got through, or chance); a match is a likely shower, not a proof.

EXPERIMENTAL, PERMANENT BETA - see DISCLAIMER.txt. Licence: LICENSE.txt and LICENSING.txt.
Feedback: contact@astronomy.me.uk
""" % {'v': FULLVER, 'n': NAME, 'v0': VER, 'grc': GRC}


def strip_sib(src):
    """The module body without its _THIS line and _sib function (for the one-namespace ms_core)."""
    src = re.sub(r"^_THIS = .*\n", '', src, flags=re.M)
    src = re.sub(r"^def _sib\(name\):\n(?:(?:    .*|)\n)+?(?=\S)", '', src, flags=re.M)
    src = re.sub(r"^if __name__ == '__main__':\n(?:(?:    .*|)\n)*", '', src, flags=re.M)
    return src


CORE_HEAD = '''# SPDX-License-Identifier: AGPL-3.0-only
# 143MHz Meteor Scatter Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt and LICENSING.txt.
"""143MHz Meteor Scatter Studio - the calculations (block ms_core): the Spectrum Lab logs and interference, the
forward-scatter geometry (C++ meteor_core with a numpy twin), the physics model and the neural network, the 3D
model page and the offline bundle. In the small blocks flowgraph these are the blocks %s."""
import os as _os
import sys as _sys


class _NS(object):
    pass


_ns = _NS()
_ns.__dict__ = globals()


def _sib(name):
    """In this one-module version every part lives in this namespace."""
    return _ns

''' % ', '.join(SMALL)

AGG = '''# SPDX-License-Identifier: AGPL-3.0-only
"""143MHz Meteor Scatter Studio - all the calculations in one namespace (as the module ms_core of the GNU Radio
version), for the window."""

_THIS = 'ms_core'      # this module's block ID
%s

_KEEP = ('_THIS', '_sib', '_KEEP', '_Here', '_here')
for _n in %r:                      # every name of the blocks this one builds on
    globals().update(dict((k, v) for k, v in vars(_sib(_n)).items() if not k.startswith('__') and k not in _KEEP))
'''


def sib_src():
    s = B('ms_logs')
    m = re.search(r"^def _sib\(name\):\n(?:(?:    .*|)\n)+?(?=\S)", s, flags=re.M)
    return 'import os\n\n\n' + m.group(0)


def html_module():
    html = open(os.path.join(HERE, 'viewer', 'index.html'), encoding='utf-8').read()
    blobs = {}
    for fn in ('three.min.js', 'OrbitControls.js'):
        blobs[fn] = base64.b64encode(zlib.compress(open(os.path.join(HERE, 'viewer', 'lib', fn), 'rb').read(), 9)).decode()
    hb = base64.b64encode(zlib.compress(html.encode('utf-8'), 9)).decode()
    wrap = lambda b: '\n'.join(textwrap.wrap(b, 110))
    out = ['# SPDX-License-Identifier: AGPL-3.0-only',
           '# 143MHz Meteor Scatter Studio - Copyright (C) 2026 Andrew Thornett. GNU AGPL-3.0: see LICENSE.txt.',
           '"""143MHz Meteor Scatter Studio - ms_viewer_html - the 3D page (index.html) and the two library files it',
           'uses (three.js r128 and OrbitControls, MIT licence, (C) three.js authors), carried inside the flowgraph so',
           'the 3D model works with no internet. Stored zlib-compressed and base64-encoded."""',
           'import base64', 'import zlib', '', '_THIS = \'ms_viewer_html\'', '',
           '_PAGE = """\n%s"""' % wrap(hb), '', '_LIBS = {']
    for fn, b in blobs.items():
        out.append('    %r: """\n%s""",' % (fn, wrap(b)))
    out += ['}', '', '',
            'def page():', '    """The text of index.html."""',
            '    return zlib.decompress(base64.b64decode(_PAGE.replace("\\n", ""))).decode("utf-8")', '', '',
            'def libs():', '    """{file name: bytes} of the library files."""',
            '    return dict((k, zlib.decompress(base64.b64decode(v.replace("\\n", "")))) for k, v in _LIBS.items())', '']
    return '\n'.join(out)


def manual_module():
    return ('# SPDX-License-Identifier: AGPL-3.0-only\n"""143MHz Meteor Scatter Studio - ms_manual - the manual (About '
            'tab)."""\n_THIS = \'ms_manual\'\nTEXT = %r\n' % MANUAL)


FINISH = '''# SPDX-License-Identifier: AGPL-3.0-only
# 143MHz Meteor Scatter Studio: the window (header and tabs from ms_gui)
print('143MHz Meteor Scatter Studio: all blocks created - building the window', flush=True)
from PyQt5 import QtWidgets as _QW, QtCore as _QC
self.setWindowTitle('143MHz Meteor Scatter Studio %s' % self.ms_version)
_hdr = _QW.QLabel('<span style="font-size:15pt; color:#fff"><b>143MHz</b> Meteor Scatter Studio</span> '
                  '<span style="color:#ff9a80">%s</span> &nbsp; <span style="color:#cfe2ff">GRAVES meteor echoes '
                  'in 3D, with a physics-informed neural network &nbsp;|&nbsp; Andrew Thornett</span>' % self.ms_version)
_hdr.setStyleSheet('QLabel { background: #0a0f1d; padding: 6px 10px; border-radius: 3px; }')
self.top_layout.insertWidget(0, _hdr)
self._ms_app = ms_gui.install(self, ms_core, html=ms_viewer_html, manual=ms_manual.TEXT)
_QC.QTimer.singleShot(0, lambda: print('143MHz Meteor Scatter Studio: flowgraph started and running', flush=True))
'''


def note_text(small):
    blocks = (', '.join(SMALL) + ' (the calculations), ms_core (all of them in one namespace)') if small else \
        'ms_core (the calculations)'
    return ('=====  143MHZ METEOR SCATTER STUDIO  %s%s  =====\n'
            'GRAVES (143.050 MHz) meteor echoes from the Spectrum Lab logs, the forward-scatter geometry of every hour,\n'
            'a physics model and a neural network of the meteor rate, and an interactive 3D model in the web browser.\n'
            'Andrew Thornett (astronomy.me.uk), with the assistance of Claude AI (Anthropic).\n\n'
            'THE FLOWGRAPH: no receiver - the program works on the log files. The window (tabs Run, Results, Meteor rates,\n'
            'Geometry, Offline bundle, About) is built by the snippet ms_finish from the modules %s, ms_gui (the\n'
            'window), ms_viewer_html (the 3D page and its libraries) and ms_manual. The fast routines are in C++\n'
            '(native/meteor_core.dll beside this file); numpy is used when it is missing.\n'
            'A tiny stream (ms_idle_src -> ms_idle_sink) gives the scheduler something to run; it does nothing.\n\n'
            'STATUS: EXPERIMENTAL. An experimental machine-learning project: its results are approximations that can be\n'
            'imprecise or wrong, not an authoritative account of meteor astronomy - see DISCLAIMER.txt.\n\n'
            'PERMANENT BETA. Amateur-produced software, given free in the hope that it is useful, with NO GUARANTEE of\n'
            'any kind. Use it at your own risk. Please report problems and ideas to contact@astronomy.me.uk.\n\n'
            'VERSION HISTORY\n  V1.3  16 Dec 2026  Marked experimental: Status notice in the About tab, manuals, DISCLAIMER and 3D page.\n  V1.2  15 Dec 2026  Meteor rates over time: the daily rate against the sporadic background, peaks\n                    matched to showers, every shower in every year; a Meteor rates tab and a Year by year 3D view.\n  V1.1  15 Dec 2026  Log times converted from UK local time (GMT/BST) to UTC, with a Log times setting;\n                    the clock check now fits summer and winter separately.\n  V1.0  15 Dec 2026  First version.\n'
            % (FULLVER, ' small blocks' if small else '', blocks))


def blk(name, bid, params, x, y, comment=''):
    p = {'alias': ''}
    p.update(params)
    p['comment'] = comment
    return {'name': name, 'id': bid, 'parameters': p,
            'states': {'bus_sink': False, 'bus_source': False, 'bus_structure': None, 'coordinate': [x, y],
                       'rotation': 0, 'state': 'enabled'}}


def flowgraph(small):
    blocks = [blk('ms_readme', 'note', {'note': note_text(small)}, 8, 8),
              blk('ms_version', 'variable', {'value': repr(VER + ' BETA'), 'comment': ''}, 8, 120)]
    x = 200
    if small:
        for n in SMALL:
            doc = re.search(r'"""(.*?)\n', B(n), flags=re.S).group(1)
            blocks.append(blk(n, 'epy_module', {'source_code': B(n)}, x, 120, doc[:120]))
            x += 150
        blocks.append(blk('ms_core', 'epy_module', {'source_code': AGG % (sib_src().replace("'ms_logs'", "'ms_core'"), SMALL)},
                          x, 120, 'All the calculations in one namespace, for the window.'))
    else:
        core = CORE_HEAD + '\n\n'.join('# ' + '=' * 30 + ' %s ' % n + '=' * 30 + '\n' + strip_sib(B(n)) for n in SMALL)
        blocks.append(blk('ms_core', 'epy_module', {'source_code': core}, x, 120,
                          'The calculations: logs, interference, geometry (C++), physics, neural network, 3D page, bundle.'))
    blocks += [blk('ms_gui', 'epy_module', {'source_code': B('ms_gui')}, 200, 260, 'The window: its tabs.'),
               blk('ms_viewer_html', 'epy_module', {'source_code': html_module()}, 400, 260,
                   'The 3D page and its libraries, for working with no internet.'),
               blk('ms_manual', 'epy_module', {'source_code': manual_module()}, 600, 260, 'The manual.'),
               blk('ms_idle_src', 'blocks_vector_source_x', {'affinity': '', 'maxoutbuf': '0', 'minoutbuf': '0',
                   'repeat': 'False', 'tags': '[]', 'type': 'float', 'vector': '(0.0,)', 'vlen': '1'}, 8, 400,
                   'A tiny stream (one zero) so the scheduler has something to run; the program works on files.'),
               blk('ms_idle_sink', 'blocks_null_sink', {'affinity': '', 'bus_structure_sink': '[[0,],]',
                   'num_inputs': '1', 'type': 'float', 'vlen': '1'}, 248, 400),
               blk('ms_finish', 'snippet', {'code': FINISH, 'priority': '0', 'section': 'main_after_init'}, 8, 520,
                   'Builds the window: header and tabs.')]
    opts = {'parameters': {
        'author': 'Andrew Thornett (with the assistance of Claude AI, Anthropic).', 'catch_exceptions': 'True',
        'category': '[GRC Hier Blocks]', 'cmake_opt': '', 'comment': '',
        'copyright': 'Copyright (C) 2026 Andrew Thornett, GNU AGPL-3.0 (AGPL-3.0-only). See LICENSE.txt.',
        'description': 'GRAVES 143.050 MHz meteor scatter: geometry, neural network and a 3D model.',
        'gen_cmake': 'On', 'gen_linking': 'dynamic', 'generate_options': 'qt_gui', 'hier_block_src_path': '.:',
        'id': FG_ID + ('_small' if small else ''), 'max_nouts': '0', 'output_language': 'python', 'placement': '(0,0)',
        'qt_qss_theme': '', 'realtime_scheduling': '', 'run': 'True', 'run_command': '{python} -u {filename}',
        'run_options': 'prompt', 'sizing_mode': 'fixed', 'thread_safe_setters': '',
        'title': '%s %s%s' % (TITLE, FULLVER, ' small blocks' if small else ''), 'window_size': '(1400,900)'},
        'states': {'bus_sink': False, 'bus_source': False, 'bus_structure': None, 'coordinate': [20, 20],
                   'rotation': 0, 'state': 'enabled'}}
    return {'options': opts, 'blocks': blocks, 'connections': [['ms_idle_src', '0', 'ms_idle_sink', '0']],
            'metadata': {'file_format': 1, 'grc_version': '3.10.12.0'}}


class _Dumper(yaml.SafeDumper):
    pass


def _str(d, s):
    if '\n' in s:
        s = '\n'.join(l.rstrip() for l in s.split('\n'))
        return d.represent_scalar('tag:yaml.org,2002:str', s, style='|')
    return d.represent_scalar('tag:yaml.org,2002:str', s)


_Dumper.add_representer(str, _str)


def write_grc(fn, small):
    txt = yaml.dump(flowgraph(small), Dumper=_Dumper, sort_keys=False, width=1000, allow_unicode=True)
    open(fn, 'w', encoding='utf-8', newline='\n').write(txt)
    back = yaml.safe_load(open(fn, encoding='utf-8'))          # must read back to the same text
    for b in back['blocks']:
        if b['id'] == 'epy_module':
            compile(b['parameters']['source_code'], b['name'], 'exec')
    return fn


def sha(fn):
    h = hashlib.sha256()
    h.update(open(fn, 'rb').read())
    return h.hexdigest()


def text_files(dst):
    lic = open(os.path.join(REF, 'LICENSE.txt'), encoding='utf-8').read()
    open(os.path.join(dst, 'LICENSE.txt'), 'w', encoding='utf-8').write(lic)
    open(os.path.join(dst, 'DISCLAIMER.txt'), 'w', encoding='utf-8').write(
        ('%s %s - DISCLAIMER\n\n' % (TITLE, FULLVER)) + EXP_TEXT + ('\nPERMANENT BETA. This is amateur-produced software, given free in the hope that it is useful, '
        'with NO GUARANTEE of\nany kind. No liability is accepted for any damage or loss from its use (to your data, '
        'computer or anything else), and its\nsecurity is not guaranteed. Use it at your own risk.\n\nThe geometry, '
        'the physics model, the neural network and the 3D model (in particular where the replay places echoes)\nare '
        'estimates from simplified assumptions - see the manual. Check them against your own judgement before relying '
        'on them.\n\nPlease report problems and ideas: contact@astronomy.me.uk (astronomy.me.uk).\n'))
    open(os.path.join(dst, 'LICENSING.txt'), 'w', encoding='utf-8').write(
        '%s %s - LICENSING\n\nCopyright (C) 2026 Andrew Thornett (astronomy.me.uk), with the assistance of Claude AI '
        '(Anthropic).\n\n%s is free software: you can redistribute it and/or modify it under the terms of the GNU '
        'Affero\nGeneral Public License version 3 as published by the Free Software Foundation (AGPL-3.0-only). The '
        'full text is in\nLICENSE.txt. It comes WITHOUT ANY WARRANTY; see DISCLAIMER.txt.\n\nWhat is covered: the '
        'flowgraphs (.grc) and everything embedded in them, the C++ library meteor_core, the Python modules,\nthe '
        'Standalone launcher and engine, the installer scripts and the manuals. Parts from Andrew Thornett\'s other '
        'programs,\nunder the same licence: the Standalone engine grlite (RadioScope / 1420MHz Galaxy Studio / '
        '1420MHz Neural Studio).\n\nThird-party files carried with it keep their own licences: three.js r128 and '
        'OrbitControls (MIT licence,\nCopyright 2010-2021 three.js authors), inside ms_viewer_html and in lib/ of '
        'the 3D model. The Python packages\n(numpy, scipy, PyQt5, matplotlib, PyYAML, PyTorch) are not part of it '
        'and keep their own licences.\n\nIf you change the program and let other people use it over a network, the '
        'AGPL asks you to offer them its source.\n' % (TITLE, FULLVER, TITLE))
    open(os.path.join(dst, 'README.txt'), 'w', encoding='utf-8').write(MANUAL)


def manual_docx(fn, small_guide=False):
    import docx
    d = docx.Document()
    d.add_heading('%s %s%s' % (TITLE, FULLVER, ' - small blocks Block Guide' if small_guide else ' - Manual'), 0)
    if small_guide:
        d.add_heading('Status: Experimental', 1)
        d.add_paragraph(' '.join(EXP_TEXT.replace('EXPERIMENTAL. ', '').split()) + ' See DISCLAIMER.txt.')
        d.add_paragraph('The small blocks flowgraph splits the calculations into one embedded Python module per job. '
                        'Each finds the others by block ID (so the IDs must not change); ms_core gathers them into '
                        'one namespace for the window.')
        for n in SMALL + ['ms_gui']:
            doc = re.search(r'"""(.*?)"""', B(n), flags=re.S).group(1)
            d.add_heading(n, 1)
            for para in doc.split('\n\n'):
                d.add_paragraph(' '.join(l.strip() for l in para.split('\n')))
        for n, t in (('ms_core', 'All the calculations in one namespace, for the window.'),
                     ('ms_viewer_html', 'The 3D page and the three.js library files, compressed, so it works offline.'),
                     ('ms_manual', 'The manual, for the About tab.'), ('ms_finish', 'Snippet: builds the window.'),
                     ('ms_idle_src / ms_idle_sink', 'A tiny stream so the scheduler has something to run.')):
            d.add_heading(n, 1)
            d.add_paragraph(t)
    else:
        for line in MANUAL.split('\n'):
            if line and line == line.upper() and not line.startswith(' ') and len(line) < 80:
                d.add_heading(line.strip('= ').title(), 1)
            elif line.strip():
                d.add_paragraph(line.rstrip(), style='Normal')
    d.save(fn)


def main(dest):
    root = os.path.join(dest, REL)
    if os.path.exists(root):
        shutil.rmtree(root)
    os.makedirs(root)
    text_files(root)
    open(os.path.join(root, 'METEOR_STUDIO_PACKAGE.txt'), 'w').write('%s %s\n' % (TITLE, FULLVER))
    man = os.path.join(root, 'Manuals')
    os.makedirs(man)
    mfn = '%s_%s_Manual_%s.docx' % (NAME, VER, DATE)
    gfn = '%s_%s_small_blocks_Block_Guide_%s.docx' % (NAME, VER, DATE)
    manual_docx(os.path.join(man, mfn))
    manual_docx(os.path.join(man, gfn), True)
    dll = os.path.join(HERE, 'native', 'meteor_core.dll')
    # the two GRC folders
    built = {}
    for small, folder in ((False, '%s_%s_GRC' % (NAME, VER)), (True, '%s_%s_small_blocks_GRC' % (NAME, VER))):
        d = os.path.join(root, folder)
        os.makedirs(os.path.join(d, 'native'))
        fn = write_grc(os.path.join(d, GRC_S if small else GRC), small)
        built[small] = fn
        shutil.copy2(dll, os.path.join(d, 'native'))
        for t in ('LICENSE.txt', 'LICENSING.txt', 'DISCLAIMER.txt', 'README.txt'):
            shutil.copy2(os.path.join(root, t), d)
        shutil.copy2(os.path.join(man, gfn if small else mfn), d)
    # Standalone
    sa = os.path.join(root, '%s_Standalone_%s' % (NAME, VER))
    os.makedirs(os.path.join(sa, 'native'))
    shutil.copy2(built[False], sa)
    shutil.copy2(built[True], sa)
    shutil.copy2(dll, os.path.join(sa, 'native'))
    shutil.copytree(os.path.join(NS_SA, 'neural_gui', 'grlite'), os.path.join(sa, 'meteor_gui', 'grlite'),
                    ignore=shutil.ignore_patterns('__pycache__'))
    launcher = open(os.path.join(HERE, 'standalone', 'meteor_studio.py'), encoding='utf-8').read()
    launcher = launcher.replace('BUNDLED_GRC_SHA256 = {}', 'BUNDLED_GRC_SHA256 = %r' % {GRC: sha(built[False]), GRC_S: sha(built[True])})
    open(os.path.join(sa, 'meteor_gui', 'meteor_studio.py'), 'w', encoding='utf-8').write(launcher)
    for f in os.listdir(os.path.join(HERE, 'standalone')):
        if f != 'meteor_studio.py':
            shutil.copy2(os.path.join(HERE, 'standalone', f), sa)
    for t in ('LICENSE.txt', 'LICENSING.txt', 'DISCLAIMER.txt', 'README.txt'):
        shutil.copy2(os.path.join(root, t), sa)
    shutil.copy2(os.path.join(man, mfn), sa)
    # C++ and plain Python
    shutil.copytree(os.path.join(HERE, 'cpp'), os.path.join(root, 'cpp'),
                    ignore=shutil.ignore_patterns('*.obj', '*.exp', '*.lib', '*.dll'))
    py = os.path.join(root, 'python')
    os.makedirs(os.path.join(py, 'viewer', 'lib'))
    for n in SMALL + ['ms_gui']:
        shutil.copy2(os.path.join(HERE, 'blocks', n + '.py'), py)
    shutil.copy2(os.path.join(HERE, 'viewer', 'index.html'), os.path.join(py, 'viewer'))
    for f in ('three.min.js', 'OrbitControls.js'):
        shutil.copy2(os.path.join(HERE, 'viewer', 'lib', f), os.path.join(py, 'viewer', 'lib'))
    os.makedirs(os.path.join(py, 'native'))
    shutil.copy2(dll, os.path.join(py, 'native'))
    # the user's model
    out = os.path.join(HERE, 'out')
    if os.path.isdir(out):
        shutil.copytree(out, os.path.join(root, 'your_meteor_model'))
    print('built', root)
    return root, built


def finish(root, report_text):
    open(os.path.join(root, 'RELEASE_TEST_REPORT.txt'), 'w', encoding='utf-8').write(report_text)
    files = {}
    for d, _, fs in os.walk(root):
        for f in sorted(fs):
            p = os.path.join(d, f)
            files[os.path.relpath(p, root).replace('\\', '/')] = sha(p)
    json.dump({'release': REL, 'made': datetime.datetime.now().isoformat(timespec='seconds'), 'files': files},
              open(os.path.join(root, 'RELEASE_MANIFEST_SHA256.json'), 'w'), indent=1)
    zfn = root + '.zip'
    with zipfile.ZipFile(zfn, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for d, _, fs in os.walk(root):
            for f in fs:
                p = os.path.join(d, f)
                z.write(p, os.path.join(REL, os.path.relpath(p, root)))
    return zfn


if __name__ == '__main__':
    if sys.argv[1:2] == ['finish']:
        print(finish(sys.argv[2], open(sys.argv[3], encoding='utf-8').read()))
    else:
        main(sys.argv[1])
