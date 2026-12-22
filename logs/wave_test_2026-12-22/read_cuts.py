"""Compare the wave-test cuts (same mesh, same start, one setting apart). Hours count from 10-28 00:00.
See README.md for what each number is for.

    python read_cuts.py [--hours 44-51] NAME=DIR NAME=DIR ...      (the first is the reference)"""

import re
import sys

import netCDF4 as nc
import numpy as np
import pyproj
from scipy.spatial import cKDTree

args = sys.argv[1:]
H0, H1 = 36, 54
if args[0] == "--hours":
    H0, H1 = map(int, args[1].split("-"))
    args = args[2:]
R = dict(a.split("=", 1) for a in args)
T0 = np.datetime64("2012-10-28T00:00")
MARKS = {  # x, y in EPSG:32618, from logs/waves_diag_2026-12-22/per_mark4.csv
    6121: (585722.259, 4456769.662),
    6122: (584326.809, 4453977.858),
    6123: (585102.709, 4453500.116),
    6124: (583978.367, 4452053.038),
}


def hours(d):
    t = nc.num2date(
        d["time"][:],
        d["time"].units,
        only_use_cftime_datetimes=False,
        only_use_python_datetimes=True,
    )
    return np.array(
        [(np.datetime64(x) - T0) / np.timedelta64(1, "ms") / 3.6e6 for x in t]
    )


def field(d, v, i):
    a = np.asarray(d[v][i, :])
    return np.where((a < -9000) | ~np.isfinite(a), np.nan, a)


D = {k: nc.Dataset(p + "/sfincs_map.nc") for k, p in R.items()}
for d in D.values():
    d.set_auto_mask(False)
d0 = next(iter(D.values()))
fn = np.asarray(d0["mesh2d_face_nodes"][:]) - 1
nx, ny = np.asarray(d0["mesh2d_node_x"][:]), np.asarray(d0["mesh2d_node_y"][:])
x, y = nx[fn].mean(1), ny[fn].mean(1)
for k, d in D.items():
    assert d["zs"].shape[1] == len(x), f"{k}: another mesh"
sw = np.asarray(d0["snapwavemsk"][:])
tr = pyproj.Transformer.from_crs(32618, 4326, always_xy=True)
lon, lat = tr.transform(x, y)
dela = (lon > -75.6) & (lon < -74.85) & (lat > 38.7) & (lat < 39.5)

W = []  # the wavemaker line's vertices
for ln in open(next(iter(R.values())) + "/sfincs.wvm"):
    try:
        a, b = map(float, ln.split())
    except ValueError:
        continue
    if a > 1e5:
        W.append((a, b))
ia = np.where(sw == 1)[0]
dist, j = cKDTree(np.c_[x[ia], y[ia]]).query(np.array(W))
line = ia[j][dist < 60]
mon = line[(lat[line] > 40.0) & (lat[line] < 40.5)]

print("## 1. wave calls: hour | last logged iteration, C = converged, %ok, error")
IT = re.compile(r"^\s*iteration\s+(\d+)\s+error =\s+(\S+)\s+%ok =\s+([\d.]+)")
CALL = re.compile(r"Computing SnapWave at t =\s+([\d.]+) s")
calls = {}
for k, p in R.items():
    cur, conv, calls[k] = None, False, {}
    for ln in open(p + "/sfincs.log", errors="replace"):
        if m := IT.match(ln):
            cur = (int(m[1]), m[2], float(m[3]))
        elif "converged at iteration" in ln:
            conv = True
        elif m := CALL.search(ln):
            calls[k][round(float(m[1]) / 3600)] = (cur, conv)
            cur, conv = None, False
for k in R:
    c = [v for h, v in calls[k].items() if H0 <= h <= H1]
    print(f"   {k:10s} calls {len(c)}, at the cap {sum(not v[1] for v in c)}")
for h in range(H0, H1 + 1):
    row = []
    for k in R:
        c, conv = calls[k].get(h, (None, False))
        row.append(
            f"{c[0]:4d} {'C' if conv else '-'} {c[2]:6.2f} {c[1]:>9s}" if c else " " * 23
        )
    print(f"   {h:3d} | " + " | ".join(row))

