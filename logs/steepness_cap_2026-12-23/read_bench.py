"""Bench2 read: engine identity (b_m2 vs b_m4, every float field of the map, bytes) and, per variant and hour: Delaware-mouth spike, max force there, long waves on the WHOLE wavemaker line, and how the domain maximum energy behaves over the last 15 iterations."""
import re, sys, netCDF4 as nc, numpy as np, pyproj
from concurrent.futures import ProcessPoolExecutor
from scipy.spatial import cKDTree
G = "/scratch/tpj8/engine_gate/steepness_cap_2026-12-23/r2/"; V = ["b_m4", "b_ref1", "b_ref2", "b_steep", "b_steepref2", "b_iter", "b_iterref2"]
def op(n): d = nc.Dataset(G + n + "/sfincs_map.nc"); d.set_auto_mask(False); return d
def same(_):
    a, b = op("b_m2"), op("b_m4"); bad = []
    for v in a.variables:
        if a[v].dtype.kind != "f" or v in ("total_runtime", "average_dt"): continue
        x, y = np.atleast_1d(a[v][...]), np.atleast_1d(b[v][...])
        if x.tobytes() != y.tobytes(): bad.append(v)
    return f"b_m2 vs b_m4: {'IDENTICAL in every float field' if not bad else 'DIFFER in ' + str(bad)}"
def one(n):
    d = op(n); f0 = d["mesh2d_face_nodes"]; a, b = f0[:, 0] - 1, f0[:, 2] - 1; X, Y = d["mesh2d_node_x"][:], d["mesh2d_node_y"][:]; x, y = (X[a] + X[b]) / 2, (Y[a] + Y[b]) / 2; box = np.where((x > 480000) & (x < 525000) & (y > 4283000) & (y < 4330000))[0]
    W = np.array([v for v in (l.split() for l in open(G + n + "/sfincs.wvm")) if len(v) == 2 and v[0].replace(".", "").isdigit()], "f8"); ia = np.where(d["snapwavemsk"][:] == 1)[0]; q, j = cKDTree(np.c_[x[ia], y[ia]]).query(W); L = ia[j][q < 60]; out = []
    E = [float(m[1]) for m in re.finditer(r"trace   eemax\s+(\S+)", open(G + n + "/sfincs.log").read())]; CALLS = []; k = 0
    for ln in open(G + n + "/sfincs.log"):
        if "trace   eemax" in ln: k += 1
        if "Computing SnapWave at t" in ln: CALLS.append(k)
    st = [0] + CALLS
    for i, h in enumerate((47, 48)):
        hm, ig, fw = d["hm0"][i, :], d["hm0ig"][i, :], np.hypot(d["fwx"][i, :], d["fwy"][i, :]); hb = np.where(abs(hm[box]) < 1e3, hm[box], 0); e = np.array(E[st[i]:st[i + 1]])[-15:] if len(st) > i + 1 else np.array([np.nan])
        out.append(f"{n:12s} h{h} | Delaware mouth: faces > 11 m {(hb > 11).sum():5d}, > 9 m {(hb > 9).sum():5d}, max {hb.max():5.1f}, force p99.9 {np.percentile(fw[box], 99.9):7.1f} | long waves, whole line median {np.median(ig[L]):.2f} | domain max energy, last 15 iterations: {e.min():.2g} - {e.max():.2g}")
    return "\n".join(out)
if __name__ == "__main__":
    with ProcessPoolExecutor(8) as ex:
        s = ex.submit(same, 0); r = list(ex.map(one, V)); print(s.result()); print("\n".join(r))
