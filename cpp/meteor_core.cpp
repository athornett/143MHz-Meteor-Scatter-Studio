// SPDX-License-Identifier: AGPL-3.0-only
// 143MHz Meteor Scatter Studio - meteor_core: the fast routines, in C++.
// Copyright (C) 2026 Andrew Thornett (with the assistance of Claude AI, Anthropic). GNU AGPL-3.0: see LICENSE.txt.
//
// Forward-scatter geometry of the GRAVES (143.050 MHz) -> receiver meteor link:
//   * a grid of cells on a spherical shell at the meteor height (default 100 km),
//   * for each cell: is it in view of both stations, the transmitter and Moxon gains, the ranges, and the
//     bisector b = u_tx + u_rx of the directions from the cell to the two stations,
//   * a meteor trail is specular (can reflect GRAVES into the receiver) when it is perpendicular to b, so a radiant
//     with unit vector d contributes where d.b ~ 0, weighted by the flux through the layer (sin of the radiant's
//     elevation at the cell), the station gains and ranges.
// Also: solar longitude, sidereal time, hourly event statistics and the forward pass of the meteor-rate network.
// Called from Python with ctypes (ms_native); every routine has a numpy twin in ms_geometry for computers
// without the DLL. Build: build_windows.bat (MSVC) or build_linux.sh (g++/clang).

#include <cmath>
#include <vector>
#include <thread>
#include <algorithm>
#include <cstring>

#if defined(_WIN32)
#define MC_API extern "C" __declspec(dllexport)
#else
#define MC_API extern "C" __attribute__((visibility("default")))
#endif

