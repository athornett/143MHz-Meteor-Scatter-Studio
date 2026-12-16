# 143MHz Meteor Scatter Studio

> [!WARNING]
> **Experimental machine-learning project.** The physics model and neural networks in 143MHz Meteor Scatter Studio learn from a limited set of meteor echoes logged at one observatory. Their results (rates, shower identifications, the 3D reflection model) are approximations that can be imprecise or wrong. They are **not an authoritative account of meteor astronomy or of the meteor showers**, and they are not new measurements. Where they agree with established meteor science, that is a check on the method. Where they disagree, the likeliest cause is a limitation of the method or the data. For anything important, rely on established meteor science (for example the IMO shower calendar) and the peer-reviewed literature. See [DISCLAIMER.txt](DISCLAIMER.txt).

Radio meteor echoes from the **GRAVES** space-surveillance radar (143.050 MHz), modelled in 3D with the forward-scatter geometry of every hour and a physics-informed neural network. Built for the 143.050 MHz Moxon at **Lichfield Radio Observatory** (UK) and the Spectrum Lab meteor logger.

Andrew Thornett ([astronomy.me.uk](https://astronomy.me.uk)), with the assistance of Claude AI (Anthropic). Free software, GNU AGPL-3.0. **Permanent beta**: see [DISCLAIMER.txt](DISCLAIMER.txt).

## What it does

- Reads Spectrum Lab `event_log_YYYYMM.csv` / `hourly_log_YYYYMM.csv` files, converts the PC-clock times to UTC (UK local time GMT/BST by default, or UTC all year) and removes interference bursts.
- Checks the log clock: summer and winter are fitted separately and should be best at the same time shift.
- Works out where trails at ~100 km can reflect GRAVES to the receiver (specular forward scatter), for 6 sporadic sources and 14 showers, hour by hour, in **C++** (`cpp/meteor_core.cpp`, with a numpy twin).
- Fits a Poisson physics model (source strengths and receiver sensitivity) and trains an ensemble of small neural networks (PyTorch) on top.
- Charts the **meteor rate over time** from the logs alone: the daily rate against the sporadic background, every significant peak matched to the shower active on that date, and every shower in every year graded detected / weak / not seen.
- Writes an interactive **3D model** for any web browser: the reflection band over France with a replay of logged echoes, a two-year landscape of hourly rates, a cloud of every echo, 3D relationship plots, and a year-by-year view where the showers line up from year to year.

## Three versions

| Folder | How to run |
|---|---|
| `143MHz_Meteor_Scatter_Studio_V1.3_GRC/` | Open the `.grc` in GNU Radio Companion 3.10+ |
| `143MHz_Meteor_Scatter_Studio_V1.3_small_blocks_GRC/` | The same, split into small blocks (see the Block Guide) |
| `143MHz_Meteor_Scatter_Studio_Standalone_V1.3/` | No GNU Radio: run `_1_INSTALL_...bat` once, then `_2_RUN_...bat` |

Command line: `python python/ms_pipeline.py "<log folder>" "<output folder>" [--model saved.msnn]`

## Example: LRO, Aug 2024 to Dec 2026

`your_meteor_model/` holds the model trained on 40,079 echoes logged at LRO and its 3D page (open `your_meteor_model/3D_model/index.html`). On the six months held out from fitting (26 Jun to 14 Dec 2026), the physics model reproduces daily totals with r = 0.82; the network is about level with it (see `RELEASE_TEST_REPORT.txt`).

**V1.3:** marked experimental: a Status notice in the program's About tab, the manuals and every DISCLAIMER.txt. The calculations and the model are unchanged from V1.2.

**V1.2:** meteor rates over time with the showers identified (a Meteor rates tab, a Year by year 3D view, a labelled rates chart and a table of every shower in every year). At LRO, 26 days stand clearly above the background; 17 match a shower. The strongest: Geminids 14 Dec 2026 (28 echoes/h, 8x background), Quadrantids 2025 and 2026, Perseids 2024.

**V1.1:** the LRO logs turned out to be on UK local time (BST in summer): read as UTC, summer fitted best an hour earlier than winter. V1.1 converts them to UTC; the seasons now agree and the held-out fit improved.

## Downloads

The [latest release](../../releases/latest) has the complete package as a zip, and an **offline bundle** (Windows 64-bit, ~320 MB) that installs everything, PyTorch included, with no internet. Make your own with `_0_MAKE_OFFLINE_BUNDLE.bat` or the program's Offline bundle tab.

Manuals: [`Manuals/`](Manuals) and [README.txt](README.txt).

## Demonstration videos

Two 4-minute tours of the LRO results are attached to the [V1.2 release](../../releases/tag/v1.2-151226), each with `.srt` captions:

- **one voice**: narrated by a Windows text-to-speech voice
- **two voices**: two Windows voices taking turns

`video_scripts/` holds the scripts that make them: the narration (`script.json`), speech synthesis (`tts2.ps1`, plus `tts_vet.ps1` for the second voice), timing (`timeline.py`), the animated tour (`director.js`, `mkpage.py`) and the frame renderer (`capture.mjs`, Edge headless + ffmpeg).
