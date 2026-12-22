#!/bin/bash
# MODEL 3.0 SANDY RUN 3 (2026-12-21): run 2's arm on nj3r_bed2012c (2012 bed rebuilt with the fixed chart rule); stage + solve + score + pair (README.md beside this file).
# Submitted afterany on rebuild.slurm: it refuses unless that job staged and registered the 2012 bed.
# fill in the steps. It carries the two guards every job here needs (CLAUDE.md §5):
#   - no halk node (late writes clobber good output);
#   - EXPECT_MD5: on the FIRST start, retry 5 min for the VS Code node's lagged writes, then
#     refuse on a mismatch; on a REQUEUE (preemption, SLURM_RESTART_COUNT > 0) check ONCE and
#     WARN-and-continue — an edit made while the job ran must not kill it (2026-11-04: job
#     63524748 lost 3.5 h to an additive edit). Keep both `|| true`s: under
#     `set -e` + pipefail a failing `md5sum -c | grep` exits the job before the next command.
# Inline this block; do not `source` it from a shared file — a sourced file is itself a
# lagged read, and an empty one skips the check silently.
# Submit from the repo root:
#   md5sum <every file the job reads> > logs/<campaign>/expected.md5
#   EXPECT_MD5=logs/<campaign>/expected.md5 sbatch logs/<campaign>/test.slurm
#SBATCH -J nj3r_run3
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -c 64
#SBATCH --mem=180G
#SBATCH -t 12:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/nj3r_bed2012c_2026-12-21/run3_%j.out
set -uo pipefail
REPO=/cache/home/tpj8/nj_bight_sfincs
cd $REPO
ENV=${NJ_TOOLCHAIN:-$HOME/nj_sandy_sfincs}/micromamba/envs/sfincs
export PATH=$ENV/bin:$PATH PYTHONPATH=$REPO NJ_ROOT=$REPO
export PROJ_LIB=$ENV/share/proj PROJ_DATA=$ENV/share/proj GDAL_DATA=$ENV/share/gdal
echo "== job=${SLURM_JOB_ID:-none} restart=${SLURM_RESTART_COUNT:-0} host=$(hostname) $(date)"
case "$(hostname)" in halk*) echo "🔴 on a halk node — refusing (CLAUDE.md §5)"; exit 3 ;; esac
if [ -n "${EXPECT_MD5:-}" ]; then
  if [ "${SLURM_RESTART_COUNT:-0}" -gt 0 ]; then
    md5sum -c --quiet "$EXPECT_MD5" >/dev/null 2>&1 || { echo "⚠️ requeue (restart=$SLURM_RESTART_COUNT): guarded files changed since submit — continuing:"; md5sum -c "$EXPECT_MD5" 2>&1 | grep -v ': OK$' || true; }
  else
    for i in $(seq 1 30); do md5sum -c --quiet "$EXPECT_MD5" && break; sleep 10; done
    md5sum -c --quiet "$EXPECT_MD5" || { md5sum -c "$EXPECT_MD5" | grep -v OK || true; echo "STALE FILES — refusing"; exit 3; }
  fi
else
  echo "🔴 no EXPECT_MD5 — refusing (the VS Code node's writes can read stale here)"; exit 3
fi
# Steps go here. Make each one idempotent (skip when its output exists): a requeue re-runs
# the script from the top.
export HDF5_USE_FILE_LOCKING=FALSE SLURM_SUBMIT_DIR=$REPO
: "${SFINCS_BIN:?export SFINCS_BIN=\$(cat hpc/production_engine.txt)}"
export NJ_DOMAIN=nj3r_bed2012c
ARM=p4-nowaves+river-iv+struct-registry2012
R=experiments/$NJ_DOMAIN/$ARM
O=logs/nj3r_bed2012c_2026-12-21/out/$ARM; mkdir -p $O
echo "engine $SFINCS_BIN  cpu: $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2)"
clean_solved() {   # a full, uninterrupted 72 h solve with the audit's WHOLE
  [ -f $R/engine.txt ] && [ -f $R/restart_history.txt ] && [ ! -d $R/restart_segments ] || return 1
  grep -q "'segments': 0" $R/restart_history.txt || return 1
  python -m nj_sfincs.premier $R 2>/dev/null | grep -q "output WHOLE" || return 1
  python - $R <<'PY'
import sys, netCDF4 as nc
for f in ("sfincs_map.nc", "sfincs_his.nc"):
    d = nc.Dataset(f"{sys.argv[1]}/{f}"); t = float(d["time"][-1])
    if abs(t - 259200.0) > 1: print(f"   {f} ends at {t} s, not 259200"); sys.exit(1)
PY
}
[ -f logs/nj3r_bed2012c_2026-12-21/ready_2012.done ] || { echo "🔴 the 2012 bed is not ready (rebuild job failed?)"; exit 4; }
python - <<'PY' || { echo "🔴 preconditions"; exit 4; }
from nj_sfincs import premier
from nj_sfincs.experiments import experiments
e = experiments()["p4-nowaves+river-iv+struct-registry2012"]
print("expected", premier.expected())
for p in (e.discharge_from, e.weir_from, e.drn_from):
    assert p.exists(), p
