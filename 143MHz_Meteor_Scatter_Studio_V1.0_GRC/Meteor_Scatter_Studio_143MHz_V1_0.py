#!/usr/bin/env python3
# -*- coding: utf-8 -*-

#
# SPDX-License-Identifier: GPL-3.0
#
# GNU Radio Python Flow Graph
# Title: 143MHz Meteor Scatter Studio V1.0 BETA (151226)
# Author: Andrew Thornett (with the assistance of Claude AI, Anthropic).
# Copyright: Copyright (C) 2026 Andrew Thornett, GNU AGPL-3.0 (AGPL-3.0-only). See LICENSE.txt.
# Description: GRAVES 143.050 MHz meteor scatter: geometry, neural network and a 3D model.
# GNU Radio version: 3.10.12.0

from PyQt5 import Qt
from gnuradio import qtgui
from gnuradio import blocks
from gnuradio import gr
from gnuradio.filter import firdes
from gnuradio.fft import window
import sys
import signal
from PyQt5 import Qt
from argparse import ArgumentParser
from gnuradio.eng_arg import eng_float, intx
from gnuradio import eng_notation
import Meteor_Scatter_Studio_143MHz_V1_0_ms_core as ms_core  # embedded python module
import Meteor_Scatter_Studio_143MHz_V1_0_ms_gui as ms_gui  # embedded python module
import Meteor_Scatter_Studio_143MHz_V1_0_ms_manual as ms_manual  # embedded python module
import Meteor_Scatter_Studio_143MHz_V1_0_ms_viewer_html as ms_viewer_html  # embedded python module
import threading


def snipfcn_ms_finish(self):
    # SPDX-License-Identifier: AGPL-3.0-only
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


def snippets_main_after_init(tb):
    snipfcn_ms_finish(tb)

class Meteor_Scatter_Studio_143MHz_V1_0(gr.top_block, Qt.QWidget):

    def __init__(self):
        gr.top_block.__init__(self, "143MHz Meteor Scatter Studio V1.0 BETA (151226)", catch_exceptions=True)
        Qt.QWidget.__init__(self)
        self.setWindowTitle("143MHz Meteor Scatter Studio V1.0 BETA (151226)")
        qtgui.util.check_set_qss()
        try:
            self.setWindowIcon(Qt.QIcon.fromTheme('gnuradio-grc'))
        except BaseException as exc:
            print(f"Qt GUI: Could not set Icon: {str(exc)}", file=sys.stderr)
        self.top_scroll_layout = Qt.QVBoxLayout()
        self.setLayout(self.top_scroll_layout)
        self.top_scroll = Qt.QScrollArea()
        self.top_scroll.setFrameStyle(Qt.QFrame.NoFrame)
        self.top_scroll_layout.addWidget(self.top_scroll)
        self.top_scroll.setWidgetResizable(True)
        self.top_widget = Qt.QWidget()
        self.top_scroll.setWidget(self.top_widget)
        self.top_layout = Qt.QVBoxLayout(self.top_widget)
        self.top_grid_layout = Qt.QGridLayout()
        self.top_layout.addLayout(self.top_grid_layout)

        self.settings = Qt.QSettings("gnuradio/flowgraphs", "Meteor_Scatter_Studio_143MHz_V1_0")

        try:
            geometry = self.settings.value("geometry")
            if geometry:
                self.restoreGeometry(geometry)
        except BaseException as exc:
            print(f"Qt GUI: Could not restore geometry: {str(exc)}", file=sys.stderr)
        self.flowgraph_started = threading.Event()

        ##################################################
        # Variables
        ##################################################
        self.ms_version = ms_version = 'V1.0 BETA'

        ##################################################
        # Blocks
        ##################################################

        self.ms_idle_src = blocks.vector_source_f((0.0,), False, 1, [])
        self.ms_idle_sink = blocks.null_sink(gr.sizeof_float*1)


        ##################################################
        # Connections
        ##################################################
        self.connect((self.ms_idle_src, 0), (self.ms_idle_sink, 0))


    def closeEvent(self, event):
        self.settings = Qt.QSettings("gnuradio/flowgraphs", "Meteor_Scatter_Studio_143MHz_V1_0")
        self.settings.setValue("geometry", self.saveGeometry())
        self.stop()
        self.wait()

        event.accept()

    def get_ms_version(self):
        return self.ms_version

    def set_ms_version(self, ms_version):
        self.ms_version = ms_version




def main(top_block_cls=Meteor_Scatter_Studio_143MHz_V1_0, options=None):

    qapp = Qt.QApplication(sys.argv)

    tb = top_block_cls()
    snippets_main_after_init(tb)
    tb.start()
    tb.flowgraph_started.set()

    tb.show()

    def sig_handler(sig=None, frame=None):
        tb.stop()
        tb.wait()

        Qt.QApplication.quit()

    signal.signal(signal.SIGINT, sig_handler)
    signal.signal(signal.SIGTERM, sig_handler)

    timer = Qt.QTimer()
    timer.start(500)
    timer.timeout.connect(lambda: None)

    qapp.exec_()

if __name__ == '__main__':
    main()
