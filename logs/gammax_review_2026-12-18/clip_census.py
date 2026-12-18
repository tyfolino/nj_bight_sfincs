"""Where the gammax clip binds (read-only, light: one time slice at a time).

    python clip_census.py <run dir> <gammax> <hour index> [<hour index> ...]

Per hour: wave faces (hm0 > 0.1 m, snapwavedepth > 0.05 m) split into AT the clip (hm0/depth >= 0.99*sqrt2*gammax)
and not. For each group: depth, face size, tp, bed slope (steepest rise to a neighbour within 1.6 face sizes),
distance to the nearest dry / inactive wave-mask face, R = sqrt(g/h)*T*slope/1.65 (Baldock decay length over the
depth-halving length; > 1 = the saturated sink cannot keep up), |fw| against the momentum cap rho*0.8*h^1.5/15."""
import sys
import netCDF4 as nc
import numpy as np
from scipy.spatial import cKDTree

run, gx = sys.argv[1], float(sys.argv[2])
z = np.load("/cache/home/tpj8/nj_bight_sfincs/logs/snapwave_score_2026-12-17/out/edges_warm.npz")
cx, cy, size = z["cx"], z["cy"], z["size"]
d = nc.Dataset(run + "/sfincs_map.nc"); d.set_auto_mask(False)
t = nc.num2date(d["time"][:], d["time"].units)
zb = d["zb"][:]; sw = d["snapwavemsk"][:]
clip = np.sqrt(2) * gx
def q(a): 
    return " ".join(f"{v:8.3f}" for v in np.nanpercentile(a, [10, 50, 90])) if len(a) else "   (none)"
for k in map(int, sys.argv[3:]):
    h = d["hm0"][k, :]; dep = d["snapwavedepth"][k, :]; tp = d["tp"][k, :]
    fw = np.hypot(d["fwx"][k, :], d["fwy"][k, :])
    good = (np.abs(h) < 1e3) & (np.abs(dep) < 1e3)
    wave = good & (h > 0.1) & (dep > 0.05)
    r = np.where(wave, h / np.maximum(dep, 1e-3), 0)
    at = wave & (r >= 0.99 * clip)
    big = at & (h > 1.0)
    dryish = (sw > 0) & (~good | (dep <= 0.011))       # wave-mask faces that are dry now
    land = (sw <= 0)
    tree_dry = cKDTree(np.c_[cx[dryish | land], cy[dryish | land]])
    wi = np.flatnonzero(wave)
    tree_w = cKDTree(np.c_[cx[wi], cy[wi]])
    print(f"\n== {run.split('/')[-1]}  {t[k]}  (map index {k})  gammax {gx}  clip hm0/h = {clip:.2f}")
    print(f"   wave faces {wave.sum()}, at clip {at.sum()} ({100*at.sum()/wave.sum():.2f} %), at clip with hm0>1 m {big.sum()};"
          f" hm0/h>1: {np.sum(r>1)}; hm0/h>0.85 (Hrms/h>0.6): {np.sum(r>0.85)}")
    rng = np.random.default_rng(1)
    groups = {"at clip": np.flatnonzero(at), "at clip, hm0>1": np.flatnonzero(big),
              "hm0/h 0.6-1.1 (near Baldock gamma)": np.flatnonzero(wave & (r > 0.6) & (r < 1.1)),
              "all wave faces h<3 m": np.flatnonzero(wave & (dep < 3))}
    print("   group                               n      | p10 p50 p90 of: depth | size | tp | slope | dist_dry/size | R | fw/fwmax | hm0")
    for name, idx in groups.items():
        if len(idx) > 40000: idx = rng.choice(idx, 40000, replace=False)
        if len(idx) == 0: print(f"   {name:34s} 0"); continue
        dd, _ = tree_dry.query(np.c_[cx[idx], cy[idx]])
        # slope: steepest bed rise to wave-face or any neighbour (use all faces w/ finite zb)
        nb = tree_w.query_ball_point(np.c_[cx[idx], cy[idx]], 1.6 * size[idx])
        slope = np.full(len(idx), np.nan); 
        for j, (i, n) in enumerate(zip(idx, nb)):
            n = wi[n]; n = n[n != i]
            if len(n):
                ds = np.hypot(cx[n] - cx[i], cy[n] - cy[i])
                slope[j] = np.max(np.abs(dep[i] - dep[n]) / ds)      # depth change per metre (includes zs slope)
        R = np.sqrt(9.81 / dep[idx]) * tp[idx] * slope / 1.65
        fwmax = 1024 * 0.8 * dep[idx] ** 1.5 / 15
        print(f"   {name:34s} {len(idx):6d} | {q(dep[idx])} | {q(size[idx])} | {q(tp[idx])} | {q(slope)} | {q(dd/size[idx])} | {q(R)} | {q(fw[idx]/fwmax)} | {q(h[idx])}")
        if name == "at clip":
            print(f"      at-clip faces: dist to dry/land <= 1.5 face sizes: {100*np.mean(dd <= 1.5*size[idx]):.0f} %, <= 3: {100*np.mean(dd <= 3*size[idx]):.0f} %;"
                  f" depth < 0.5 m: {100*np.mean(dep[idx] < 0.5):.0f} %, < 1 m: {100*np.mean(dep[idx] < 1):.0f} %; tp > 8 s: {100*np.mean(tp[idx] > 8):.0f} %; R > 1: {100*np.nanmean(R > 1):.0f} %; zb > 0 (above NAVD88 0): {100*np.mean(zb[idx] > 0):.0f} %")
            print(f"      size counts: " + ", ".join(f"{s:.0f} m: {c}" for s, c in zip(*np.unique(np.round(size[idx] / 12.5) * 12.5, return_counts=True))))
