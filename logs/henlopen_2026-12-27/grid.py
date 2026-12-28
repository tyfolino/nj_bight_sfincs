"""Cell size along the forced line, 3.0 against 2.x: whole line, then a map at the cape (level digit; * forced; . inactive)."""
import sys, netCDF4, numpy as np
from pyproj import Transformer
from scipy.spatial import cKDTree
sys.path.insert(0, "logs/mesh_buffer_2026-12-22")
from faces import Faces
X, Y = Transformer.from_crs(4326, 32618, always_xy=True).transform(-75.0865, 38.7996); I = Transformer.from_crs(32618, 4326, always_xy=True)
for k, d in (("3.0", "/scratch/tpj8/rebuild_nj30_2026-12-22/t2012"), ("2.x", "experiments/nj2w_bed2012_final/p4-nowaves+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright")):
    F = Faces(d + "/sfincs.nc")
    with netCDF4.Dataset(d + "/sfincs.nc") as g: L = np.asarray(g["level"][:]); 
    z = netCDF4.Dataset(d + "/sfincs_subgrid.nc")["z_zmin"][:].filled(np.nan); f = np.flatnonzero(F.mask == 2); print("\n" + k, "forced cells by level", dict(zip(*[q.tolist() for q in np.unique(L[f], return_counts=True)])), "| by level, ground above -8 m", dict(zip(*[q.tolist() for q in np.unique(L[f][z[f] > -8], return_counts=True)])))
    t = f[L[f] == L[f].max()]; c = {}
    for q in t: c.setdefault((int(F.x[q] // 5000), int(F.y[q] // 5000)), []).append(q)
    for q in c.values(): lo = I.transform(F.x[q].mean(), F.y[q].mean()); print(f"   finest forced cells: {len(q)} at {lo[0]:.4f},{lo[1]:.4f}, ground {np.nanmin(z[q]):.1f} to {np.nanmax(z[q]):.1f}")
    s = np.flatnonzero(np.hypot(F.x - X, F.y - Y) < 1100); gx, gy = np.meshgrid(np.arange(-500, 801, 25), np.arange(450, -551, -50)); dd, q = cKDTree(np.c_[F.x[s], F.y[s]]).query(np.c_[X + gx.ravel(), Y + gy.ravel()]); q = s[q].reshape(gx.shape)
    print("\n".join("".join("." if F.mask[j] == 0 else ("*" if F.mask[j] == 2 else str(L[j])) for j in r) for r in q))
