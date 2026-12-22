"""Where on the nj3r mesh does the water level jitter, and what do those faces share?

usage: python face_jitter.py <run_or_gate_dir> <outdir> [<from_hour> <to_hour>]   (default: the whole map file)

Reads sfincs_map.nc (zs every dtmapout), sfincs.nc (quadtree), sfincs_subgrid.nc, the source and
weir files. Per face: J = std over time of the 2nd difference of zs at 600 s spacing (the same
statistic as the gauge note: 10-min 2nd-diff std), only on faces wet at every map time. Then the
noisy-face rate (J > 0.05 m) by: level, a level jump to a neighbour, the face's wet-area fraction
at its mean level (a "sliver" of channel), the bed contrast to its deepest neighbour, distance to
a river source / weir / forced boundary. Noisy faces are grouped into connected clusters.
Read-only on the run; writes into <outdir>.
"""

import sys
from pathlib import Path

import numpy as np
import xarray as xr
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

rd, out = Path(sys.argv[1]), Path(sys.argv[2])
out.mkdir(parents=True, exist_ok=True)
THR = 0.05

q = xr.open_dataset(rd / "sfincs.nc")
s = xr.open_dataset(rd / "sfincs_subgrid.nc")
mp = xr.open_dataset(rd / "sfincs_map.nc")
fx, fy = q.mesh2d_face_x.values, q.mesh2d_face_y.values
lev = q.level.values.astype(int)
msk = q.mask.values.astype(int)
ff = q.mesh2d_face_faces.values
nf = lev.size
size = float(q.attrs["dx"]) / 2.0 ** (lev - lev.min())
zmin, zmax, vol = s.z_zmin.values, s.z_zmax.values, s.z_volmax.values
zl = s.z_level.values  # (np, levels): equal-volume levels, zl[:,0]=zmin, zl[:,-1]=zmax

t = mp.time.values
dtm = float((t[1] - t[0]) / np.timedelta64(1, "s"))
step = max(1, int(round(600 / dtm)))
zs = mp.zs.values.astype(np.float32)  # (time, face)
if len(sys.argv) > 4:  # one window only (2026-12-22): hours 0-3 of a cold start are river spin-up
    h = (t - t[0]) / np.timedelta64(1, "h")
    zs = zs[(h >= float(sys.argv[3])) & (h <= float(sys.argv[4]))]
    print(f"window: hours {sys.argv[3]}-{sys.argv[4]} after the start")
print(f"map: {zs.shape[0]} times every {dtm:.0f} s; J at {step * dtm:.0f} s spacing")
sub = zs[::step]
wet = np.all(np.isfinite(zs), axis=0) & (np.nanmin(zs, axis=0) > zmin + 0.05)
J = np.full(nf, np.nan, np.float32)
J[wet] = np.std(np.diff(sub[:, wet], 2, axis=0), axis=0)
J1 = np.full(nf, np.nan, np.float32)  # at the map's own spacing
J1[wet] = np.std(np.diff(zs[:, wet], 2, axis=0), axis=0)
zsm = np.nanmean(zs, axis=0)
noisy = wet & (J > THR)
print(f"wet faces {wet.sum():,}; noisy (J>{THR}) {noisy.sum():,} ({100 * noisy.mean() / wet.mean():.3f} % of wet)")

# --- neighbours
nbr = np.where(np.isfinite(ff), ff, -1).astype(np.int64)
valid = nbr >= 0
nbl = np.where(valid, lev[np.clip(nbr, 0, None)], -99)
coarser = np.any(valid & (nbl < lev[:, None]), axis=1)
finer = np.any(valid & (nbl > lev[:, None]), axis=1)
jump = coarser | finer
nbzmin = np.where(valid, zmin[np.clip(nbr, 0, None)], np.inf).min(axis=1)
contrast = zmin - nbzmin  # >0: a neighbour is deeper than this face's lowest pixel

# --- wet-area fraction at the face's mean water level, from the equal-volume levels
nlev = zl.shape[1]
dv = vol / (nlev - 1)
k = np.clip((zl < zsm[:, None]).sum(axis=1) - 1, 0, nlev - 2)
dz = zl[np.arange(nf), k + 1] - zl[np.arange(nf), k]
with np.errstate(divide="ignore", invalid="ignore"):
    wfrac = np.where(zsm >= zmax, 1.0, np.clip(dv / (dz * size**2), 0, 1))
