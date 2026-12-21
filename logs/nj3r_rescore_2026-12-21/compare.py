"""nj3r first run vs its nj2w twin, both re-scored on the fixed north-up grid -> compare.md.

Also shows the nj2w PUBLISHED row, so the fix's own effect on a 2.0 run is visible.
"""

from pathlib import Path

import pandas as pd

HERE = Path(__file__).resolve().parent
A = "p4-nowaves+river-iv+struct-registry2012"
B = "p4-nowaves+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
# nj3r from its metrics.csv row (step 1b): step 1a's rows file was scored before the
# off-map MOTF rule (metrics.py, 2026-12-21 09:xx) landed; 1b and step 2 run the same code.
a = pd.read_csv("experiments/nj3r_bed2012/metrics.csv", index_col=0).loc[A]
b = pd.read_csv(HERE / f"rows/nj2w_bed2012_final__{B}.csv").iloc[0]
pub = pd.read_csv("experiments/nj2w_bed2012_final/metrics.csv", index_col=0).loc[B]
keys = [
    "floodmap", "hwm_n_scored", "hwm_n_dry_scored", "hwm_rmse_scored_m",
    "hwm_bias_scored_m", "hwm_within0.5_scored", "hwm_n_scored_excl_noted",
    "hwm_rmse_scored_excl_noted_m", "hwm_bias_scored_excl_noted_m",
    "motf_csi", "motf_pod", "motf_far", "motf_km2_unsimulated", "motf_km2_off_map",
    "motf_km2_excluded_boxes", "gauge_peak_err_mean_m",
]
rows = []
for k in keys:
    rows.append((k, a.get(k), b.get(k), pub.get(k)))
df = pd.DataFrame(rows, columns=["key", "nj3r (fixed)", "nj2w (fixed)", "nj2w published"])
regions = sorted(
    {c[len("hwm_n_scored_"):] for c in a.index if c.startswith("hwm_n_scored_")}
    - {"excl_noted", "excl_lake_blocked"}
)
reg = []
for r in regions:
    reg.append((
        r, a.get(f"hwm_n_scored_{r}"), a.get(f"hwm_bias_scored_{r}_m"),
        a.get(f"hwm_rmse_scored_{r}_m"), b.get(f"hwm_n_scored_{r}"),
        b.get(f"hwm_bias_scored_{r}_m"), b.get(f"hwm_rmse_scored_{r}_m"),
    ))
rg = pd.DataFrame(reg, columns=["region", "n A", "bias A", "rmse A", "n B", "bias B", "rmse B"])
txt = (
    "# nj3r first run vs nj2w twin (fixed north-up grid; HWM = median, 50 m, _scored keys)\n\n"
    + df.to_string(index=False, float_format=lambda v: f"{v:.3f}")
    + "\n\n## by region (A = nj3r, B = nj2w, both fixed)\n\n"
    + rg.to_string(index=False, float_format=lambda v: f"{v:.3f}")
    + "\n"
)
(HERE / "compare.md").write_text(txt)
print(txt)
