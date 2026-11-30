"""Table 5: the waves contribution with honest intervals (A4 #3, #11). Read-only.

usage: python t5_waves_contribution.py <waves_on_run_dir> <waves_off_run_dir> [--B 20000] [--seed 1]

HWMs: the scorer's level (median, 50 m = +-16 px square, native 3.125 m floodmap, ground cap
0.5 m, dry marks at window ground), q <= 2 marks scored in BOTH runs (n 163 on 2.0.1), both runs
self-checked against metrics.csv. Delta = statistic(waves off) - statistic(waves on); positive
dRMSE = waves help. Lake marks = the waves-on run's lake_outlet_blocked set, used for both.

Intervals (95 %, percentile, B resamples, paired: one resample feeds both runs):
  iid      marks resampled independently (what scripts/paired_hwm_bootstrap.py does);
  basin    whole basins resampled (the scorer's hwm_rules basins; ~26 blocks);
  5 km     clusters = single-linkage groups of marks within 5 km (A4's third column).
All three are conditional on ONE realisation of each waves-on run (no run-to-run noise band;
A4 #4): the block intervals widen for spatially coherent errors, not for that noise.

Gauges: every gauge with an observed, published or caught crest in both rows
(common.gauge_errors; 47 on 2.0.1), the scorer's peak errors, gauge-resampled iid bootstrap.
"""

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import common as C  # noqa: E402


def clusters(xy, h):
    from scipy.spatial import cKDTree

    t = cKDTree(xy)
    lab = -np.ones(len(xy), int)
    c = 0
    for s in range(len(xy)):
        if lab[s] >= 0:
            continue
        st = [s]
        lab[s] = c
        while st:
            i = st.pop()
            for j in t.query_ball_point(xy[i], h):
                if lab[j] < 0:
                    lab[j] = c
                    st.append(j)
        c += 1
    return lab


def rmse(r, axis=-1):
    return np.sqrt(np.mean(r**2, axis=axis))


