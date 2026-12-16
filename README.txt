=====  143MHZ METEOR SCATTER STUDIO  V1.3 BETA (161226)  =====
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
  143MHz_Meteor_Scatter_Studio_V1.3_GRC/               open 143MHz_Meteor_Scatter_Studio_V1.3.grc in GNU Radio Companion (3.10+)
  143MHz_Meteor_Scatter_Studio_V1.3_small_blocks_GRC/  the same, its code split into small blocks (one per job)
  143MHz_Meteor_Scatter_Studio_Standalone_V1.3/        no GNU Radio needed: run _1_INSTALL_... once, then _2_RUN_...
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