print("arm OK:", e.waterlevel_geodataset, e.n_waterlevel_support, e.subgrid_from)
PY
if clean_solved; then echo "== cleanly solved — skipped"
else
  [ -e $R ] && echo "== $R exists but is not a clean full solve — re-staging FRESH"
  echo "== stage $(date +%T)"
  python -u - "$ARM" > $O/stage.log 2>&1 <<'PY' || { tail -40 $O/stage.log; echo "🔴 stage"; exit 5; }
import sys
from nj_sfincs.config import BaseConfig
import run_experiments as rx
print("staged", rx.prepare_experiment(sys.argv[1], BaseConfig()))
PY
  grep -E "^\[|support|structure|sbgfile" $O/stage.log | tail -20
  python -m nj_sfincs.premier $R 2>&1 | tail -2
  for k in "sbgfile += +sfincs_subgrid.nc" "dtrstout += +21600" "snapwave += +0" "weirfile" "drnfile"; do
    grep -q -E "^$k" $R/sfincs.inp || { echo "🔴 sfincs.inp lacks '$k'"; grep -E "^(sbgfile|dtrstout|snapwave|weirfile|drnfile)" $R/sfincs.inp; exit 6; }
  done
  cmp -s $R/sfincs.weir data/nj3r_design/structures/sfincs_registry_2012-10-29_shut_nj3r.weir || { echo "🔴 staged weir"; exit 6; }
  cmp -s $R/sfincs_netsrcdisfile.nc data/nj3r_design/discharge/sfincs_netsrcdisfile_sandy_iv_nj3r.nc || { echo "🔴 staged discharge"; exit 6; }
  # the u/v prediction (~30 min on nj3r, read-only) runs BESIDE the solve; it is only compared afterwards
  ( cd $O && python $REPO/logs/walls_elizabeth_rahway_2026-11-05/engine_snap_f32.py $REPO/$R $REPO/$R/sfincs.weir > weir_predict.txt 2>&1
    grep -o "ENGINE [0-9]*" weir_predict.txt | head -1 | awk '{print $2}' > weir_predicted ) &
  echo "== solve $(date +%T)"
  bash hpc/sfincs_run.slurm $R > $O/solve.log 2>&1 || { tail -30 $O/solve.log; echo "🔴 solve"; exit 7; }
  wait || true
  clean_solved || { echo "🔴 not a clean full solve ($O/solve.log, $R/restart_history.txt)"; exit 7; }
fi
n=$(grep -o "[0-9]* structure u/v points found" $R/sfincs.log | grep -o "^[0-9]*" || true)
echo "   engine weir u/v: ${n:-none} (predicted $(cat $O/weir_predicted 2>/dev/null))"
grep -i "Total time" $R/sfincs.log || true
echo "== validate $(date +%T)"
flock experiments/$NJ_DOMAIN/.metrics.lock python run_experiments.py --experiments "$ARM" --validate-only --no-gallery > $O/validate.log 2>&1 \
  || { tail -30 $O/validate.log; echo "🔴 validate"; exit 8; }
B2=p4-nowaves+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright
echo "== tide-range flags $(date +%T)"
python scripts/tide_range_flags.py "$ARM" --vs "nj3r_bed2012b/$ARM" "nj2w_bed2012_final/$B2" || true
echo "== paired vs nj2w twin $(date +%T)"
/usr/bin/time -v python scripts/paired_hwm_bootstrap.py "$ARM" "../nj2w_bed2012_final/$B2" --by-basin > $O/paired_vs_nj2w.txt 2> $O/paired_vs_nj2w.err || tail -20 $O/paired_vs_nj2w.err
grep -A4 "^delta RMSE" $O/paired_vs_nj2w.txt || true
echo "== paired vs run 2 (old chart rule) $(date +%T)"
/usr/bin/time -v python scripts/paired_hwm_bootstrap.py "$ARM" "../nj3r_bed2012b/$ARM" --by-basin > $O/paired_vs_run2.txt 2> $O/paired_vs_run2.err || tail -20 $O/paired_vs_run2.err
grep -A4 "^delta RMSE" $O/paired_vs_run2.txt || true
grep -E "shark_river|sandy_hook_bay|newark_bay" $O/paired_vs_run2.txt || true
python - <<'PY'
import pandas as pd
A = "p4-nowaves+river-iv+struct-registry2012"
B = "p4-nowaves+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
r2 = pd.read_csv("experiments/nj3r_bed2012c/metrics.csv", index_col=0).loc[A]
r1 = pd.read_csv("experiments/nj3r_bed2012b/metrics.csv", index_col=0).loc[A]
tw = pd.read_csv("logs/nj3r_rescore_2026-12-21/rows/nj2w_bed2012_final__" + B + ".csv").iloc[0]
keys = ["hwm_n_scored", "hwm_rmse_scored_m", "hwm_bias_scored_m", "hwm_rmse_scored_excl_noted_m",
        "hwm_bias_scored_shark_river_m", "motf_csi", "motf_pod", "motf_far", "gauge_peak_err_mean_m",
        "peak_err_pub_usgs_tidal_shark_river_m", "peak_err_prefail_usgs_tidal_shark_river_m",
        "tide_mod_range_usgs_tidal_shark_river_m", "tide_obs_range_usgs_tidal_shark_river_m"]
print(pd.DataFrame({"run 3 (chart fix)": r2.reindex(keys), "run 2": r1.reindex(keys), "nj2w twin": tw.reindex(keys)}).to_string())
PY
echo "== done $(date)"
