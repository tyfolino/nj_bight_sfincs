"""Did the ocean boundary move on the nj30 mesh, or does it only have smaller cells? New forced faces against the frozen nj3r mesh's (65803525)."""
import nj_sfincs  # noqa: F401
import netCDF4, numpy as np
from collections import Counter
from pyproj import Transformer
from scipy.spatial import cKDTree
from nj_sfincs import domain as D

def forced(f, m=None):
    with netCDF4.Dataset(f) as g:
        x, y, lev = g["mesh2d_face_x"][:].filled(np.nan), g["mesh2d_face_y"][:].filled(np.nan), g["level"][:].filled(1)
        m = g["mask"][:].filled(0) if m is None else m
        dx = float(g.getncattr("dx")) / 2.0 ** (lev - 1)
    a = [a for a in D.DOMAINS["nj3r"].boundary_arms if a.name == "ocean"][0]
    k = (m == 2) & a.contains(x, y); return np.c_[x[k], y[k]], dx[k]
import sys
old, dold = forced("data/frozen_mesh_nj3r/sfincs.nc")
q = np.load(sys.argv[2]); print("npz keys:", list(q.keys()))
new, dnew = forced(sys.argv[1], next((q[k] for k in ("mask", "m", "msk") if k in q), None))
print("ocean forced faces, frozen / new:", len(old), len(new)); print("by cell size [m]:", sorted(Counter(dold.tolist()).items()), "->", sorted(Counter(dnew.tolist()).items()))
for lab, a, b in (("new faces to nearest old", new, old), ("old faces to nearest new", old, new)):
    d = cKDTree(b).query(a)[0]; print(f"{lab}: moved > 1 m {(d > 1).sum()}, median of those {np.median(d[d > 1]) if (d > 1).any() else 0:.0f} m, largest {d.max():.0f} m")
d = cKDTree(old).query(new)[0]; ll = Transformer.from_crs(32618, 4326, always_xy=True).transform(*new[d > 1].T); print("latitudes of the new faces:", dict(sorted(Counter(np.round(ll[1], 1).tolist()).items())))
