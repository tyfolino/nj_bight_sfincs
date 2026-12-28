"""Two mask repairs of the notch in 3.0's forced line at the cape (cells and tables unchanged). fill: inactive cells inside Model 2.x's active area within R become active; trim: the ocean tongue beside the notch becomes inactive.
The outer layer is then re-flagged forced. Writes mask_<name>.npy (index, value) and prints before / after."""
import sys, netCDF4, numpy as np
from pyproj import Transformer
from scipy.spatial import cKDTree
sys.path[:0] = ["logs/mesh_buffer_2026-12-22", "logs/refreeze_2026-10-06/structures"]
from faces import Faces
from weir_on_mesh import uv_links
N = "/scratch/tpj8/rebuild_nj30_2026-12-22/t2012"; D2 = "experiments/nj2w_bed2012_final/p4-nowaves+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"; OUT = "/scratch/tpj8/henlopen_bed_2026-12-27/"
X, Y = Transformer.from_crs(4326, 32618, always_xy=True).transform(-75.0865, 38.7996); F = Faces(N + "/sfincs.nc"); G2 = Faces(D2 + "/sfincs.nc")
with netCDF4.Dataset(N + "/sfincs.nc") as g: G = {k: np.asarray(g[k][:]) for k in ("n", "m", "level", "mask", "mu", "mu1", "mu2", "nu", "nu1", "nu2", "mesh2d_face_x", "mesh2d_face_y")}
nm, nmu, _ = uv_links(G); near = np.hypot(F.x - X, F.y - Y) < 1500; e = near[nm] & near[nmu]; a, b = nm[e], nmu[e]
with netCDF4.Dataset(N + "/sfincs_subgrid.nc") as t: z = t["z_zmin"][:].filled(np.nan); uz = t["uv_zmin"][:].filled(np.nan)
gx, gy = np.meshgrid(np.arange(-400, 501, 25), np.arange(275, -451, -25)); tr = cKDTree(np.c_[F.x[near], F.y[near]]); q0 = np.flatnonzero(near)[tr.query(np.c_[X + gx.ravel(), Y + gy.ravel()])[1]].reshape(gx.shape)
def show(mk, t): print("\n" + t); print("\n".join("".join(".-"[int(z[j] > 0.5)] if mk[j] == 0 else ("*" if mk[j] == 2 else ("^" if z[j] > .5 else "o")) for j in r) for r in q0))
m0 = F.mask.astype(int); show(m0, "3.0 now (o active, ^ active land, * forced, . inactive, - inactive land)")
print("notch cells: tables finite", np.isfinite(z[near & (m0 == 0)]).mean(), "links finite", np.isfinite(uz[e]).mean())
s2 = np.hypot(G2.x - X, G2.y - Y) < 1700; t2 = cKDTree(np.c_[G2.x[s2], G2.y[s2]]); d2, i2 = t2.query(np.c_[F.x[near], F.y[near]]); m2 = np.zeros(near.size, int); m2[near] = np.where(d2 < 75, G2.mask[s2][i2], 0); show(m2, "Model 2.x's flags on the same cells")
def flag(act):
    """1 = active, 2 where an active cell below +0.5 m shares an edge with an inactive one (only cells within 1200 m are re-flagged)"""
    mk = np.where(act, 1, 0); in_ = np.zeros(act.size, bool); in_[a[act[a] & ~act[b]]] = True; in_[b[act[b] & ~act[a]]] = True; mk[act & in_ & (z < .5)] = 2; return mk
R = np.hypot(F.x - X, F.y - Y) < 900
ex = np.zeros(near.size, bool); hs = 0.5 * np.where(G2.x[s2] == G2.x[s2], 50.0, 0)[i2]; ex[near] = (np.maximum(np.abs(G2.x[s2][i2] - F.x[near]), np.abs(G2.y[s2][i2] - F.y[near])) <= hs + 1) & (G2.mask[s2][i2] > 0)
for name in ("fill", "fill2", "trim"):
    act = m0 > 0
    if name == "fill": act = act | (R & (m2 > 0) & np.isfinite(z))
    elif name == "fill2":   # only cells whose centre lies in an active 2.x cell; then drop active cells left hanging (< 2 active edge neighbours)
        act = act | (R & ex & np.isfinite(z))
        for _ in range(3): n = np.bincount(a, act[b], act.size) + np.bincount(b, act[a], act.size); act = act & ~(R & near & (n < 2) & (m0 == 0))
    else:
        # the tongue: active ocean cells south of the notch's head and east of it, down to where the line runs straight
        ins = np.flatnonzero(R & (m0 == 0) & (F.x > X - 200) & (F.x < X + 100)); top = F.y[ins].max(); act = act & ~(R & (F.y < top + 12) & (F.x > X - 200))
    k = flag(act); mk = np.where(R, k, m0); ch = np.flatnonzero(mk != m0); show(mk, f"{name}: {ch.size} cells change (0>1/2 {int(((m0 == 0) & (mk > 0)).sum())}, >0 to 0 {int(((m0 > 0) & (mk == 0)).sum())}, 1>2 {int(((m0 == 1) & (mk == 2)).sum())}, 2>1 {int(((m0 == 2) & (mk == 1)).sum())}); forced {int((mk == 2).sum())}")
    np.save(OUT + f"mask_{name}.npy", np.c_[ch, mk[ch]])
