"""Which marks carry the gammax HWM loss (reads the 12-17 pair CSVs; estimator median, radius 50 m, n 163)."""

import numpy as np
import pandas as pd

rng = np.random.default_rng(20261218)
O = "logs/snapwave_gammax_2026-12-17/out/"
RUNUP = {"6121"}  # the project's own note_kind == 'runup' among the top losers
LAKES = {
    "6122",
    "6124",
    "6130",
}  # Monmouth coastal lakes behind the beach (protocol basin monmouth_coastal_lakes)


def boot(a, b, B=20000):
    n = len(a)
    i = rng.integers(0, n, (B, n))
    d = np.sqrt((a[i] ** 2).mean(1)) - np.sqrt((b[i] ** 2).mean(1))
    return np.percentile(d, [2.5, 97.5])


for g in ["gx10", "gx06"]:
    d = pd.read_csv(O + f"pair_{g}_vs_maskflux_marks.csv", dtype={"hwm_id": str})
    d["L"] = d.res_A**2 - d.res_B**2
    tot = d.L.sum()
    pos = d.L[d.L > 0].sum()
    print(
        f"\n== {g} vs gammax 2: n {len(d)}; sum of (err_A^2 - err_B^2) = {tot:.2f} m2 (positive part {pos:.2f})"
    )
    for name, s in [
        ("6121 (runup-flagged)", RUNUP),
        ("6122+6124+6130 (coastal lakes)", LAKES),
        ("the four together", RUNUP | LAKES),
    ]:
        print(
            f"   share of the net loss on {name}: {100 * d.L[d.hwm_id.isin(s)].sum() / tot:.0f} %"
        )
    for name, drop in [
        ("all 163", set()),
        ("without 6121", RUNUP),
        ("without the four", RUNUP | LAKES),
    ]:
        m = ~d.hwm_id.isin(drop)
        a, b = d.res_A[m].values, d.res_B[m].values
        lo, hi = boot(a, b)
        print(
            f"   {name:18s} n {m.sum():3d}: RMSE {np.sqrt((a**2).mean()):.3f} vs {np.sqrt((b**2).mean()):.3f}  dRMSE {np.sqrt((a**2).mean()) - np.sqrt((b**2).mean()):+.3f} [{lo:+.3f}, {hi:+.3f}]"
            f"   MAE {np.abs(a).mean():.3f} vs {np.abs(b).mean():.3f}   median|err| {np.median(np.abs(a)):.3f} vs {np.median(np.abs(b)):.3f}   bias {a.mean():+.3f} vs {b.mean():+.3f}"
        )
    print(
        f"   per-mark change in modelled level: median {d.d.median():+.3f} m, |d| > 0.05 m at {np.sum(d.d.abs() > 0.05)} marks, > 0.10 m at {np.sum(d.d.abs() > 0.10)}"
    )
    print(
        f"   marks where |err| got smaller: {np.sum(d.res_A.abs() < d.res_B.abs())}, larger: {np.sum(d.res_A.abs() > d.res_B.abs())}"
    )
