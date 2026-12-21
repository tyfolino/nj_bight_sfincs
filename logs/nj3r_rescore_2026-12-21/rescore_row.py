"""Re-score ONE finished run with the fixed north-up grid, writing the row ELSEWHERE.

    NJ_DOMAIN=<domain> python logs/nj3r_rescore_2026-12-21/rescore_row.py <arm>

Reads the run dir's own floodmap cache (refuses if it is stale: a stale cache would be
re-downscaled INTO the run dir) and writes nothing there; gallery tif not written. The row
goes to rows/<domain>__<arm>.csv beside this file (atomic); the published metrics.csv row
is left as it is (flag, never delete).
"""

from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import pandas as pd

import nj_sfincs  # noqa: F401  (pyproj before hydromt_sfincs)
from nj_sfincs import domain, premier, provenance, validate
from nj_sfincs.config import exp_root
from nj_sfincs.validate import core

HERE = Path(__file__).resolve().parent


def main(arm: str) -> int:
    dom = domain.active().name
    run = exp_root() / arm
    whole, why = premier.output_complete(run)
    if whole is not True:
        print(f"[{dom}/{arm}] output not WHOLE ({whole}): {why}")
        return 2
    premier.assert_sealed_domain(run, context="north-up fix re-score")
    fm = run / "floodmap_hmax_lev3.tif"
    if not core.floodmap_cache_fresh(run, fm):
        print(f"[{dom}/{arm}] floodmap cache stale — refusing (would write the run dir)")
        return 2
    t0 = time.time()
    row = validate.evaluate(run, floodmap_fn=fm)
    row.update(
        domain=dom,
        arm=arm,
        engine=provenance.engine_label(run),
        rescore_seconds=round(time.time() - t0, 1),
    )
    for k in [k for k in row if k.endswith("_error")]:
        print(f"  !! {k}: {row[k]}")
    out = HERE / "rows" / f"{dom}__{arm}.csv"
    tmp = out.with_suffix(".partial.csv")
    pd.DataFrame([row]).to_csv(tmp, index=False)
    os.replace(tmp, out)
    print(
        f"[{dom}/{arm}] done in {row['rescore_seconds']} s: HWM n {row.get('hwm_n_scored')} "
        f"RMSE {row.get('hwm_rmse_scored_m')} bias {row.get('hwm_bias_scored_m')}; "
        f"CSI {row.get('motf_csi')} -> {out}"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
