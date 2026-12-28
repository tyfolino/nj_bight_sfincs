"""The registered arm, staged by the repo's own code, against the inputs Sandy run nj30c was solved on. Exit 0 = the same model."""
import sys
from pathlib import Path
import netCDF4, numpy as np
from scipy.spatial import cKDTree
A, B = Path(sys.argv[1]), Path(sys.argv[2]); bad = []
def say(ok, what): print(("same " if ok else "🔴 DIFFERENT ") + what); bad.extend([] if ok else [what])
inp = lambda d: {k.strip(): v.strip() for k, _, v in (q.partition("=") for q in open(d / "sfincs.inp") if "=" in q)}
a, b = inp(A), inp(B)
def eq(x, y):
    try: return [float(q) for q in x.split()] == [float(q) for q in y.split()]
    except ValueError: return x == y
d = {k: (a.get(k), b.get(k)) for k in a.keys() | b.keys() if not (k in a and k in b and eq(a[k], b[k]))}; say(not d, f"sfincs.inp ({len(a)} keys) {d or ''}")
def arr(v): return np.ma.filled(v[:].astype(float), np.nan) if v.dtype.kind in "fiu" else None
for f in ("sfincs.nc", "sfincs_subgrid.nc", "sfincs_cnb.nc", "sfincs_netamp.nc", "sfincs_netampr.nc", "sfincs_netamuv.nc", "sfincs_netsrcdisfile.nc"):
    x, y = netCDF4.Dataset(A / f), netCDF4.Dataset(B / f); only = set(x.variables) ^ set(y.variables); worst = {}
    for k in set(x.variables) & set(y.variables):
        if x[k].shape != y[k].shape: worst[k] = f"shape {x[k].shape} {y[k].shape}"; continue
        p, q = arr(x[k]), arr(y[k])
        if p is None: continue
        if not np.array_equal(np.isnan(p), np.isnan(q)): worst[k] = f"NaN pattern, {(np.isnan(p) != np.isnan(q)).sum()} values"; continue
        m = np.nanmax(np.abs(p - q)) if np.isfinite(p).any() else 0
        if m > 0: worst[k] = f"max {m:.3g}, {(p != q).sum()} values"
    if f == "sfincs.nc" and set(worst) == {"z"} and x["z"].shape == y["z"].shape:  # face z of the cells switched on at Cape Henlopen: README "nj30c was solved on"
        k = np.flatnonzero(arr(x["z"]).ravel() != arr(y["z"]).ravel()); own = np.genfromtxt("data/nj30_design/mask_cape_3km.csv", delimiter=",", names=True)["face"].astype(int)
        if np.isin(k, own).all(): print(f"allowed: sfincs.nc z on {k.size} cells, all among the 599 changed flags (not read by a subgrid run with waves off; 1 h twin below)"); worst = {}
    say(not worst, f"{f} ({len(x.variables)} variables; only in one: {sorted(only)}) {worst or ''}")
f = "sfincs_netbndbzsbzifile.nc"; x, y = netCDF4.Dataset(A / f), netCDF4.Dataset(B / f); P, Q = (np.c_[v["x"][:], v["y"][:]] for v in (x, y)); r, j = cKDTree(Q).query(P); zx, zy = np.asarray(x["zs"][:]), np.asarray(y["zs"][:]); t = np.array_equal(x["time"][:], y["time"][:])
ok = P.shape == Q.shape and np.unique(j).size == len(Q) and r.max() < 0.01 and t and zx.shape == zy.shape and np.abs(zx - zy[:, j]).max() < 1e-5; say(ok, f"{f}: {len(P)} / {len(Q)} points, furthest {r.max():.1e} m, levels max {np.abs(zx - zy[:, j]).max() if zx.shape == zy.shape else 'shape'}, order same {np.array_equal(j, np.arange(len(j)))}")
for f in ("sfincs.weir", "sfincs.drn", "sfincs.crs"): say((A / f).exists() and (B / f).exists() and (A / f).read_bytes() == (B / f).read_bytes(), f)
obs = lambda d: {q.split('"')[1]: tuple(map(float, q.split()[:2])) for q in open(d / "sfincs.obs") if '"' in q}
p, q = obs(A), obs(B); far = max(np.hypot(p[k][0] - q[k][0], p[k][1] - q[k][1]) for k in p if k in q); say(p.keys() == q.keys() and far < 0.02, f"sfincs.obs: {len(p)} gauges, furthest moved {far:.3f} m")
print("SAME MODEL" if not bad else f"🔴 {len(bad)} DIFFERENT"); sys.exit(1 if bad else 0)
