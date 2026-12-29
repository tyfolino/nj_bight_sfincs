"""Where the 2026-bed Sandy peak differs from the 2012-bed one. Storm water = peak level > MEAN ground + 0.10 m and joined
to the forced line through such cells; everything else is rain film / inland ponds. Flooded land = storm water on mean ground >= 1 m
in that bed (a rough stand-in for 'above MHHW', no rasters). Read-only."""
import netCDF4, numpy as np
from pyproj import Transformer
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
E = "experiments/nj30_bed%s/p4-nowaves+river-iv+struct-registry%s"
f = lambda v: np.ma.filled(v[:].astype(float), np.nan)
q = netCDF4.Dataset(E % (2012, 2012) + "/sfincs.nc"); m = netCDF4.Dataset(E % (2012, 2012) + "/sfincs_map.nc")
print([k for k in q.variables][:40])
msk = f(m["msk"]).ravel(); N = msk.size
fn = np.ma.filled(m["mesh2d_face_nodes"][:], 0).astype(np.int64); fn -= fn[fn > 0].min()
x, y = f(m["mesh2d_node_x"]), f(m["mesh2d_node_y"]); X, Y = x[fn[:, :4]], y[fn[:, :4]]
area = .5 * abs(sum(X[:, i] * Y[:, (i + 1) % 4] - X[:, (i + 1) % 4] * Y[:, i] for i in range(4))); xc, yc = X.mean(1), Y.mean(1)
del X, Y, x, y
I, J = [], []
for v in ("mu1", "mu2", "nu1", "nu2"):
    nb = np.ma.filled(q[v][:], 0).astype(np.int64); ok = nb > 0; I.append(np.flatnonzero(ok)); J.append(nb[ok] - 1)
I, J = np.concatenate(I), np.concatenate(J)
print("faces", N, "links", I.size, "median distance between linked centres %.1f m, max %.0f" % (np.median(np.hypot(xc[I] - xc[J], yc[I] - yc[J])), np.hypot(xc[I] - xc[J], yc[I] - yc[J]).max()))
R = {}
for b in (2012, 2026):
    zs = netCDF4.Dataset(E % (b, b) + "/sfincs_map.nc")["zsmax"]; pk = np.nanmax(np.stack([f(zs[i:i + 1]).ravel() for i in range(zs.shape[0])]), 0)
    s = netCDF4.Dataset(E % (b, b) + "/sfincs_subgrid.nc"); g = f(s["z_zmax"]) - f(s["z_volmax"]) / area
    wet = np.isfinite(pk) & (pk > g + .10) & (msk > 0); k = wet[I] & wet[J]
    _, lab = connected_components(coo_matrix((np.ones(k.sum(), np.int8), (I[k], J[k])), shape=(N, N)), directed=False)
    sea = wet & np.isin(lab, np.unique(lab[wet & (msk == 2)])); R[b] = pk, g, wet, sea
    print(b, "storm water %.1f km2, of it on ground >= 1 m %.1f km2; other wet (rain) %.1f km2" % tuple(area[c].sum() / 1e6 for c in (sea, sea & (g >= 1), wet & ~sea)))
(pa, ga, wa, sa), (pb, gb, wb, sb) = R[2012], R[2026]; d = pb - pa; dg = gb - ga; big = np.isfinite(d) & (abs(d) > .25)
print("cells changed > 25 cm: %d; storm water in both %d, in one %d, neither (rain film / ponds) %d; ground moved > 10 cm in %d of them" % (big.sum(), (big & sa & sb).sum(), (big & (sa ^ sb)).sum(), (big & ~sa & ~sb).sum(), (big & (abs(dg) > .1)).sum()))
b2 = sa & sb; print("storm water in both: level change p1/p5/p50/p95/p99", np.percentile(d[b2], [1, 5, 50, 95, 99]).round(3), "area with > 10 cm: up %.1f, down %.1f km2; > 25 cm: up %.1f, down %.1f km2" % tuple(area[b2 & c].sum() / 1e6 for c in (d > .1, d < -.1, d > .25, d < -.25)))
T = Transformer.from_crs(int(m["crs"].epsg) if hasattr(m["crs"], "epsg") else 32618, 4326, always_xy=True)
def top(name, c, val=None, n=14, km=2):
    c = c & (msk > 0); key = (np.floor(xc[c] / 1000 / km).astype(int) * 100000 + np.floor(yc[c] / 1000 / km).astype(int)); u, inv = np.unique(key, return_inverse=True)
    A = np.bincount(inv, area[c]) / 1e6; o = np.argsort(-A)[:n]; print("\n%s: %.2f km2 total" % (name, area[c].sum() / 1e6))
    for t in o:
        s = inv == t; lo, la = T.transform(np.average(xc[c][s], weights=area[c][s]), np.average(yc[c][s], weights=area[c][s]))
        print("  %.4f, %.4f  %.2f km2  ground 2012 %.2f 2026 %.2f  level 2012 %.2f 2026 %.2f" % (la, lo, A[t], *(np.nanmedian(v[c][s]) for v in (ga, gb, pa, pb))))
top("storm water only in 2012 (now dry or cut off), ground >= 1 m", sa & ~sb & (ga >= 1)); top("storm water only in 2026, ground >= 1 m", sb & ~sa & (gb >= 1))
top("storm water in both, level up > 10 cm", b2 & (d > .1)); top("storm water in both, level down > 10 cm", b2 & (d < -.1))
