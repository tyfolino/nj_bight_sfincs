"""Which face each obs point sits in, its level, its neighbours' levels and its subgrid bed,
beside the 10-min 2nd-difference jitter of point_zs. Read-only.
usage: python obs_faces.py <rundir>"""
import sys, numpy as np, xarray as xr
from scipy.spatial import cKDTree
rd = sys.argv[1]
q = xr.open_dataset(f"{rd}/sfincs.nc")
s = xr.open_dataset(f"{rd}/sfincs_subgrid.nc")
h = xr.open_dataset(f"{rd}/sfincs_his.nc")
fx, fy = q.mesh2d_face_x.values, q.mesh2d_face_y.values
lev = q.level.values.astype(int)
msk = q.mask.values
ff = q.mesh2d_face_faces.values
dx0 = float(q.attrs["dx"]); rot = np.deg2rad(float(q.attrs["rotation"]))
c, sn = np.cos(rot), np.sin(rot)
size = dx0 / 2.0 ** (lev - lev.min())
zmin, zmax, vol = s.z_zmin.values, s.z_zmax.values, s.z_volmax.values
tree = cKDTree(np.c_[fx, fy])
zs = h.point_zs.values; dd = np.diff(zs, 2, axis=0); jit = np.nanstd(dd, axis=0)
names = [x.decode().strip() for x in h.station_name.values]
px, py = h.station_x.values.astype(float), h.station_y.values.astype(float)
print(f"levels {lev.min()}..{lev.max()}; sizes {sorted(set(size.round(2)))}")
print(f"{'station':30s} jit   lev size nbr_levels    zmin   zmax  meangr  zsmean  frac<0  nbr_zmin(min..max)")
rows = []
for i, n in enumerate(names):
    cand = tree.query_ball_point([px[i], py[i]], 160)
    hit = None
    for k in cand:
        dxr = (px[i] - fx[k]) * c + (py[i] - fy[k]) * sn
        dyr = -(px[i] - fx[k]) * sn + (py[i] - fy[k]) * c
        if abs(dxr) <= size[k] / 2 and abs(dyr) <= size[k] / 2:
            hit = k; break
    if hit is None:
        print(n, "no face"); continue
    k = hit
    nb = [int(j) for j in ff[k] if np.isfinite(j) and j >= 0]
    nbl = sorted(set(lev[nb]))
    area = size[k] ** 2
    mg = zmax[k] - vol[k] / area
    zsm = np.nanmean(zs[:, i])
    # fraction of the cell below 0 m from z_level (levels = volume-equal steps)
    zl = s.z_level.values[k]
    frac = np.mean(zl < 0)
    nzm = zmin[nb]
    flag = "  <==" if jit[i] > 0.05 else ""
    print(f"{n[:30]:30s} {jit[i]:.3f} {lev[k]}  {size[k]:5.1f} {str(nbl):12s} {zmin[k]:6.2f} {zmax[k]:6.2f} {mg:6.2f} {zsm:6.2f} {frac:5.2f}  {nzm.min():6.2f}..{nzm.max():6.2f} msk{msk[k]}{flag}")
