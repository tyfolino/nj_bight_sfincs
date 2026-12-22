"""Does the 100 m waterfront buffer change the tide up the Delaware? base vs b100 6 h cuts of the mesh test (60 s gauges), hours 2-6; and the
Sandy crest profile up the river, 3.0 vs 2.x waves off, from zsmax on channel faces (bed < -5 m), median per 5 km."""
import nj_sfincs  # noqa: F401
import glob
import netCDF4 as nc
import numpy as np
from scipy.spatial import cKDTree
G = ["noaa_ship_john", "noaa_reedy", "noaa_marcus", "noaa_philadelphia", "noaa_burlington", "noaa_newbold"]
S = "/scratch/tpj8/engine_gate/mesh_buffer_2026-12-22/"
D = {}
for b in ("base", "b100"):
    h = nc.Dataset(S + b + "/sfincs_his.nc")
    n = ["".join(c.decode() for c in np.ma.filled(r, b" ")).strip() for r in h["station_name"][:]]
    t = np.asarray(h["time"][:]) / 3600
    zs = np.ma.filled(h["point_zs"][:].astype(float), np.nan)
    D[b] = {g: (t, zs[:, [j for j, q in enumerate(n) if q.startswith(g)][0]]) for g in G}
print("gauge            mean(b100-base)  max-level base/b100   rms diff, 20 min running means, hours 2-6 [m]")
for g in G:
    t, a = D["base"][g]; b = D["b100"][g][1][: len(a)]
    k = max(1, round(1 / 3 / np.median(np.diff(t)))); f = lambda z: np.convolve(z, np.ones(k) / k, "same")  # noqa: E731,E702
    w = (t > 2) & (t < 5.8); a, b = f(a)[w], f(b)[w]
    print(f"{g:20s} {np.nanmean(b - a):+.3f}   {np.nanmax(a):.3f} / {np.nanmax(b):.3f}   {np.sqrt(np.nanmean((b - a) ** 2)):.3f}")
E = "experiments/"
R = {"3.0": E + "nj3r_bed2012c/p4-nowaves+river-iv+struct-registry2012",
     "2.x": [p for p in glob.glob(E + "nj2w_bed2012_final/p4-nowaves*") if "era5" not in p][0]}
P = np.array([(452000, 4386500), (462000, 4400500), (469000, 4407000), (480000, 4413500), (486500, 4416000), (490000, 4424000), (497000, 4429500),
              (505000, 4431500), (515500, 4436500), (521500, 4442500), (518700, 4450500)], float)
d = np.r_[0, np.cumsum(np.hypot(*np.diff(P, axis=0).T))]; q = np.arange(0, d[-1], 250)
C = cKDTree(np.c_[np.interp(q, d, P[:, 0]), np.interp(q, d, P[:, 1])])
out = {}
for k, p in R.items():
    g = nc.Dataset(p + "/sfincs.nc"); s = nc.Dataset(p + "/sfincs_subgrid.nc"); m = nc.Dataset(p + "/sfincs_map.nc")
    x, y = np.asarray(g["mesh2d_face_x"][:]), np.asarray(g["mesh2d_face_y"][:])
    i = np.where((x > 448000) & (x < 524000) & (y > 4384000) & (y < 4453000))[0]
    i = i[np.asarray(s["z_zmin"][:])[i] < -5]
    r, j = C.query(np.c_[x[i], y[i]]); i, km = i[r < 3000], (q[j] / 1e3)[r < 3000]
    pk = np.full(len(i), np.nan)
    for b in range(m["zsmax"].shape[0]):
        z = np.ma.filled(m["zsmax"][b].astype(float), np.nan)[i]; z[np.abs(z) > 50] = np.nan
        pk = np.fmax(pk, z)
    out[k] = {lo: (np.nanmedian(pk[(km >= lo) & (km < lo + 5)]), ((km >= lo) & (km < lo + 5)).sum()) for lo in range(0, 105, 5)}
gk = {g: None for g in G}
print("\nkm up from below Delaware City | 3.0 peak | 2.x peak | diff [m]")
for lo in out["3.0"]:
    a, b = out["3.0"][lo], out["2.x"][lo]
    print(f"{lo:4d}-{lo + 5:<4d} {a[0]:.2f}  {b[0]:.2f}  {a[0] - b[0]:+.2f}   (faces {a[1]}, {b[1]})")