print(
    "\n## 2. waves by hour: max hm0 (m) | faces hm0 > 11 m (above any boundary wave),"
    " Delaware mouth + elsewhere\n#   | faces hm0 > 1 m steeper than 0.14 | max wave"
    " force | IG height at the wavemaker line, median, all / Monmouth (m)"
)
tot = {k: np.zeros(3, int) for k in R}
for k, d in D.items():
    hh = hours(d)
    for h in range(H0, H1 + 1):
        i = int(np.argmin(abs(hh - h)))
        if abs(hh[i] - h) > 0.02:
            continue
        hm, tp, ig = (field(d, v, i) for v in ("hm0", "tp", "hm0ig"))
        fw = np.hypot(field(d, "fwx", i), field(d, "fwy", i))
        big = hm > 11
        steep = (hm > 1) & (hm / (1.56 * np.maximum(tp, 0.1) ** 2) > 0.14)
        n = np.array([(big & dela).sum(), (big & ~dela).sum(), steep.sum()])
        tot[k] += n
        print(
            f"   {k:10s} h{h:3d} | {np.nanmax(hm):6.2f} | {n[0]:6d} + {n[1]:5d}"
            f" | {n[2]:6d} | {np.nanmax(fw):9.3g}"
            f" | {np.nanmedian(ig[line]):.2f} / {np.nanmedian(ig[mon]):.2f}"
        )
for k, t in tot.items():
    print(
        f"   {k:10s} face-hours > 11 m: Delaware mouth {t[0]}, elsewhere {t[1]};"
        f" steep {t[2]}"
    )

print("\n## 3. gauges: peak | lowest from hour 46 | largest 10-min change (m)")
S = {}
for k, p in R.items():
    d = nc.Dataset(p + "/sfincs_his.nc")
    nm = [
        b"".join(s).decode().strip() for s in np.ma.filled(d["station_name"][:], b"")
    ]
    hh, z = hours(d), np.ma.filled(d["point_zs"][:].astype(float), np.nan)
    z[z < -90] = np.nan
    g = np.arange(H0 * 6, H1 * 6 + 1) / 6
    g = g[(g >= hh.min() - 0.01) & (g <= hh.max() + 0.01)]
    S[k] = (nm, g, z[[int(np.argmin(abs(hh - t))) for t in g], :])
for n in (
    "noaa_cape_may",
    "noaa_brandywine_shoal",
    "noaa_lewes",
    "sandy_hook",
    "noaa_battery",
):
    for k, (nm, g, z) in S.items():
        s = z[:, nm.index(n)]
        print(
            f"   {n:22s} {k:10s} {np.nanmax(s):6.2f} | {np.nanmin(s[g >= 46]):6.2f}"
            f" | {np.nanmax(abs(np.diff(s))):5.2f}"
        )
ref = next(iter(R))
for k in R:
    if k == ref:
        continue
    nm, g, z = S[k]
    dp = np.nanmax(z, 0) - np.nanmax(S[ref][2], 0)
    o = np.argsort(-abs(np.nan_to_num(dp)))[:5]
    print(
        f"   peak {k} - {ref}, {len(nm)} points: median |d| {np.nanmedian(abs(dp)):.3f};"
        " largest " + ", ".join(f"{nm[q]} {dp[q]:+.2f}" for q in o)
    )

print(
    "\n## 4. highest level on any face within 50 m of the four Monmouth marks (m)"
    " (faces, NOT the published median-50 m estimator)"
)
zmax = {}
for k, d in D.items():
    # only the blocks inside the window: a 72 h run stores earlier ones too
    zmax[k] = np.nanmax(
        [field(d, "zsmax", i) for i in range(d["zsmax"].shape[0])], axis=0
    )
for m, (mx, my) in MARKS.items():
    r = np.hypot(x - mx, y - my)
    f = np.where(r <= 50)[0]
    f = f if len(f) else np.array([int(np.argmin(r))])
    out = []
    for k in R:
        z = zmax[k][f]
        out.append(f"{k} {np.nanmax(z):.2f}" if np.isfinite(z).any() else f"{k} dry")
    print(f"   {m}: {len(f)} faces | " + " | ".join(out))
