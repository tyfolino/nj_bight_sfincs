"""Tie the berm ends into high ground, find the level at which water gets around, pick the valve cells, write the weir and drn files."""
import sys, numpy as np, netCDF4
from scipy import ndimage as nd
from scipy.spatial import cKDTree
sys.path.insert(0, "logs/mesh_buffer_2026-12-22"); from faces import Faces
W = "/scratch/tpj8/higbee_docs_2026-12-28"; Z = np.load(f"{W}/lines.npz"); FT = .3048; CE, CN = round(7.5 * FT, 3), round(6.5 * FT, 3)
d = np.load("/scratch/tpj8/bed2026_pond_creek.npz"); k = [q for q in d.files if "south_nj" in q][0]; g, b, res = d[k], d["b"], float(d["res"]); yy, xx = np.mgrid[0:g.shape[0], 0:g.shape[1]]; cx, cy = b[0] + (xx + .5) * res, b[3] - (yy + .5) * res
length = lambda q: np.hypot(*np.diff(q, axis=0).T).sum(); den = lambda q, s: np.vstack([p + (r - p) * np.linspace(0, 1, max(2, int(np.hypot(*(r - p)) / s)), endpoint=False)[:, None] for p, r in zip(q[:-1], q[1:])] + [q[-1:]])
def tie(end, inner, crest):
    """Nearest ground at the crest (3 x 3 pixel mean) that lies ahead of the line's end, not back along it."""
    ok = nd.uniform_filter(np.nan_to_num(g, nan=-9), 3) >= crest; u = (end - inner) / np.hypot(*(end - inner)); dx, dy = cx - end[0], cy - end[1]; r = np.hypot(dx, dy); ok &= (dx * u[0] + dy * u[1]) > 0.2 * r; r = np.where(ok, r, 1e9); i = r.argmin(); return np.array([cx.flat[i], cy.flat[i]]), r.flat[i]
out = {}
for n, q, c in (("east", Z["east"], CE), ("north", Z["north"], CN)):
    a, ra = tie(q[0], q[4 if n == "east" else 1], c); z, rz = tie(q[-1], q[-5 if n == "east" else 0], c); L = np.vstack([a, q, z]); out[n] = L; print(f"{n}: crest {c} m; tie-ins {ra:.0f} m and {rz:.0f} m; {length(L):.0f} m = {length(L) / FT:.0f} ft")
print("both: %.0f ft; NJDEP 6,861 ft (berm system), northern 851 ft" % ((length(out["east"]) + length(out["north"])) / FT))
wall = np.zeros(g.shape, bool); h = np.nan_to_num(g, nan=99.).copy()
for n, c in (("east", CE), ("north", CN)):
    p = den(out[n], .7); m = np.zeros(g.shape, bool); m[((b[3] - p[:, 1]) / res).astype(int), ((p[:, 0] - b[0]) / res).astype(int)] = True; m = nd.binary_dilation(m, iterations=1); h[m] = np.maximum(h[m], c)
ix = lambda x, y: (int((b[3] - y) / res), int((x - b[0]) / res)); s, bh, no = ix(503450, 4310990), ix(504300, 4311200), ix(503430, 4311900); print("behind the north berm, ground", g[no].round(2))
for n, t in (("behind the east berm", bh), ("behind the north berm", no)):
    for nm, a in (("no berm", np.nan_to_num(g, nan=99.)), ("with berm", h)):
        lo, hi = .3, 6.
        while hi - lo > .01: mid = (lo + hi) / 2; l, _ = nd.label(a < mid); ok = l[s] and l[s] == l[t]; lo, hi = (lo, mid) if ok else (mid, hi)
        if nm == "with berm":  # where it gets around
            l, _ = nd.label(a < hi); below, _ = nd.label(a < lo); A, B = below == below[s], below == below[t]; w = (l == l[s]) & ~A & ~B; near = nd.binary_dilation(A, iterations=2) & nd.binary_dilation(B, iterations=2) & (a < hi); j = np.argwhere(near)
        print(f"  {n}, {nm}: water arrives at {hi:.2f} m" + (f", around x {cx[tuple(j[0])]:.0f} y {cy[tuple(j[0])]:.0f}" if nm == "with berm" and len(j) else ""))
F = Faces("data/frozen_mesh_nj30/sfincs.nc"); mk = np.asarray(F.mask).astype(int); zmin = np.ma.filled(netCDF4.Dataset("experiments/nj30/_subgrid_nj30_2026/sfincs_subgrid.nc")["z_zmin"][:], np.nan); w = np.flatnonzero((F.x > b[0]) & (F.x < b[2]) & (F.y > b[1]) & (F.y < b[3]) & (mk == 1)); P = np.c_[F.x, F.y][w]; rows = []
def side(p, L):  # sign: which side of the line
    e = den(L, 5.); i = min(cKDTree(e).query(p)[1], len(e) - 2); t = e[i + 1] - e[i]; r = p - e[i]; return np.sign(t[0] * r[1] - t[1] * r[0])
for n, q in zip(("north", "east creek 1", "east creek 2", "east", "south"), Z["dots"]):
    L = out["north" if n == "north" else "east"]; T = cKDTree(den(L, 5.)); inl = np.array([503430., 4311900.]) if n == "north" else np.array([504300., 4311200.]) if n != "south" else np.array([504000., 4310500.]); si = side(inl, L) if n == "north" else (1 if n != "north" else 0)
    near = np.flatnonzero(np.hypot(*(P - q).T) < 110); far = T.query(P[near])[0]; sd = np.array([side(p, L) for p in P[near]]); ok = far > .75 * F.size[w[near]]; land = si if n == "north" else side(inl, L); pick = []
    for want in (land, -land): c = near[ok & (sd == want)]; pick.append(c[np.lexsort((np.hypot(*(P[c] - q).T), zmin[w[c]].round(1)))[0]])
    A = np.pi * (72 if n == "east creek 2" else 48) ** 2 / 4 * .0254**2; coef = .6 * A * (2 * 9.81) ** .5; rows.append((*P[pick[0]], *P[pick[1]], 3, coef)); print("valve %-13s %s in: landward cell %.0f %.0f (low %.2f) -> marsh cell %.0f %.0f (low %.2f), Q = %.2f sqrt(dh)" % (n, 72 if n == "east creek 2" else 48, *P[pick[0]], zmin[w[pick[0]]], *P[pick[1]], zmin[w[pick[1]]], coef))
with open("logs/bed2026_finish_2026-12-28/pond_creek_berms_2026.weir", "w") as f:
    for n, nm, c in (("east", "pond_creek_marsh_east_berm_2026", CE), ("north", "pond_creek_marsh_north_berm_2026", CN)): f.write(f"{nm}\n{len(out[n])} 4\n" + "".join(f"{x:.2f} {y:.2f} {c:.3f} 0.600\n" for x, y in out[n]))
with open("logs/bed2026_finish_2026-12-28/pond_creek_valves_2026.drn", "w") as f: f.writelines("%.2f %.2f %.2f %.2f %d %.2f\n" % r for r in rows)
