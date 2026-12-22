"""Main agent's own look at the review's B2 / B3 sites and headline: mesh bed, Sandy peak and pre-storm range at the sites (~40 s)."""
import nj_sfincs  # noqa: F401
import glob
import netCDF4 as nc
import numpy as np
from pyproj import Transformer

d = "experiments/nj3r_bed2012c/p4-nowaves+river-iv+struct-registry2012"
g, s, m = nc.Dataset(f"{d}/sfincs.nc"), nc.Dataset(f"{d}/sfincs_subgrid.nc"), nc.Dataset(f"{d}/sfincs_map.nc")
x, y = np.asarray(g["mesh2d_face_x"][:]), np.asarray(g["mesh2d_face_y"][:])
zmin, lev = np.asarray(s["z_zmin"][:]), np.asarray(g["level"][:])
crs = 26918 if "crs" not in g.variables else int(getattr(g["crs"], "epsg_code", "EPSG:26918").split(":")[-1])
tr = Transformer.from_crs(4326, crs, always_xy=True)
zm = np.ma.filled(m["zsmax"][:], np.nan)
zm = np.nanmax(np.where(np.abs(zm) < 90, zm, np.nan), axis=0)
zs = m["zs"]
pre = np.stack([np.ma.filled(zs[t], np.nan) for t in range(0, 26)])
pre[np.abs(pre) > 90] = np.nan
rng = np.nanmax(pre, 0) - np.nanmin(pre, 0)
print("epsg", crs, "| pre-storm frames", pre.shape)
for n, lo, la, r in (("Union Lake", -75.064, 39.420, 700), ("pond B3", -75.521, 39.707, 300), ("open Delaware Bay", -75.15, 39.15, 700)):
    X, Y = tr.transform(lo, la)
    k = np.hypot(x - X, y - Y) < r
    q = lambda a: np.nanpercentile(a[k], (10, 50, 90)).round(2)
    print(f"{n}: {k.sum()} faces | bed {q(zmin)} | Sandy peak {q(zm)} | pre-storm range {q(rng)}")
