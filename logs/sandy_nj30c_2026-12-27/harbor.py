"""Why the harbor peaks fall 3-5 cm: forced peak old / new along the ocean line's north end, and the peak-level change (nj30c - nj30b) from there inward."""
import sys, numpy as np, netCDF4, xarray as xr
from scipy.spatial import cKDTree
from pyproj import Transformer
T = Transformer.from_crs(4326, 32618, always_xy=True); I = Transformer.from_crs(32618, 4326, always_xy=True)
B, C = ("/scratch/tpj8/sandy_nj30%s_2026-12-27/p4-nowaves+river-iv+struct-registry2012-fairmount" % k for k in "bc")
sys.path.insert(0, "logs/mesh_buffer_2026-12-22"); from faces import Faces
F = Faces(C + "/sfincs.nc"); x, y = np.asarray(F.x, float), np.asarray(F.y, float); mk = np.asarray(netCDF4.Dataset(C + "/sfincs.nc")["mask"][:]).ravel().astype(int); f = np.flatnonzero(mk == 2); P = np.c_[x[f], y[f]]
def forced(R):
    o = xr.open_dataset(R + "/sfincs_netbndbzsbzifile.nc", decode_times=False); z = o["zs"].values; z = z if z.shape[0] == o["time"].size else z.T; k = (o["time"].values >= 0) & (o["time"].values <= 72 * 60)
    dd, j = cKDTree(np.c_[o["x"], o["y"]]).query(P, k=2); w = dd[:, 1] / np.maximum(dd.sum(1), 1e-9); return (z[:, j[:, 0]] * w + z[:, j[:, 1]] * (1 - w))[k]
a, b = forced(B), forced(C); lo, la = I.transform(*P.T)
print("forced cells north of 40.20: lat bin, n, lon, peak old, new, change; mean-over-time change")
for q in np.arange(40.20, 40.95, 0.02):
    m = (la >= q) & (la < q + .02)
    if m.any(): print(f"  {q:.2f} n {m.sum():4d} lon {lo[m].min():.3f}..{lo[m].max():.3f}  {a[:, m].max(0).mean():.3f} {b[:, m].max(0).mean():.3f} {(b[:, m].max(0) - a[:, m].max(0)).mean():+.3f}   {(b - a)[:, m].mean():+.4f}")
def peak(R):
    v = netCDF4.Dataset(R + "/sfincs_map.nc")["zs"]; return np.nanmax([np.ma.filled(v[n], np.nan).ravel() for n in range(40, 56)], 0)
D = peak(C) - peak(B); tr = cKDTree(np.c_[x, y])
print("peak level change nj30c - nj30b (hourly output), median of cells within 700 m")
for n, p in {"line mid mouth": (-73.93, 40.515), "Sandy Hook N": (-73.95, 40.51), "off Rockaway": (-73.92, 40.54), "Lower Bay": (-74.05, 40.53), "Raritan Bay": (-74.18, 40.48), "Narrows": (-74.045, 40.61), "Battery": (-74.02, 40.695), "Rockaway inlet": (-73.93, 40.57), "ocean 40.40": (-73.95, 40.40), "ocean 40.10": (-74.00, 40.10), "ocean 39.70": (-74.05, 39.70), "ocean 39.30": (-74.36, 39.30), "Cape May ocean": (-74.85, 38.92)}.items():
    i = np.asarray(tr.query_ball_point(T.transform(*p), 700)); i = i[mk[i] > 0] if i.size else i; print(f"  {n:16s} {np.nanmedian(D[i]):+.3f} (n {i.size})" if i.size else f"  {n:16s} no active cell")
