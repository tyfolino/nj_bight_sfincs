"""Step 2. Levels along the ocean line, in place of the engine's jump from one pair of save points to the next.
RULE: every 500 m along the forced line, the mean of the save points whose nearest line cell lies in that stretch (weight 1 / distance to the line, at least 100 m);
straight-line interpolation across stretches without a point; then a 2.5 km running mean. One support point per 500 m, ON the line. The harbour and canal sections keep their save points as they are.
Writes bnd_smooth.nc and bnd_points.nc (step 1's points, engine rule) in the format of the run's sfincs_netbndbzsbzifile.nc, and prints the checks."""
import sys
from pathlib import Path
import netCDF4, numpy as np, xarray as xr
from pyproj import Transformer
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components, dijkstra
from scipy.spatial import cKDTree
W = Path("/scratch/tpj8/boundary_levels_2026-12-27"); T = Transformer.from_crs(4326, 32618, always_xy=True); I = Transformer.from_crs(32618, 4326, always_xy=True)
STEP, RUN = 500., 5
q = np.load(W / "line.npz"); k = q["mask"] == 2; P = np.c_[q["x"][k], q["y"][k]]; size = q["size"][k]; n = len(P)
old = xr.open_dataset("/scratch/tpj8/rebuild_nj30_2026-12-22/t2012/sfincs_netbndbzsbzifile.nc", decode_times=False).load(); tm = old["time"].values.astype(float); B0 = np.c_[old["x"], old["y"]]; Z0 = old["zs"].values
new = xr.open_dataset(W / "naccs_sandy_nj3r.nc").load(); h = (new["time"].values - np.datetime64("2012-10-28")) / np.timedelta64(1, "m"); it = np.searchsorted(h, tm); assert np.allclose(h[it], tm)
B = np.c_[T.transform(new["lon"].values, new["lat"].values)]; Z = new["waterlevel"].values[it]
d, j = cKDTree(B0).query(B); same = d < 1; print(f"save points {len(B0)} -> {len(B)}; shared {same.sum()}, largest level difference there {np.abs(Z[:, same] - Z0[:, j[same]]).max():.1e} m; dropped", [tuple(np.round(I.transform(*B0[i]), 4)) for i in np.setdiff1d(np.arange(len(B0)), j[same])], "added", [tuple(np.round(I.transform(*b), 4)) for b in B[~same]])
# ---- the line: neighbours, then the ocean sections (the longest one and those within 300 m of it) as one line, distance from the cape end
pr = np.array(sorted(cKDTree(P).query_pairs(330))); L = np.hypot(*(P[pr[:, 0]] - P[pr[:, 1]]).T); g = L <= .8 * (size[pr[:, 0]] + size[pr[:, 1]]); pr, L = pr[g], L[g]
nc, c = connected_components(coo_matrix((L, pr.T), shape=(n, n)), directed=False); o = [np.argmax(np.bincount(c))]; ex = []
while True:
    a = np.flatnonzero(np.isin(c, o)); r = np.flatnonzero(~np.isin(c, o)); dd, jj = cKDTree(P[a]).query(P[r]); i = dd.argmin()
    if dd[i] > 300: break          # not across land: the Rockaway inlet section stays on its own save points
    ex.append((a[jj[i]], r[i], dd[i])); o.append(c[r[i]]); print(f"  joined a section of {(c == c[r[i]]).sum()} cells across {dd[i]:.0f} m at {np.round(I.transform(*P[r[i]]), 4)}")
