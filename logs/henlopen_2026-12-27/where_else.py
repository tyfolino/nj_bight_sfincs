"""Forced cells by depth, and every fast spot near the forced line, over the whole nj30 Sandy run (hourly maps)."""
import sys
import netCDF4, numpy as np
from pyproj import Transformer
from scipy.spatial import cKDTree
sys.path.insert(0, "/cache/home/tpj8/nj_bight_sfincs/logs/mesh_buffer_2026-12-22")
from faces import Faces
N = "/scratch/tpj8/sandy_nj30_2026-12-26/p4-nowaves+river-iv+struct-registry2012"
F = Faces(N + "/sfincs.nc"); ll = Transformer.from_crs(32618, 4326, always_xy=True).transform
z = netCDF4.Dataset(N + "/sfincs_subgrid.nc")["z_zmin"][:].filled(np.nan)
f = np.flatnonzero(F.mask == 2); order = f[np.argsort(z[f])[::-1]]
print(f"forced cells {f.size}; lowest ground above -1 / -2 / -3 / -5 / -8 m: {[int((z[f] > -d).sum()) for d in (1, 2, 3, 5, 8)]}")
sh = f[z[f] > -8]; t = cKDTree(np.c_[F.x[sh], F.y[sh]]); lab = -np.ones(sh.size, int); k = 0
for i in range(sh.size):
    if lab[i] < 0:
        st = [i]; lab[i] = k
        while st:
            for j in t.query_ball_point([F.x[sh[st[-1]]], F.y[sh[st.pop()]]] if False else (lambda q: [F.x[sh[q]], F.y[sh[q]]])(st.pop()), 400):
                if lab[j] < 0: lab[j] = k; st.append(j)
        k += 1
for c in range(k):
    q = sh[lab == c]; lo, la = ll(F.x[q].mean(), F.y[q].mean()); print(f"  shallow group {c}: {q.size} cells at {lo:.4f}, {la:.4f}; ground {z[q].min():.1f}..{z[q].max():.1f}; sizes {np.unique(F.size[q]).tolist()}")
act = np.flatnonzero(F.mask > 0); d, _ = cKDTree(np.c_[F.x[f], F.y[f]]).query(np.c_[F.x[act], F.y[act]], workers=4)
mx = np.zeros(act.size); cnt = np.zeros(act.size, int); wet = np.zeros(act.size)
with netCDF4.Dataset(N + "/sfincs_map.nc") as m:
    times = [6, 18, 30, 42, 54, 66, 72]
    for i in times:
        s = np.hypot(np.ma.filled(m["u"][i], 0), np.ma.filled(m["v"][i], 0))[act]; h = np.ma.filled(m["zs"][i], np.nan)[act] - z[act]
        s[~(h > 1.0)] = 0; mx = np.maximum(mx, s); cnt += s > 5
print("cells in > 1 m of water faster than 5 m/s at >= 4 of 7 calm-ish times:", int((cnt >= 4).sum()))
b = np.flatnonzero(cnt >= 4)
if b.size:
    T = cKDTree(np.c_[F.x[act[b]], F.y[act[b]]]); left = set(range(b.size))
    while left:
        st = [left.pop()]; g = []
        while st:
            q = st.pop(); g.append(q)
            for j in T.query_ball_point(T.data[q], 400):
                if j in left: left.discard(j); st.append(j)
        w = b[g]; o = act[w]; lo, la = ll(F.x[o].mean(), F.y[o].mean()); print(f"  {len(g):4d} cells at {lo:.4f}, {la:.4f}: max {mx[w].max():.1f} m/s, nearest forced cell {d[w].min():.0f} m, ground {z[o].min():.1f}..{z[o].max():.1f}")
X, Y = Transformer.from_crs(4326, 32618, always_xy=True).transform(-75.0898, 38.8025); r = np.hypot(F.x[f] - X, F.y[f] - Y); print("forced cells near the cape: dist, lon, lat, size, ground")
for q in f[np.argsort(r)][:34]: print(f"  {np.hypot(F.x[q]-X, F.y[q]-Y):5.0f} {ll(F.x[q],F.y[q])[0]:.5f} {ll(F.x[q],F.y[q])[1]:.5f} {F.size[q]:.0f} {z[q]:.1f}")
