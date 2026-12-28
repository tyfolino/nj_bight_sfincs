"""What the MODEL's tables hold off the cape: 3.0 (t2012), the no-limit rebuild, Model 2.x. Cell lowest ground, sampled on one 50 m lattice; and the grid there."""
import sys, netCDF4, numpy as np
from pyproj import Transformer
from scipy.spatial import cKDTree
sys.path.insert(0, "logs/mesh_buffer_2026-12-22")
from faces import Faces
X, Y = Transformer.from_crs(4326, 32618, always_xy=True).transform(-75.0880, 38.8010); T = "/scratch/tpj8/henlopen_bed_2026-12-27/src"; N = "/scratch/tpj8/rebuild_nj30_2026-12-22/t2012"
D2 = "experiments/nj2w_bed2012_final/p4-nowaves+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
gx, gy = np.meshgrid(np.arange(-500, 501, 50), np.arange(400, -451, -50)); A = {}
for k, g, d in (("3.0 as run", N, N), ("no-limit rebuild", N, T), ("2.x", D2, D2)):
    F = Faces(g + "/sfincs.nc"); s = np.flatnonzero((np.hypot(F.x - X, F.y - Y) < 900) & (F.mask > 0)); lo, hi = s.min(), s.max() + 1
    with netCDF4.Dataset(d + "/sfincs_subgrid.nc") as t: z = t["z_zmin"][lo:hi].filled(np.nan)[s - lo]
    dd, q = cKDTree(np.c_[F.x[s], F.y[s]]).query(np.c_[X + gx.ravel(), Y + gy.ravel()]); A[k] = np.where(dd < 80, z[q], np.nan).reshape(gx.shape); m2 = (F.mask[s][q] == 2).reshape(gx.shape)
    near = np.unique(np.round(np.sort(cKDTree(np.c_[F.x[s], F.y[s]]).query(np.c_[F.x[s], F.y[s]], k=2)[0][:, 1]), 0)); print("\n" + k, "| cells", s.size, "spacing", near[:6], "forced", int((F.mask[s] == 2).sum()), " (N up, 50 m; * forced)")
    print("\n".join(" ".join("   .  " if np.isnan(v) else f"{v:5.1f}" + ("*" if b else " ") for v, b in zip(r, rb)) for r, rb in zip(A[k], m2)))
for a, b in (("3.0 as run", "no-limit rebuild"), ("3.0 as run", "2.x")): d = A[b] - A[a]; print(f"{b} minus {a}: median {np.nanmedian(d):.2f}, 5-95% {np.nanpercentile(d, 5):.2f} {np.nanpercentile(d, 95):.2f}, biggest {np.nanmax(np.abs(d)):.2f}")
