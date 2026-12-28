"""Bay cut, h 18-54: the 3 km line with the smoothed levels against the same line with the old levels: speed at the cape, in the 1.5-10 km ring, at the shore end; levels at named places. usage: cut_compare.py name name"""
import sys, netCDF4, numpy as np
from pyproj import Transformer
sys.path.insert(0, "/cache/home/tpj8/nj_bight_sfincs/logs/mesh_buffer_2026-12-22")
from faces import Faces
T = Transformer.from_crs(4326, 32618, always_xy=True); I = Transformer.from_crs(32618, 4326, always_xy=True); X, Y = T.transform(-75.0898, 38.8025); EX, EY = T.transform(-75.0863, 38.7726)
PL = {"Lewes": (-75.1193, 38.7828), "mid mouth": (-75.03, 38.87), "Cape May bay side": (-74.965, 38.968), "Brandywine": (-75.113, 38.987), "Ship John": (-75.3767, 39.3054), "bay 39.1": (-75.2, 39.1)}; out = {}
for n in sys.argv[1:]:
    d = "/scratch/tpj8/henlopen_2026-12-27/" + n; F = Faces(d + "/sfincs.nc"); z = netCDF4.Dataset(d + "/sfincs_subgrid.nc")["z_zmin"][:].filled(np.nan); r = np.hypot(F.x - X, F.y - Y); s = np.flatnonzero((r < 10000) & (F.mask > 0)); lo, hi = s.min(), s.max() + 1
    w = {k: int(np.argmin(np.where((F.mask == 1) & (z < -2), np.hypot(F.x - x, F.y - y), 1e12))) for k, (x, y) in ((k, T.transform(*p)) for k, p in PL.items())}; S = []; V = []
    with netCDF4.Dataset(d + "/sfincs_map.nc") as m:
        nt = m["zs"].shape[0]
        for i in range(nt):
            zz = np.ma.filled(m["zs"][i], np.nan); V.append([zz[c] for c in w.values()]); S.append(np.nan_to_num(np.where(zz[s] - z[s] > 1, np.hypot(np.ma.filled(m["u"][i, lo:hi], np.nan)[s - lo], np.ma.filled(m["v"][i, lo:hi], np.nan)[s - lo]), 0)))
    S = np.array(S); V = np.array(V); out[n] = V; rr = r[s]; e = np.hypot(F.x[s] - EX, F.y[s] - EY) < 700
    a, b, c = S[:, rr < 1500].max(1), S[:, rr >= 1500].max(1), S[:, e].max(1); q = s[np.flatnonzero(rr >= 1500)[S[b.argmax()][rr >= 1500].argmax()]]
    print(f"{n:12s} hours {nt}: cape top {a.max():.1f} (h {18 + a.argmax()}); shore end {c.max():.1f}; ring top {b.max():.1f} (h {18 + b.argmax()}) at {np.round(I.transform(F.x[q], F.y[q]), 4)}, ring cell-hours > 3: {(S[:, rr >= 1500] > 3).sum()}, > 4: {(S[:, rr >= 1500] > 4).sum()}")
    print("   ring top hourly", np.round(b, 1).tolist())
a, b = (out[n] for n in sys.argv[1:3]); k = min(len(a), len(b))
for j, p in enumerate(PL): print(f"  {p:18s} peak {a[:k, j].max():.2f} / {b[:k, j].max():.2f} m; difference over the storm {np.nanmin(b[:k, j] - a[:k, j]):+.3f} to {np.nanmax(b[:k, j] - a[:k, j]):+.3f}")