wfrac = np.where(np.isfinite(wfrac), wfrac, 1.0)
depth = zsm - zmin


# --- distances
def dist_to(px, py):
    if len(px) == 0:
        return np.full(nf, np.inf)
    return cKDTree(np.c_[px, py]).query(np.c_[fx, fy])[0]


src = xr.open_dataset(rd / "sfincs_netsrcdisfile.nc")
dsrc = dist_to(src.x.values, src.y.values)
wx, wy = [], []
if (rd / "sfincs.weir").exists():
    for line in open(rd / "sfincs.weir"):
        p = line.split()
        if len(p) >= 2:
            try:
                a, b = float(p[0]), float(p[1])
            except ValueError:
                continue
            if abs(a) > 1e4:
                wx.append(a)
                wy.append(b)
dweir = dist_to(np.array(wx), np.array(wy))
dbnd = dist_to(fx[msk == 2], fy[msk == 2])
djump = dist_to(fx[jump & (msk > 0)], fy[jump & (msk > 0)])


def rate_table(name, cats, labels):
    print(f"\n-- noisy rate by {name}")
    print(f"   {'class':28s} {'wet faces':>11s} {'noisy':>8s} {'rate %':>8s} {'share of noisy %':>17s}")
    for c, lab in zip(cats, labels):
        w = wet & c
        n = noisy & c
        r = 100 * n.sum() / max(w.sum(), 1)
        print(f"   {lab:28s} {w.sum():11,d} {n.sum():8,d} {r:8.3f} {100 * n.sum() / max(noisy.sum(), 1):17.1f}")


rate_table("level (cell size)", [lev == lv for lv in range(lev.min(), lev.max() + 1)],
           [f"L{lv} {float(q.attrs['dx']) / 2 ** (lv - lev.min()):.1f} m" for lv in range(lev.min(), lev.max() + 1)])
rate_table("level jump to a neighbour", [~jump, coarser & ~finer, finer & ~coarser, coarser & finer],
           ["no jump", "has a coarser nbr", "has a finer nbr", "both"])
rate_table("distance to a level jump", [djump == 0, (djump > 0) & (djump <= 100), (djump > 100) & (djump <= 500), djump > 500],
           ["on a jump face", "0-100 m", "100-500 m", "> 500 m"])
rate_table("wet-area fraction at mean level", [wfrac < 0.1, (wfrac >= 0.1) & (wfrac < 0.3), (wfrac >= 0.3) & (wfrac < 0.7), (wfrac >= 0.7) & (wfrac < 0.999), wfrac >= 0.999],
           ["< 0.1 (sliver)", "0.1-0.3", "0.3-0.7", "0.7-1", "fully wet"])
rate_table("bed contrast to deepest nbr (zmin - nbr zmin)", [contrast < 1, (contrast >= 1) & (contrast < 3), (contrast >= 3) & (contrast < 6), contrast >= 6],
           ["< 1 m", "1-3 m", "3-6 m", ">= 6 m"])
rate_table("mean depth (zs - zmin)", [depth < 1, (depth >= 1) & (depth < 3), (depth >= 3) & (depth < 8), depth >= 8],
           ["< 1 m", "1-3 m", "3-8 m", ">= 8 m"])
rate_table("distance to a river source", [dsrc < 500, (dsrc >= 500) & (dsrc < 2000), dsrc >= 2000], ["< 500 m", "0.5-2 km", ">= 2 km"])
rate_table("distance to a weir vertex", [dweir < 200, (dweir >= 200) & (dweir < 1000), dweir >= 1000], ["< 200 m", "0.2-1 km", ">= 1 km"])
rate_table("distance to the forced boundary", [dbnd < 1000, (dbnd >= 1000) & (dbnd < 5000), dbnd >= 5000], ["< 1 km", "1-5 km", ">= 5 km"])
sl = wfrac < 0.3
hc = contrast >= 3
rate_table("sliver x contrast x jump", [sl & hc & jump, sl & hc & ~jump, sl & ~hc, ~sl & hc, ~sl & ~hc],
           ["sliver+contrast+jump", "sliver+contrast, no jump", "sliver, low contrast", "not sliver, contrast", "neither"])