namespace {
const double PI = 3.14159265358979323846;
const double D2R = PI / 180.0;
const double RE = 6371.0;   // km, spherical Earth

struct V3 { double x, y, z; };
inline V3 sub(V3 a, V3 b) { return {a.x - b.x, a.y - b.y, a.z - b.z}; }
inline V3 add(V3 a, V3 b) { return {a.x + b.x, a.y + b.y, a.z + b.z}; }
inline double dot(V3 a, V3 b) { return a.x * b.x + a.y * b.y + a.z * b.z; }
inline double norm(V3 a) { return std::sqrt(dot(a, a)); }
inline V3 scale(V3 a, double s) { return {a.x * s, a.y * s, a.z * s}; }
inline V3 unit(V3 a) { double n = norm(a); return n > 0 ? scale(a, 1.0 / n) : a; }
inline V3 ecef(double lat, double lon, double h) {
    double r = RE + h, cl = std::cos(lat * D2R);
    return {r * cl * std::cos(lon * D2R), r * cl * std::sin(lon * D2R), r * std::sin(lat * D2R)};
}
inline V3 upv(double lat, double lon) { return ecef(lat, lon, -RE + 1.0); }   // unit radial
inline V3 eastv(double lon) { return {-std::sin(lon * D2R), std::cos(lon * D2R), 0.0}; }
inline V3 northv(double lat, double lon) {
    return {-std::sin(lat * D2R) * std::cos(lon * D2R), -std::sin(lat * D2R) * std::sin(lon * D2R), std::cos(lat * D2R)};
}

struct Geo {
    double tx_lat = 47.3480, tx_lon = 5.5151;      // GRAVES transmitter, Broye-les-Pesmes (France)
    double rx_lat = 52.6814, rx_lon = -1.8264;     // Lichfield Radio Observatory (approximate)
    double h = 100.0, rx_az = 133.0, rx_hlambda = 0.0, sigma = 2.0;
    int tx_model = 0;                              // 0 isotropic, 1 southern sector (GRAVES main beams)
    double lat0 = 41.0, lat1 = 57.0, lon0 = -10.0, lon1 = 16.0, step = 0.25;
    int nlat = 0, nlon = 0;
    std::vector<double> clat, clon, stat;          // cell centres and static weight
    std::vector<V3> up, bis;                       // unit up and unit bisector per cell
} G;

void rebuild() {
    G.nlat = (int)std::floor((G.lat1 - G.lat0) / G.step + 1e-9) + 1;
    G.nlon = (int)std::floor((G.lon1 - G.lon0) / G.step + 1e-9) + 1;
    size_t n = (size_t)G.nlat * G.nlon;
    G.clat.assign(n, 0); G.clon.assign(n, 0); G.stat.assign(n, 0); G.up.assign(n, {0, 0, 0}); G.bis.assign(n, {0, 0, 0});
    V3 T = ecef(G.tx_lat, G.tx_lon, 0.2), R = ecef(G.rx_lat, G.rx_lon, 0.1);
    V3 upT = upv(G.tx_lat, G.tx_lon), upR = upv(G.rx_lat, G.rx_lon);
    V3 eT = eastv(G.tx_lon), nT = northv(G.tx_lat, G.tx_lon), eR = eastv(G.rx_lon), nR = northv(G.rx_lat, G.rx_lon);
    double mx = 0;
    for (int i = 0; i < G.nlat; i++) for (int j = 0; j < G.nlon; j++) {
        size_t k = (size_t)i * G.nlon + j;
        double la = G.lat0 + i * G.step, lo = G.lon0 + j * G.step;
        G.clat[k] = la; G.clon[k] = lo;
        V3 P = ecef(la, lo, G.h), u = upv(la, lo);
        G.up[k] = u;
        V3 pt = sub(T, P), pr = sub(R, P);
        double rt = norm(pt), rr = norm(pr);
        V3 ut = scale(pt, 1 / rt), ur = scale(pr, 1 / rr);
        G.bis[k] = unit(add(ut, ur));
        // elevation of the cell from each station
        double et = dot(scale(ut, -1), upT), er = dot(scale(ur, -1), upR);
        if (et < std::sin(1.0 * D2R) || er < std::sin(1.0 * D2R)) { G.stat[k] = 0; continue; }
        // transmitter gain
        double gt = 1.0;
        if (G.tx_model == 1) {
            double az = std::atan2(dot(scale(ut, -1), eT), dot(scale(ut, -1), nT)) / D2R; if (az < 0) az += 360;
            double el = std::asin(std::min(1.0, et)) / D2R;
            gt = (az >= 90 && az <= 270 && el <= 45) ? 1.0 : 0.05;
        }
        // Moxon: cardioid in azimuth (about 20 dB front-to-back), cos^2 in elevation, optional ground lobes
        V3 d = scale(ur, -1);
        double az = std::atan2(dot(d, eR), dot(d, nR)) / D2R;
        double th = (az - G.rx_az) * D2R;
        double ga = 0.99 * std::pow(0.5 * (1 + std::cos(th)), 1.5) + 0.01;
        double ce = std::sqrt(std::max(0.0, 1 - er * er));
        double ge = ce * ce;
        if (G.rx_hlambda > 0) { double s = std::sin(2 * PI * G.rx_hlambda * er); ge *= 0.25 + 0.75 * s * s; }
        double w = std::sqrt(gt * ga * ge / (rt * rr * (rt + rr))) * std::cos(la * D2R);   // rate ~ power^0.5
        G.stat[k] = w; mx = std::max(mx, w);
    }
    if (mx > 0) for (auto &w : G.stat) w /= mx;
}

// radiant (ra, dec in degrees) -> Earth-fixed unit vector at Greenwich sidereal angle gmst (deg)
inline V3 radiant_vec(double ra, double dec, double gmst) {
    double lon = (ra - gmst) * D2R, cd = std::cos(dec * D2R);
    return {cd * std::cos(lon), cd * std::sin(lon), std::sin(dec * D2R)};
}

double solar_lon(double jd) {   // apparent ecliptic longitude of the Sun, degrees (about 0.01 deg)
    double n = jd - 2451545.0;
    double L = std::fmod(280.460 + 0.9856474 * n, 360.0), g = std::fmod(357.528 + 0.9856003 * n, 360.0) * D2R;
    double lam = L + 1.915 * std::sin(g) + 0.020 * std::sin(2 * g);
    lam = std::fmod(lam, 360.0); if (lam < 0) lam += 360; return lam;
}
double gmst(double jd) {
    double t = (jd - 2451545.0) / 36525.0;
    double g = 280.46061837 + 360.98564736629 * (jd - 2451545.0) + 0.000387933 * t * t;
    g = std::fmod(g, 360.0); if (g < 0) g += 360; return g;
}
void ecl2eq(double lam, double bet, double jd, double *ra, double *dec) {
    double eps = (23.439291 - 0.0130042 * (jd - 2451545.0) / 36525.0) * D2R;
    double l = lam * D2R, b = bet * D2R;
    double x = std::cos(b) * std::cos(l), y = std::cos(b) * std::sin(l) * std::cos(eps) - std::sin(b) * std::sin(eps),
           z = std::cos(b) * std::sin(l) * std::sin(eps) + std::sin(b) * std::cos(eps);
    *ra = std::atan2(y, x) / D2R; if (*ra < 0) *ra += 360; *dec = std::asin(z) / D2R;
}
inline double cell_resp(size_t k, V3 d, double inv2s2) {
    double el = dot(d, G.up[k]);
    if (el <= 0) return 0;
    double s = dot(d, G.bis[k]);
    return G.stat[k] * el * std::exp(-s * s * inv2s2);
}
}  // namespace

