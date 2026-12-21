#!/bin/bash
# Skeleton for a NEW job script (a campaign's logs/<campaign>/test.slurm): copy it, then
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
#SBATCH -J nj3r_tide
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -c 64
#SBATCH --mem=180G
#SBATCH -t 20:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/nj3r_tide_2026-12-21/tide_%j.out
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
# Model 3.0 TIDE-ONLY (calm) on nj3r_bed2012b — the paper 0 ft rung recipe (logs/paper_runs_2026-11-30/slr_runs.slurm)
export HDF5_USE_FILE_LOCKING=FALSE SLURM_SUBMIT_DIR=$REPO
: "${SFINCS_BIN:?export SFINCS_BIN=\$(cat hpc/production_engine.txt)}"
export NJ_DOMAIN=nj3r_bed2012b
L=logs/nj3r_tide_2026-12-21
ARM=river-baseflow5+struct-registry2012+tide-0ft-noaacuts+weir-normalweather
R=experiments/$NJ_DOMAIN/$ARM
OA=$L/out; mkdir -p $OA
TIDE=/scratch/tpj8/nj_bight_sfincs_data/modern_2026/derived/tide/nj3r/sfincs_netbndbzsbzifile_tide_noaacuts_nj3r_p000.nc
WEIR=data/nj3r_design/structures/sfincs_registry_2012-10-29_open_nj3r.weir
BF=data/nj3r_design/baseflow/baseflow_normalweather_bigrivers_nj3r.csv
echo "engine $SFINCS_BIN  cpu: $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2)"
echo "33aae3410b86095bdd4ed0514d123cba  $TIDE" | md5sum -c --quiet || { echo "🔴 tide file changed"; exit 2; }
step() { echo "== $1 $(date +%T)"; /usr/bin/time -f "   $1: %e s  maxRSS %M KB" "${@:2}"; local rc=$?; [ "$rc" -eq 0 ] || echo "🔴 $1 exit $rc"; return $rc; }
solved() {   # reaches tstop (32 d = 2764800 s) with the audit's WHOLE; a calm resume is accepted (stitched, mm-level)
  [ -f $R/engine.txt ] && [ ! -d $R/restart_segments ] || return 1
  python -m nj_sfincs.premier $R 2>/dev/null | grep -q "output WHOLE" || return 1
  python - $R <<'PY'
import sys, netCDF4 as nc
d = nc.Dataset(f"{sys.argv[1]}/sfincs_map.nc"); t = float(d["time"][-1])
sys.exit(0 if abs(t - 2764800.0) <= 1 else 1)
PY
}
if solved; then echo "== solved — skipped"
else
  if [ -e $R ] && [ "${SLURM_RESTART_COUNT:-0}" -gt 0 ] && [ -f $R/sfincs.log ] && ls $R/sfincs.*.rst >/dev/null 2>&1; then
    echo "== requeue with restart files: resuming (calm run; mm-level, CLAUDE.md §4)"
  else
    [ -e $R ] && echo "== $R exists but is not solved — re-staging FRESH"
    step stage python -u - "$ARM" > $OA/stage.log 2>&1 <<'PY' || { tail -30 $OA/stage.log; exit 5; }
import sys
from nj_sfincs.config import BaseConfig
import run_experiments as rx
print("staged", rx.prepare_experiment(sys.argv[1], BaseConfig()))
PY
    grep -E "^\[|calm|baseflow|tide" $OA/stage.log | tail -15
    python -m nj_sfincs.premier $R > $OA/staged_audit.txt 2>&1; tail -2 $OA/staged_audit.txt
    grep -q -E "^dtrstout += +21600" $R/sfincs.inp || { echo "🔴 dtrstout not 21600"; exit 6; }
    grep -q -E "^snapwave += +1" $R/sfincs.inp && { echo "🔴 snapwave on in a calm arm"; exit 6; }
    grep -q -E "^(netamprfile|netamuamvfile|netampfile)" $R/sfincs.inp && { echo "🔴 meteo in a calm arm"; exit 6; }
    cmp -s $R/sfincs.weir $WEIR || { echo "🔴 staged sfincs.weir != $WEIR"; exit 6; }
    python - $R $TIDE $BF > $OA/staged_checks.txt 2>&1 <<'PY' || { cat $OA/staged_checks.txt; echo "🔴 staged checks"; exit 6; }
import sys
import numpy as np, pandas as pd, xarray as xr
R, T, BF = sys.argv[1:4]
b = xr.open_dataset(f"{R}/sfincs_netbndbzsbzifile.nc"); b0 = xr.open_dataset(T)
assert np.allclose(b.zs.values, b0.zs.values, atol=1e-9, rtol=0)
print(f"   boundary = p000 at all {b.sizes['stations']} points, {b.sizes['time']} steps")
q = xr.open_dataset(f"{R}/sfincs_netsrcdisfile.nc").discharge.values
big = pd.read_csv(BF)
on = np.flatnonzero(np.abs(q).max(0) > 0)
assert set(on) == set(big.index[big.q_used > 0]), (on, list(big.index[big.q_used > 0]))
print(f"   base flow on {len(on)} sources: {list(big.site[on])}, {q.max(0)[on].round(2).tolist()} m3/s")
inp = open(f"{R}/sfincs.inp").read()
for k in ("tref", "tstart", "tstop", "zsini", "baro", "tspinup", "dtmapout", "dtmaxout", "inifile"):
    print("  ", [l for l in inp.splitlines() if l.split("=")[0].strip() == k])
PY
    cat $OA/staged_checks.txt
    step weir_predict python logs/walls_elizabeth_rahway_2026-11-05/engine_snap_f32.py $R $R/sfincs.weir > $OA/weir_predict.txt 2>&1
    grep -o "ENGINE [0-9]*" $OA/weir_predict.txt | head -1 | awk '{print $2}' > $OA/weir_predicted
    echo "   predicted engine weir u/v: $(cat $OA/weir_predicted)"
  fi
  step solve bash hpc/sfincs_run.slurm $R > $OA/solve.log 2>&1 || { tail -30 $OA/solve.log; exit 7; }
  solved || { echo "🔴 not solved to tstop (read $OA/solve.log)"; exit 7; }
fi
n=$(grep -o "[0-9]* structure u/v points found" $R/sfincs.log | grep -o "^[0-9]*" || true)
echo "   engine weir u/v: ${n:-none} (predicted $(cat $OA/weir_predicted 2>/dev/null))"
[ "${n:-0}" = "$(cat $OA/weir_predicted 2>/dev/null)" ] || echo "⚠️ weir u/v differs from the prediction — read it (CLAUDE.md §5)"
python -m nj_sfincs.premier $R > $OA/audit.txt 2>&1; tail -1 $OA/audit.txt
cat $R/restart_history.txt 2>/dev/null | tail -3
grep -i "Total time" $R/sfincs.log || true
date > $OA/done
echo "== done $(date)"
