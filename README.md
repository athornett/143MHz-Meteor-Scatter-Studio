# 143MHz Meteor Scatter Studio

Radio meteor echoes from the **GRAVES** space-surveillance radar (143.050 MHz), modelled in 3D with the forward-scatter geometry of every hour and a physics-informed neural network. Built for the 143.050 MHz Moxon at **Lichfield Radio Observatory** (UK) and the Spectrum Lab meteor logger.

Andrew Thornett ([astronomy.me.uk](https://astronomy.me.uk)), with the assistance of Claude AI (Anthropic). Free software, GNU AGPL-3.0. **Permanent beta**: see [DISCLAIMER.txt](DISCLAIMER.txt).

## What it does

- Reads Spectrum Lab `event_log_YYYYMM.csv` / `hourly_log_YYYYMM.csv` files and removes interference bursts.
- Works out where trails at ~100 km can reflect GRAVES to the receiver (specular forward scatter), for 6 sporadic sources and 14 showers, hour by hour, in **C++** (`cpp/meteor_core.cpp`, with a numpy twin).
- Fits a Poisson physics model (source strengths and receiver sensitivity) and trains an ensemble of small neural networks (PyTorch) on top.
- Writes an interactive **3D model** for any web browser: the reflection band over France with a replay of logged echoes, a two-year landscape of hourly rates, a cloud of every echo, and 3D relationship plots.

## Three versions

| Folder | How to run |
|---|---|
| `143MHz_Meteor_Scatter_Studio_V1.0_GRC/` | Open the `.grc` in GNU Radio Companion 3.10+ |
| `143MHz_Meteor_Scatter_Studio_V1.0_small_blocks_GRC/` | The same, split into small blocks (see the Block Guide) |
| `143MHz_Meteor_Scatter_Studio_Standalone_V1.0/` | No GNU Radio: run `_1_INSTALL_...bat` once, then `_2_RUN_...bat` |

Command line: `python python/ms_pipeline.py "<log folder>" "<output folder>" [--model saved.msnn]`

## Example: LRO, Aug 2024 to Dec 2026

`your_meteor_model/` holds the model trained on 40,079 echoes logged at LRO and its 3D page (open `your_meteor_model/3D_model/index.html`). On months held out from fitting, the physics model reproduces daily totals with r = 0.80; the network is about level with it (see `RELEASE_TEST_REPORT.txt`).

## Downloads

The [V1.0 release](../../releases) has the complete package as a zip, and an **offline bundle** (Windows 64-bit, ~319 MB) that installs everything, PyTorch included, with no internet. Make your own with `_0_MAKE_OFFLINE_BUNDLE.bat` or the program's Offline bundle tab.

Manuals: [`Manuals/`](Manuals) and [README.txt](README.txt).