MC_API int mc_version() { return 10000; }   // 1.0.0

MC_API void mc_set_geometry(double tx_lat, double tx_lon, double rx_lat, double rx_lon, double h_km, double rx_az,
                            double rx_hlambda, int tx_model, double sigma_deg) {
    G.tx_lat = tx_lat; G.tx_lon = tx_lon; G.rx_lat = rx_lat; G.rx_lon = rx_lon; G.h = h_km; G.rx_az = rx_az;
    G.rx_hlambda = rx_hlambda; G.tx_model = tx_model; G.sigma = sigma_deg; rebuild();
}
MC_API void mc_set_grid(double lat0, double lat1, double lon0, double lon1, double step) {
    G.lat0 = lat0; G.lat1 = lat1; G.lon0 = lon0; G.lon1 = lon1; G.step = step; rebuild();
}
MC_API int mc_grid_size() { if (G.stat.empty()) rebuild(); return (int)G.stat.size(); }
MC_API void mc_grid_dims(int *nlat, int *nlon) { if (G.stat.empty()) rebuild(); *nlat = G.nlat; *nlon = G.nlon; }
MC_API void mc_grid_coords(double *lat, double *lon) {
    if (G.stat.empty()) rebuild();
    std::memcpy(lat, G.clat.data(), G.clat.size() * sizeof(double));
    std::memcpy(lon, G.clon.data(), G.clon.size() * sizeof(double));
}
MC_API void mc_static_weight(double *out) { if (G.stat.empty()) rebuild(); std::memcpy(out, G.stat.data(), G.stat.size() * sizeof(double)); }
MC_API double mc_solar_longitude(double jd) { return solar_lon(jd); }
MC_API double mc_gmst_deg(double jd) { return gmst(jd); }

// Radiant k is (a[k], b[k]): RA/Dec in degrees if helio[k] == 0, else (ecliptic longitude minus the Sun's, latitude).
static void radiant_eq(double a, double b, int helio, double jd, double *ra, double *dec) {
    if (helio) ecl2eq(std::fmod(a + solar_lon(jd) + 720.0, 360.0), b, jd, ra, dec);
    else { *ra = a; *dec = b; }
}

// Map of specular response for one time: out[cell] = sum_k w[k] * response of radiant k.
MC_API void mc_specular_map(double jd, const double *a, const double *b, const int *helio, const double *w, int nrad,
                            double *out) {
    if (G.stat.empty()) rebuild();
    double gm = gmst(jd), inv = 1.0 / (2 * std::pow(std::sin(G.sigma * D2R), 2));
    size_t n = G.stat.size();
    std::fill(out, out + n, 0.0);
    for (int r = 0; r < nrad; r++) {
        double ra, dec; radiant_eq(a[r], b[r], helio[r], jd, &ra, &dec);
        V3 d = radiant_vec(ra, dec, gm);
        for (size_t k = 0; k < n; k++) if (G.stat[k] > 0) out[k] += w[r] * cell_resp(k, d, inv);
    }
}

