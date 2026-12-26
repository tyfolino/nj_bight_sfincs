"""Long (IG) waves hour by hour at the Monmouth part of the wavemaker line and at the wave boundary's own edge: what changes at hour 48?"""
import sys, numpy as np, netCDF4 as nc, pyproj
from scipy.spatial import cKDTree
name, p, h0, h1 = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4]); d = nc.Dataset(p + "/sfincs_map.nc"); d.set_auto_mask(False); g = d["mesh2d_face_nodes"]; a, b = g[:, 0] - 1, g[:, 2] - 1
X, Y = d["mesh2d_node_x"][:], d["mesh2d_node_y"][:]; x, y = (X[a] + X[b]) / 2, (Y[a] + Y[b]) / 2; sw = d["snapwavemsk"][:]
W = np.array([v for v in (l.split() for l in open(p + "/sfincs.wvm")) if len(v) == 2 and v[0].replace(".", "").isdigit()], "f8"); W = W[(W[:, 1] > 4428000) & (W[:, 1] < 4483000)]
ia = np.where(sw == 1)[0]; q, j = cKDTree(np.c_[x[ia], y[ia]]).query(W); L = ia[j][q < 60]
E = np.where((sw == 2) & (y > 4428000) & (y < 4483000))[0]                                   # wave-boundary faces off Monmouth
rings = {f"{k} km off": ia[cKDTree(W).query(np.c_[x[ia], y[ia]])[0].__sub__(k * 1000).__abs__() < 60] for k in (1, 3, 8, 15)}; rings = {k: v[x[v] > np.interp(y[v], *(W[np.argsort(W[:, 1])].T[::-1]))] for k, v in rings.items()}
u = d["time"].units.split("since ")[1].strip().replace(" ", "T")[:19]; hr = (d["time"][:].astype("f8") + (np.datetime64(u) - np.datetime64("2012-10-28T00:00:00")) / np.timedelta64(1, "s")) / 3600
print(name, "line cells", len(L), "boundary cells", len(E)); m = lambda v, w: np.median(v[w][abs(v[w]) < 1e3]) if len(w) else np.nan
for h in range(h0, h1 + 1):
    i = int(np.argmin(abs(hr - h))); f = {v: d[v][i, :].astype("f8") for v in ("hm0", "hm0ig", "tp", "tpig", "snapwavedepth", "wavdir", "beta")}
    print(f"{name} h{h} LINE hm0 {m(f['hm0'], L):.2f} ig {m(f['hm0ig'], L):.2f} tp {m(f['tp'], L):.1f} tpig {m(f['tpig'], L):.0f} depth {m(f['snapwavedepth'], L):.2f} dir {m(f['wavdir'], L):.0f} | EDGE hm0 {m(f['hm0'], E):.2f} ig {m(f['hm0ig'], E):.2f} tp {m(f['tp'], E):.1f} tpig {m(f['tpig'], E):.0f} | " + ", ".join(f"{k}: {m(f['hm0'], v):.1f}/{m(f['hm0ig'], v):.2f}/{m(f['tp'], v):.1f}s" for k, v in rings.items()), flush=True)
