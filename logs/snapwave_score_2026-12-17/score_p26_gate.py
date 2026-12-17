"""p26 keys for one finished run — copy of logs/scoring_protocol_2026-11-30/score_p26.py (2026-11-30) for runs
with NO published metrics.csv row (engine-gate dirs, 2026-12-17): the self-check is skipped when the run's parent
has no metrics.csv or no row for it. Everything else is unchanged.

    NJ_DOMAIN=<domain> python logs/scoring_protocol_2026-11-30/score_p26.py <run_dir> <out.json>

Runs the same functions ``validate.evaluate`` runs (minus the tide and FA-decomposition steps,
which carry no p26 key), on the run's existing native floodmap cache — refused unless that
cache is fresh, so nothing in the run dir is written. Then self-checks every key the run's
metrics.csv row also holds.
"""

import json
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from nj_sfincs.validate import core, metrics, protocol
from nj_sfincs.validate.snapwave_log import convergence_keys

run = Path(sys.argv[1]).resolve()
out = Path(sys.argv[2])
fm = run / "floodmap_hmax_lev3.tif"
assert core.floodmap_cache_fresh(run, fm), f"{fm} not fresh: would re-downscale INTO the run dir"
t0 = time.time()
mod, da_hmax, da_dep = core.load_floodmap(run, need_model=True)
print(f"floodmap loaded {time.time() - t0:.0f} s", flush=True)
row = {"floodmap": da_hmax.attrs.get("floodmap")}
row.update(convergence_keys(run))
row.update(metrics.gauge_peak_metrics(mod, run))
print("gauges done", flush=True)
row.update(metrics.hwm_metrics(da_hmax, da_dep, model_dir=run))
print("hwm done", flush=True)
row.update(metrics.motf_metrics(da_hmax, da_dep, run))
print("motf done", flush=True)
if protocol.applies():
    row.update(protocol.gauge_keys(row))

# self-check against the published row
mfile = run.parent / "metrics.csv"
m = pd.read_csv(mfile, index_col=0) if mfile.is_file() else pd.DataFrame()
if run.name not in m.index:
    row["selfcheck_n_keys_compared"] = 0
    row["selfcheck_diffs"] = "no published row (engine-gate dir)"
    out.write_text(json.dumps({"run": str(run), "row": row}, indent=1, default=str))
    print("self-check: skipped (no published row)", flush=True)
    print({k: v for k, v in row.items() if k.startswith(("p26_", "snapwave_conv_"))})
    sys.exit(0)
pub = m.loc[run.name]
if isinstance(pub, pd.DataFrame):
    pub = pub.iloc[-1]
diffs = {}
for k, v in row.items():
    if k.startswith(("p26_", "snapwave_conv_")) or k not in pub.index:
        continue
    try:
        a, b = float(v), float(pub[k])
    except (TypeError, ValueError):
        if str(v) != str(pub[k]):
            diffs[k] = f"{v!r} vs published {pub[k]!r}"
        continue
    if np.isnan(a) and np.isnan(b):
        continue
    if not (abs(a - b) <= 5e-5 * max(1.0, abs(b))):
        diffs[k] = f"{a!r} vs published {b!r}"
n_cmp = sum(
    1 for k in row if not k.startswith(("p26_", "snapwave_conv_")) and k in pub.index
)
row["selfcheck_n_keys_compared"] = n_cmp
row["selfcheck_n_keys_differ_gt_5e-5"] = len(diffs)
row["selfcheck_diffs"] = diffs
out.write_text(json.dumps({"run": str(run), "row": row}, indent=1, default=str))
print(f"self-check: {n_cmp} keys compared, {len(diffs)} differ", flush=True)
for k, v in list(diffs.items())[:30]:
    print("  DIFF", k, v)
print({k: v for k, v in row.items() if k.startswith(("p26_", "snapwave_conv_"))})