// Total response per time and per group: out[t*ngroup + g] = sum over radiants k of group g of w[k] * sum over cells.
MC_API void mc_response_series(const double *jd, int nt, const double *a, const double *b, const int *helio,
                               const double *w, const int *group, int nrad, int ngroup, double *out, int nthreads) {
    if (G.stat.empty()) rebuild();
    std::vector<size_t> live;
    for (size_t k = 0; k < G.stat.size(); k++) if (G.stat[k] > 0) live.push_back(k);
    double inv = 1.0 / (2 * std::pow(std::sin(G.sigma * D2R), 2));
    if (nthreads <= 0) nthreads = (int)std::max(1u, std::thread::hardware_concurrency());
    auto work = [&](int t0, int t1) {
        for (int t = t0; t < t1; t++) {
            double gm = gmst(jd[t]);
            for (int g = 0; g < ngroup; g++) out[(size_t)t * ngroup + g] = 0;
            for (int r = 0; r < nrad; r++) {
                double ra, dec; radiant_eq(a[r], b[r], helio[r], jd[t], &ra, &dec);
                V3 d = radiant_vec(ra, dec, gm);
                double s = 0;
                for (size_t k : live) s += cell_resp(k, d, inv);
                out[(size_t)t * ngroup + group[r]] += w[r] * s;
            }
        }
    };
    std::vector<std::thread> th;
    int per = (nt + nthreads - 1) / nthreads;
    for (int i = 0; i < nthreads; i++) { int t0 = i * per, t1 = std::min(nt, t0 + per); if (t0 < t1) th.emplace_back(work, t0, t1); }
    for (auto &x : th) x.join();
}

// Hourly statistics of the logged events. hidx[i] in [0, nh) is the hour of event i (or -1 to skip).
static double quant(std::vector<double> &v, double q) {
    if (v.empty()) return 0;
    std::sort(v.begin(), v.end());
    double p = q * (v.size() - 1); size_t i = (size_t)p; double f = p - i;
    return i + 1 < v.size() ? v[i] * (1 - f) + v[i + 1] * f : v[i];
}
MC_API void mc_hour_stats(const int *hidx, const double *snr, const double *f, const double *dur, int n, int nh,
                          double *count, double *med_snr, double *f_iqr, double *mean_dur) {
    std::vector<std::vector<int>> by(nh);
    for (int i = 0; i < n; i++) if (hidx[i] >= 0 && hidx[i] < nh) by[hidx[i]].push_back(i);
    for (int h = 0; h < nh; h++) {
        auto &ix = by[h]; count[h] = (double)ix.size();
        std::vector<double> s, q; double sd = 0;
        for (int i : ix) { s.push_back(snr[i]); q.push_back(f[i]); sd += dur[i]; }
        med_snr[h] = quant(s, 0.5);
        f_iqr[h] = q.size() > 1 ? quant(q, 0.75) - quant(q, 0.25) : 0;
        mean_dur[h] = ix.empty() ? 0 : sd / ix.size();
    }
}

// Forward pass of a fully connected network: sizes[0..nlayers] (inputs, hidden..., outputs); params holds, per layer,
// the weight matrix (out x in, row-major) then the bias. act: 0 tanh, 1 ReLU, 2 SiLU on hidden layers; output linear.
MC_API void mc_mlp_forward(const double *x, int nrows, const int *sizes, int nlayers, const double *params, int act,
                           double *out) {
    int maxw = 0; for (int l = 0; l <= nlayers; l++) maxw = std::max(maxw, sizes[l]);
    std::vector<double> a(maxw), z(maxw);
    for (int r = 0; r < nrows; r++) {
        for (int i = 0; i < sizes[0]; i++) a[i] = x[(size_t)r * sizes[0] + i];
        const double *p = params;
        for (int l = 0; l < nlayers; l++) {
            int ni = sizes[l], no = sizes[l + 1];
            const double *W = p, *B = p + (size_t)no * ni;
            for (int o = 0; o < no; o++) {
                double s = B[o]; for (int i = 0; i < ni; i++) s += W[(size_t)o * ni + i] * a[i];
                if (l < nlayers - 1) s = act == 0 ? std::tanh(s) : act == 1 ? std::max(0.0, s) : s / (1 + std::exp(-s));
                z[o] = s;
            }
            p = B + no;
            for (int o = 0; o < no; o++) a[o] = z[o];
        }
        for (int o = 0; o < sizes[nlayers]; o++) out[(size_t)r * sizes[nlayers] + o] = a[o];
    }
}
