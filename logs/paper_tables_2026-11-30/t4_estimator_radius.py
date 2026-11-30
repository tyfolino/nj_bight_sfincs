"""Table 4: HWM estimator / radius / ground-cap supplement (A4 #9, A6 F4). Read-only.

usage: python t4_estimator_radius.py <run_dir> [--refresh]

Marks: the scorer's set (USGS STN Sandy marks inside the ring, quality <= 2, n 163 on 2.0.1).
Model level at a mark: reduced from the pixels of a SQUARE window of +-round(R / 3.125 m) pixels
on the native 3.125 m floodmap (so "50 m" = a 103 m x 103 m square), wet = depth >= 0.15 m;
GROUND_CAP on = only pixels whose ground <= observed + 0.5 m are admitted. A mark with no
admitted wet pixel is scored at the window's lowest ground (never dropped).
Residual = model - observed, m NAVD88. Without-lake = minus the run's lake_outlet_blocked marks.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

import common as C  # noqa: E402


def main(run_dir, refresh=False):
    df = C.mark_table(run_dir, refresh=refresh)
    print(C.selfcheck(run_dir, df))
    s = df[df.quality <= 2].copy()
    lake = s.lake_blocked.values
    rows = []
    for est in C.ESTIMATORS:
        for rad in C.RADII:
            for cap in (True, False):
                k = f"{est}_r{int(rad)}_{'cap' if cap else 'nocap'}"
                r = s[f"res_{k}"].values
                for subset, m in (("all", np.ones(len(s), bool)), ("without_lake", ~lake)):
                    st = C.stats(r[m])
                    rows.append(dict(estimator=est, radius_m=rad, ground_cap=cap, subset=subset,
                                     n=st["n"], n_dry=int((~s[f"wet_{k}"].astype(bool).values[m]).sum()),
                                     rmse=st["rmse"], bias=st["bias"], medae=st["medae"],
                                     within25=st["w25"], within50=st["w50"],
                                     scorer=(est, rad, cap) == C.SCORER))
    t = pd.DataFrame(rows)
    od = C.out_dir(run_dir)
    t.to_csv(od / "t4_estimator_radius.csv", index=False, float_format="%.4f")
    capped = {int(r): int((s[f"ncap_r{int(r)}"] > 0).sum()) for r in C.RADII}
    changed = int((np.abs(s.res_median_r50_cap - s.res_median_r50_nocap) > 1e-4).sum())
    with open(od / "t4_estimator_radius.txt", "w") as f:
        f.write(f"Table 4 - {Path(run_dir).name}\n{C.selfcheck(run_dir, df)}\n")
        f.write("marks with >= 1 wet pixel removed by GROUND_CAP, per radius: " + str(capped) + "\n")
        f.write(f"marks whose median-50 m level changes when the cap is dropped: {changed}\n\n")
        for subset in ("all", "without_lake"):
            q = t[t.subset == subset]
            f.write(f"--- {subset} (n {int(q.n.iloc[0])}) ---\n")
            f.write("estimator radius  cap    n_dry  RMSE   bias    med|e|  <=0.25 <=0.5\n")
            for _, r in q.iterrows():
                f.write(f"{r.estimator:8s} {r.radius_m:5.0f}  {'on ' if r.ground_cap else 'off'}   {r.n_dry:4d}  "
                        f"{r.rmse:.3f} {r.bias:+.3f}  {r.medae:.3f}   {r.within25:.3f}  {r.within50:.3f}"
                        f"{'   <- scorer' if r.scorer else ''}\n")
    print((od / "t4_estimator_radius.txt").read_text())


if __name__ == "__main__":
    main(sys.argv[1], refresh="--refresh" in sys.argv)