# --- clusters of noisy faces
idx = np.flatnonzero(noisy)
pos = -np.ones(nf, np.int64)
pos[idx] = np.arange(idx.size)
rows, cols = [], []
for j in range(nbr.shape[1]):
    nb = nbr[idx, j]
    ok = nb >= 0
    ok[ok] &= noisy[nb[ok]]
    rows.append(pos[idx[ok]])
    cols.append(pos[nb[ok]])
rows, cols = np.concatenate(rows), np.concatenate(cols)
G = coo_matrix((np.ones(rows.size), (rows, cols)), shape=(idx.size, idx.size))
ncl, lab = connected_components(G, directed=False)
from pyproj import Transformer  # noqa: E402

tr = Transformer.from_crs(32618, 4326, always_xy=True)
cl = []
for c in range(ncl):
    m = idx[lab == c]
    lon, lat = tr.transform(fx[m].mean(), fy[m].mean())
    cl.append((J[m].max(), m.size, lon, lat, sorted(set(lev[m])), np.median(wfrac[m]), np.median(contrast[m]),
               bool(jump[m].any()), dsrc[m].min(), np.median(depth[m])))
cl.sort(key=lambda r: -r[0] * np.sqrt(r[1]))
print(f"\n-- {ncl} clusters of noisy faces; top 40 by max J x sqrt(size)")
print(f"   {'maxJ':>6s} {'n':>5s} {'lon':>9s} {'lat':>8s} {'levels':12s} {'wfrac':>6s} {'contr':>6s} jump {'dsrc':>7s} {'depth':>6s}")
for r in cl[:40]:
    print(f"   {r[0]:6.3f} {r[1]:5d} {r[2]:9.4f} {r[3]:8.4f} {str(r[4]):12s} {r[5]:6.2f} {r[6]:6.2f} {str(r[7])[0]:4s} {r[8]:7.0f} {r[9]:6.2f}")
sizes = np.bincount(lab)
print(f"   cluster sizes: 1 face {np.sum(sizes == 1)}, 2-5 {np.sum((sizes >= 2) & (sizes <= 5))}, 6-50 {np.sum((sizes > 5) & (sizes <= 50))}, > 50 {np.sum(sizes > 50)}")

np.savez_compressed(out / "face_jitter.npz", J=J, J1=J1, wet=wet, lev=lev, jump=jump, wfrac=wfrac.astype(np.float32),
                    contrast=contrast.astype(np.float32), depth=depth.astype(np.float32), dsrc=dsrc.astype(np.float32),
                    dweir=dweir.astype(np.float32), dbnd=dbnd.astype(np.float32), fx=fx, fy=fy)
lon, lat = tr.transform(fx[idx], fy[idx])
np.savetxt(out / "noisy_faces.csv", np.c_[idx, lon, lat, J[idx], lev[idx], wfrac[idx], contrast[idx], depth[idx], dsrc[idx]],
           delimiter=",", fmt=["%d", "%.5f", "%.5f", "%.4f", "%d", "%.3f", "%.2f", "%.2f", "%.0f"],
           header="face,lon,lat,J_m,level,wet_frac,contrast_m,depth_m,dist_src_m", comments="")

# --- figures
import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

lon_all, lat_all = tr.transform(fx[::50], fy[::50])
fig, ax = plt.subplots(figsize=(9, 11))
ax.scatter(lon_all, lat_all, s=0.05, c="0.85", rasterized=True)
o = np.argsort(J[idx])
sc = ax.scatter(lon[o], lat[o], s=4, c=J[idx][o], cmap="viridis", vmin=THR, vmax=0.3)
plt.colorbar(sc, label="J: std of 10-min 2nd difference of zs [m]")
ax.set_title(f"nj3r noisy faces (J > {THR} m), {noisy.sum():,} of {wet.sum():,} always-wet")
ax.set_aspect(1 / np.cos(np.deg2rad(40)))
fig.savefig(out / "noisy_faces_map.png", dpi=130, bbox_inches="tight")
print(f"\nwrote {out}/noisy_faces_map.png, noisy_faces.csv, face_jitter.npz")
