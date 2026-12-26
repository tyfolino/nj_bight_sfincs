"""Where do nj30 and nj3r differ most in level at the end of the 6 h cut? Nearest active face within 60 m. Read-only."""
from pathlib import Path

import netCDF4
import numpy as np
from pyproj import Transformer
from scipy.spatial import cKDTree

import nj_sfincs  # noqa: F401

A = Path("/scratch/tpj8/engine_gate/mesh_buffer_2026-12-22/base")
B = Path("/scratch/tpj8/rebuild_nj30_2026-12-22/t2012")


def load(d):
    with netCDF4.Dataset(d / "sfincs.nc") as g, netCDF4.Dataset(d / "sfincs_subgrid.nc") as s, netCDF4.Dataset(d / "sfincs_map.nc") as m:
        x, y = g["mesh2d_face_x"][:].filled(np.nan), g["mesh2d_face_y"][:].filled(np.nan)
        k, zmin = g["mask"][:].filled(0) > 0, s["z_zmin"][:].filled(np.nan)
        zs = np.ma.filled(m["zs"][-1], np.nan)
        lev = g["level"][:].filled(1)
    k &= np.isfinite(zs) & (zs > zmin + 0.05)
    return np.c_[x[k], y[k]], zs[k], zmin[k], (200 / 2.0 ** (lev[k] - 1)) ** 2


a, b = load(A), load(B)
d, i = cKDTree(a[0]).query(b[0], distance_upper_bound=60, workers=-1)
ok = np.isfinite(d)
dz = b[1][ok] - a[1][i[ok]]
xy, ar, zb, za = b[0][ok], b[3][ok], b[2][ok], a[2][i[ok]]
print(f"paired wet faces {ok.sum():,}; |dz| > 0.25 / 0.5 / 1 / 2 m:", [f"{ar[abs(dz) > t].sum() / 1e6:.2f} km2" for t in (0.25, 0.5, 1, 2)])
big = np.flatnonzero(abs(dz) > 0.5)
lab = {tuple(c): [] for c in np.unique((xy[big] // 2000).astype(int), axis=0)}
for j in big:
    lab[tuple((xy[j] // 2000).astype(int))].append(j)
t = Transformer.from_crs(32618, 4326, always_xy=True)
print("2 km tiles with |dz| > 0.5 m, largest area first: lat lon km2 median_dz max|dz| bed change (lowest pixel)")
for js in sorted(lab.values(), key=lambda j: -ar[j].sum())[:20]:
    lon, lat = t.transform(*xy[js].mean(axis=0))
    print(f"  {lat:.4f} {lon:.4f} {ar[js].sum() / 1e6:6.2f} {np.median(dz[js]):+6.2f} {abs(dz[js]).max():5.2f}  {np.median(zb[js] - za[js]):+5.2f}")