oc = np.isin(c, o); E = np.vstack([pr, [(x, y) for x, y, _ in ex]]) if ex else pr; LL = np.r_[L, [w for *_, w in ex]]; S = coo_matrix((LL, E.T), shape=(n, n)).tocsr()
start = np.flatnonzero(oc)[P[oc, 1].argmin()]; s = dijkstra(S, directed=False, indices=start); s[~oc] = np.nan; print(f"ocean line {oc.sum()} cells, {np.nanmax(s) / 1000:.0f} km, from {np.round(I.transform(*P[start]), 4)}; other sections {n - oc.sum()} cells")
# ---- save points on it
db, jb = cKDTree(P).query(B); on = oc[jb]; sb = s[jb]
def along(use, at):
    nb = int(np.nanmax(s) // STEP) + 1; b = np.minimum((sb[use] // STEP).astype(int), nb - 1); w = 1 / np.maximum(db[use], 100); A = coo_matrix((w, (b, np.arange(use.size))), shape=(nb, use.size)).tocsr(); W_ = np.asarray(A.sum(1)).ravel(); f = W_ > 0
    m = (A[f] @ Z[:, use].T) / W_[f, None]; sc = np.asarray(A[f] @ sb[use]).ravel() / W_[f]; G = (np.arange(nb) + .5) * STEP; G[-1] = min(G[-1], np.nanmax(s)); V = np.array([np.interp(G, sc, m[:, t]) for t in range(m.shape[1])]); r = RUN // 2
    V = np.array([V[:, max(0, i - min(r, i, nb - 1 - i)):i + min(r, i, nb - 1 - i) + 1].mean(1) for i in range(nb)]).T
    return G, V, np.array([np.interp(at, G, V[t]) for t in range(len(V))])
u = np.flatnonzero(on); G, V, _ = along(u, np.array([0.])); print(f"save points on the ocean line {u.size}, off it {(~on).sum()}; longest stretch without one {np.diff(np.sort(sb[u])).max() / 1000:.1f} km")
io = np.flatnonzero(oc); near = io[np.abs(s[io][None] - G[:, None]).argmin(1)]; XY = np.vstack([P[near], B[~on]]); ZZ = np.hstack([V, Z[:, ~on]])
def engine(b, z):
    dd, jj = cKDTree(b).query(P, k=2); w = dd[:, 1] / np.maximum(dd.sum(1), 1e-9); return z[:, jj[:, 0]] * w + z[:, jj[:, 1]] * (1 - w)
K = (tm >= 0) & (tm <= 72 * 60); e0, e1, e2 = (engine(b, z)[K] for b, z in ((B0, Z0), (B, Z), (XY, ZZ))); ps = {}
for nme, e in (("now", e0), ("new points, engine rule", e1), ("smoothed", e2)):
    J = np.abs(e[:, pr[:, 0]] - e[:, pr[:, 1]]).max(0); w = pr[J.argmax(), 0]; print(f"{nme:24s} largest jump between neighbours {J.max():.3f} m at {np.round(I.transform(*P[w]), 4)}; pairs > 0.03 m: {(J > .03).sum()}, > 0.05: {(J > .05).sum()}")
D = e2 - e0; pk = e2.max(0) - e0.max(0); print(f"smoothed - now, ocean line: RMS {np.sqrt((D[:, oc] ** 2).mean()):.3f} m, largest {np.abs(D[:, oc]).max():.3f}; mean {D[:, oc].mean():+.4f}; peak: mean {pk[oc].mean():+.3f}, p5 {np.percentile(pk[oc], 5):+.3f}, p95 {np.percentile(pk[oc], 95):+.3f}; harbour + canal sections largest {np.abs(D[:, ~oc]).max():.1e}")
i = np.argsort(-np.abs(D).max(0) * oc)[:4000]; seen = []
for a in i:
    if len(seen) == 8: break
    if all(np.hypot(*(P[a] - P[b])) > 4000 for b in seen): seen.append(a); print(f"   moved most: {np.round(I.transform(*P[a]), 4)} by {np.abs(D[:, a]).max():.3f} m, peak {pk[a]:+.3f}")
# ---- held-out check: predict each deep on-line save point (< 500 m from the line) from the others, both ways
t = [a for a in u if db[a] < 500]; f = np.zeros((2, len(t)))
for m, a in enumerate(t):
    r = np.setdiff1d(u, a); f[0, m] = np.sqrt(((along(r, np.array([sb[a]]))[2][K, 0] - Z[K, a]) ** 2).mean()); dd, jj = cKDTree(B[r]).query(B[a], k=2); w = dd[1] / dd.sum(); f[1, m] = np.sqrt(((Z[:, r[jj[0]]] * w + Z[:, r[jj[1]]] * (1 - w) - Z[:, a])[K] ** 2).mean())
print(f"held-out save points n {len(t)}: RMS error median / p95, this rule {np.median(f[0]):.3f} / {np.percentile(f[0], 95):.3f} m, two nearest {np.median(f[1]):.3f} / {np.percentile(f[1], 95):.3f} m")
for name, b, z in (("bnd_points.nc", B, Z), ("bnd_smooth.nc", XY, ZZ)):
    x = xr.Dataset({"zs": (("time", "stations"), z.astype(Z0.dtype))}, coords={"time": old["time"], "stations": np.arange(len(b)), "x": ("stations", b[:, 0]), "y": ("stations", b[:, 1]), "spatial_ref": old["spatial_ref"]}); x["zs"].attrs = old["zs"].attrs
    for v in ("x", "y"): x[v].attrs = old[v].attrs
    assert np.isfinite(z).all(); x.to_netcdf(W / name, encoding={"zs": {k_: v_ for k_, v_ in old["zs"].encoding.items() if k_ in ("dtype", "_FillValue")}}); print("wrote", name, z.shape)
# ---- the catalog product (freeze 2026-12-28): the same rule on the builder's whole time axis, lon / lat
if "--catalog" in sys.argv:
    Z = new["waterlevel"].values; Vf = along(u, np.array([0.]))[1]; Zf = np.hstack([Vf, Z[:, ~on]]); assert np.isfinite(Zf).all() and np.abs(Zf[it] - ZZ).max() < 1e-12
    lo, la = I.transform(*XY.T); c = xr.Dataset({"waterlevel": (("time", "stations"), Zf, new["waterlevel"].attrs)}, coords={"time": new["time"], "stations": np.arange(len(XY)), "lon": ("stations", lo), "lat": ("stations", la)}, attrs=dict(new.attrs))
    c.attrs.update(domain="nj30", n_support=len(XY), smoothing="ocean line: one point per 500 m, mean of the nearest save points, 2.5 km running mean; other sections keep their save points (logs/boundary_levels_2026-12-27/README.md)")
    p = Path(sys.argv[sys.argv.index("--catalog") + 1]); assert not p.exists(), p; c.to_netcdf(p); print("wrote", p, Zf.shape)