def boot(on, off, groups, B, rng):
    """Paired bootstrap of (dRMSE, dbias, dmedAE) = off - on; groups=None -> iid marks."""
    n = len(on)
    out = np.empty((B, 3))
    if groups is None:
        for b0 in range(0, B, 2000):
            k = min(2000, B - b0)
            i = rng.integers(0, n, (k, n))
            a, o = on[i], off[i]
            out[b0:b0 + k, 0] = rmse(o) - rmse(a)
            out[b0:b0 + k, 1] = o.mean(1) - a.mean(1)
            out[b0:b0 + k, 2] = np.median(np.abs(o), 1) - np.median(np.abs(a), 1)
        return out
    ug = np.unique(groups)
    idx = [np.flatnonzero(groups == g) for g in ug]
    for b in range(B):
        pick = rng.integers(0, len(ug), len(ug))
        i = np.concatenate([idx[p] for p in pick])
        a, o = on[i], off[i]
        out[b] = (rmse(o) - rmse(a), o.mean() - a.mean(), np.median(np.abs(o)) - np.median(np.abs(a)))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("on")
    ap.add_argument("off")
    ap.add_argument("--B", type=int, default=20000)
    ap.add_argument("--seed", type=int, default=1)
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    _, dom_on, arm_on = C.run_identity(a.on)
    _, dom_off, arm_off = C.run_identity(a.off)
    if dom_on != dom_off:
        raise SystemExit(f"runs on different domains ({dom_on} / {dom_off}); not a paired comparison")
    don = C.scored(C.mark_table(a.on))
    doff = C.scored(C.mark_table(a.off))
    k = "res_median_r50_cap"
    m = don[["hwm_id", "x", "y", "basin", "obs", "lake_blocked", k]].merge(
        doff[["hwm_id", k]], on="hwm_id", suffixes=("_on", "_off"))
    if len(m) != len(don) or len(m) != len(doff):
        print(f"WARNING: mark sets differ (on {len(don)}, off {len(doff)}, common {len(m)})")
    on, off = m[f"{k}_on"].values, m[f"{k}_off"].values
    lab5 = clusters(np.c_[m.x, m.y], 5000.0)
    L = [f"Table 5 - waves contribution, {dom_on}", f"  waves on : {arm_on}", f"  waves off: {arm_off}",
         "  " + C.selfcheck(a.on, C.mark_table(a.on)), "  " + C.selfcheck(a.off, C.mark_table(a.off)),
         f"  B = {a.B}, seed {a.seed}; delta = off - on (positive dRMSE = waves help)", ""]
    rows = []
    for sub, sel in (("all", np.ones(len(m), bool)), ("without_lake", ~m.lake_blocked.values)):
        o1, o2 = on[sel], off[sel]
        so, sf = C.stats(o1), C.stats(o2)
        d = (sf["rmse"] - so["rmse"], sf["bias"] - so["bias"], sf["medae"] - so["medae"])
        grp = {"iid": None, "basin": m.basin.values[sel], "5km": lab5[sel]}
        L.append(f"--- HWMs, {sub}: n {so['n']} ({len(np.unique(grp['basin']))} basins, {len(np.unique(grp['5km']))} 5-km clusters)")
        L.append(f"  waves on : RMSE {so['rmse']:.3f} bias {so['bias']:+.3f} med|e| {so['medae']:.3f}")
        L.append(f"  waves off: RMSE {sf['rmse']:.3f} bias {sf['bias']:+.3f} med|e| {sf['medae']:.3f}")
        for gname, g in grp.items():
            bt = boot(o1, o2, g, a.B, rng)
            ci = np.percentile(bt, [2.5, 97.5], axis=0)
            L.append(f"  {gname:6s} dRMSE {d[0]:+.3f} [{ci[0, 0]:+.3f}, {ci[1, 0]:+.3f}]  dbias {d[1]:+.3f} "
                     f"[{ci[0, 1]:+.3f}, {ci[1, 1]:+.3f}]  dmed|e| {d[2]:+.3f} [{ci[0, 2]:+.3f}, {ci[1, 2]:+.3f}]")
            rows.append(dict(target="hwm", subset=sub, n=so["n"], bootstrap=gname,
                             rmse_on=so["rmse"], rmse_off=sf["rmse"], bias_on=so["bias"], bias_off=sf["bias"],
                             medae_on=so["medae"], medae_off=sf["medae"],
                             d_rmse=d[0], d_rmse_lo=ci[0, 0], d_rmse_hi=ci[1, 0],
                             d_bias=d[1], d_bias_lo=ci[0, 1], d_bias_hi=ci[1, 1],
                             d_medae=d[2], d_medae_lo=ci[0, 2], d_medae_hi=ci[1, 2]))
        L.append("")
    # per-basin mean change in modelled level (waves on - off), which does not hang on the lakes
    m["dlev"] = m[f"{k}_on"] - m[f"{k}_off"]
    pb = m.groupby("basin").agg(n=("dlev", "size"), mean_dlevel_on_minus_off=("dlev", "mean"),
                                res_on=(f"{k}_on", "mean"), res_off=(f"{k}_off", "mean"))
    L.append("per-basin mean modelled level, waves on - off (m), and mean residual on / off:")
    for b, r in pb.iterrows():
        L.append(f"  {b:26s} n {int(r.n):3d}  dlevel {r.mean_dlevel_on_minus_off:+.3f}  res on {r.res_on:+.3f} off {r.res_off:+.3f}")

    # gauges
    import os

    os.environ["NJ_DOMAIN"] = dom_on
    C.activate(a.on)
    gon = C.gauge_errors(C.metrics_row(a.on))
    goff = C.gauge_errors(C.metrics_row(a.off))
    g = gon[["name", "basis", "err"]].merge(goff[["name", "basis", "err"]], on="name", suffixes=("_on", "_off"))
    g = g[np.isfinite(g.err_on) & np.isfinite(g.err_off)].reset_index(drop=True)
    so, sf = C.stats(g.err_on), C.stats(g.err_off)
    bt = boot(g.err_on.values, g.err_off.values, None, a.B, rng)
    ci = np.percentile(bt, [2.5, 97.5], axis=0)
    L.append(f"\n--- gauges (observed / published / caught crest): n {len(g)} "
             f"(bases {g.basis_on.value_counts().to_dict()})")
    L.append(f"  waves on : RMSE {so['rmse']:.3f} bias {so['bias']:+.3f} med|e| {so['medae']:.3f} within 0.25 m {so['w25']:.0%}")
    L.append(f"  waves off: RMSE {sf['rmse']:.3f} bias {sf['bias']:+.3f} med|e| {sf['medae']:.3f} within 0.25 m {sf['w25']:.0%}")
    L.append(f"  iid    dRMSE {sf['rmse'] - so['rmse']:+.3f} [{ci[0, 0]:+.3f}, {ci[1, 0]:+.3f}]  dbias {sf['bias'] - so['bias']:+.3f} "
             f"[{ci[0, 1]:+.3f}, {ci[1, 1]:+.3f}]")
    rows.append(dict(target="gauge_peak", subset="all", n=len(g), bootstrap="iid",
                     rmse_on=so["rmse"], rmse_off=sf["rmse"], bias_on=so["bias"], bias_off=sf["bias"],
                     medae_on=so["medae"], medae_off=sf["medae"],
                     d_rmse=sf["rmse"] - so["rmse"], d_rmse_lo=ci[0, 0], d_rmse_hi=ci[1, 0],
                     d_bias=sf["bias"] - so["bias"], d_bias_lo=ci[0, 1], d_bias_hi=ci[1, 1],
                     d_medae=sf["medae"] - so["medae"], d_medae_lo=ci[0, 2], d_medae_hi=ci[1, 2]))
    od = C.out_dir(a.on)
    pd.DataFrame(rows).to_csv(od / "t5_waves_contribution.csv", index=False, float_format="%.4f")
    m.to_csv(od / "t5_per_mark.csv", index=False, float_format="%.4f")
    g.to_csv(od / "t5_per_gauge.csv", index=False, float_format="%.4f")
    (od / "t5_waves_contribution.txt").write_text("\n".join(L) + "\n")
    print("\n".join(L))


if __name__ == "__main__":
    main()
