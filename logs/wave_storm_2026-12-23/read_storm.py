"""The storm test against its README rules 1, 2, 4, 6. Hours since 10-28 00:00. usage: python read_storm.py (4 cores, ~1 min)"""
import re
from concurrent.futures import ProcessPoolExecutor
import netCDF4 as nc, numpy as np
from scipy.spatial import cKDTree
G = "/scratch/tpj8/engine_gate/"
R = {"asis": G + "wave_test_2026-12-22/asis"} | {c: G + "wave_storm_2026-12-23/" + c for c in ("relax", "iterref", "iterref_relax")}
T0 = np.datetime64("2012-10-28T00:00:00")
def hrs(d, v="time"):
    u = d[v].units.split("since ")[1].strip().replace(" ", "T")[:19]
    return (d[v][:].astype("f8") + (np.datetime64(u) - T0) / np.timedelta64(1, "s")) / 3600
def one(n):
    p = R[n]; d = nc.Dataset(p + "/sfincs_map.nc"); d.set_auto_mask(False); g = d["mesh2d_face_nodes"][:]; a, b = g[:, 0] - 1, g[:, 2] - 1
    X, Y = d["mesh2d_node_x"][:], d["mesh2d_node_y"][:]; x, y = (X[a] + X[b]) / 2, (Y[a] + Y[b]) / 2; box = (x > 480000) & (x < 525000) & (y > 4283000) & (y < 4330000)
    W = np.array([v for v in (l.split() for l in open(p + "/sfincs.wvm")) if len(v) == 2 and v[0].replace(".", "").isdigit()], "f8")
    sw = d["snapwavemsk"][:]; ia = np.where(sw == 1)[0]; q, j = cKDTree(np.c_[x[ia], y[ia]]).query(W); L = ia[j][q < 60]; M = L[(y[L] > 4428000) & (y[L] < 4483000)]
    H = hrs(d); res = {}
    for i, h in enumerate(H):
        k = round(h)
        if abs(h - k) > .02 or not 36 <= k <= 54: continue
        hm, ig = d["hm0"][i, :], d["hm0ig"][i, :]; hm = np.where(abs(hm) < 1e3, hm, 0); w = np.where(hm > 11)[0]
        top = int(np.argmax(np.where(sw == 1, hm, 0)))
        res[k] = (int((hm[box] > 11).sum()), float(hm[box].max()), int((hm[(~box) & (sw == 1)] > 11).sum()), float(hm[top]), float(x[top]), float(y[top]), float(np.median(ig[L])), float(np.median(ig[M])), float(np.median(hm[M])))
    tr, cur = {}, []                        # the domain's largest energy per iteration, grouped by SnapWave call
    for ln in open(p + "/sfincs.log", errors="replace"):
        m = re.search(r"trace   eemax\s+(\S+)", ln)
        if m: cur.append(float(m[1]))
        m = re.search(r"Computing SnapWave at t\s*=\s*([\d.]+)", ln)
        if m: tr[float(m[1])] = cur; cur = []
    his = nc.Dataset(p + "/sfincs_his.nc"); his.set_auto_mask(False); nm = ["".join(c.decode() for c in r).strip() for r in his["station_name"][:]]; z = his["point_zs"][:].astype("f8"); z = np.where(abs(z) < 1e3, z, np.nan); th = hrs(his)
    pk = np.nanmax(np.where(np.isfinite(z), z, -99), axis=0); pk[pk < -90] = np.nan
    log = open(p + "/sfincs.log", errors="replace").read(); tm = [float(re.search(k + r"\s*:\s*([\d.]+)", log)[1]) for k in ("Total time", "Time in SnapWave")]
    return n, res, tr, dict(zip(nm, pk)), dict(zip(nm, np.array(th)[np.nanargmax(np.where(np.isfinite(z), z, -99), axis=0)])), tm
if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex: O = {r[0]: r[1:] for r in ex.map(one, R)}
    hs = sorted(O["asis"][0]); print("RULE 1 | Delaware mouth faces > 11 m (max hm0) by hour")
    for n in R: print(f"{n:14s}", " ".join(f"{h}:{O[n][0][h][0]}({O[n][0][h][1]:.0f})" for h in hs if h in O[n][0]))
    print("elsewhere: faces > 11 m by hour, and the domain's highest face")
    for n in R: print(f"{n:14s}", " ".join(f"{h}:{O[n][0][h][2]}" for h in hs if h in O[n][0]), "| top", max(((r[3], h, round(r[4]), round(r[5])) for h, r in O[n][0].items())))
    print("cycling: largest energy max/min over the last 15 iterations of each call")
    for n in list(R)[1:]: print(f"{n:14s}", " ".join(f"{k / 3600:.1f}h:{max(v[-15:]) / max(min(v[-15:]), 1e-9):.2f}" + f"[{len(v)}]" for k, v in sorted(O[n][1].items()) if v))
    for lab, c in (("RULE 2 | long waves off Monmouth, line median", 7), ("RULE 4 | long waves, whole line median", 6), ("short waves off Monmouth, line median", 8)):
        print(lab)
        for n in R: print(f"{n:14s}", " ".join(f"{h}:{O[n][0][h][c]:.2f}" for h in hs if h in O[n][0]))
    print("RULE 4 | gauge peaks that move > 0.05 m against asis (m, hour of peak)"); A = O["asis"]
    for k in sorted(A[2]):
        v = {n: O[n][2].get(k, np.nan) - A[2][k] for n in list(R)[1:]}
        if max(abs(t) for t in v.values()) > .05: print(f"  {k[:34]:34s} asis {A[2][k]:.2f} @{A[3][k]:.1f}h", " ".join(f"{n} {t:+.2f}@{O[n][3][k]:.1f}h" for n, t in v.items()))
    print("RULE 6 | total s, SnapWave s:", {n: O[n][4] for n in R})
