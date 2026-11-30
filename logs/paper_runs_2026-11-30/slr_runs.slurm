#!/bin/bash
# THE PAPER'S SLR LADDER on the final 2026 bed (2026-11-30, agent FR; paper audit A5 "recommended design", user D3).
# 6-task array, one rung per task: calm 32-day tide (10-12 -> 11-13, 2.5 d spin-up) + s above the 1983-2001 epoch,
# boundary B (NOAA tide at the Hell Gate / Hudson cuts), today's normal-weather weir, base flow on the five sources with
# median flow >= 5 m3/s, zs hourly + zsmax in 3 h blocks. The six arms differ ONLY in s (tests/test_paper_runs.py).
#   task 0: 0 (validation vs NOAA / VDatum, same epoch)  1: 0.233 STAP-2026  2: 0.459 STAP 2050  3: 0.61 (+2 ft)
#   task 4: 0.939 STAP 2100 SSP2-4.5  5: 1.22 (+4 ft)
# Steps: registry check (differs from rung 0 only in calm offset / boundary / level) -> stage -> checks (audit OK,
# boundary file - p000 = s, base flow = the five rivers, weir == the normal-weather file, predicted engine weir u/v)
# -> solve (64 threads; calm, waves / rain / wind off: a preemption RESUMES — mm-level, CLAUDE.md §4) -> audit WHOLE
# -> engine weir u/v vs predicted (WARN). No map products here: the MHHW / spring-tide maps follow the paper's SLR
# pipeline once it is fixed (A5: model-surface bathtub, no de-noise), run after on a holder.
# Submit from the repo root, after the beds agent's build:
#   EXPECT_MD5=logs/paper_runs_2026-11-30/expected.md5 sbatch logs/paper_runs_2026-11-30/slr_runs.slurm
#SBATCH -J paper_slr
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH --constraint=emeraldrapids
#SBATCH --array=0-5
#SBATCH -N 1
#SBATCH -c 64
#SBATCH --mem=220G
#SBATCH -t 30:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/paper_runs_2026-11-30/job/slr_%A_%a.out
set -uo pipefail
REPO=/cache/home/tpj8/nj_bight_sfincs
cd $REPO
ENV=${NJ_TOOLCHAIN:-$HOME/nj_sandy_sfincs}/micromamba/envs/sfincs
export PATH=$ENV/bin:$PATH PYTHONPATH=$REPO NJ_ROOT=$REPO
export PROJ_LIB=$ENV/share/proj PROJ_DATA=$ENV/share/proj GDAL_DATA=$ENV/share/gdal
export HDF5_USE_FILE_LOCKING=FALSE
export SLURM_SUBMIT_DIR=$REPO
TASK=${SLURM_ARRAY_TASK_ID:-0}
echo "== job=${SLURM_JOB_ID:-none} task=$TASK restart=${SLURM_RESTART_COUNT:-0} host=$(hostname) $(date)"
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
export SFINCS_BIN=$(cat $REPO/hpc/production_engine.txt)
unset SFINCS_SIF NJ_SWOMP_WAVEFRONT
[ -x "$SFINCS_BIN" ] || { echo "🔴 SFINCS_BIN=$SFINCS_BIN not executable"; exit 2; }

L=logs/paper_runs_2026-11-30
export NJ_DOMAIN=nj2w_bed2026_final
TAGS=(0ft stap2026 stap2050 2ft stap2100ssp245 4ft)
RUNG=${TAGS[$TASK]}
ARM=river-baseflow5+tide-$RUNG-noaacuts+weir-normalweather
REF=river-baseflow5+tide-0ft-noaacuts+weir-normalweather
R=experiments/$NJ_DOMAIN/$ARM
OA=$L/out/$NJ_DOMAIN/$ARM; mkdir -p $OA $L/job
step() { echo "== $1 $(date)"; /usr/bin/time -f "   $1: %e s  maxRSS %M KB" "${@:2}"; local rc=$?; [ "$rc" -eq 0 ] || echo "🔴 $1 exit $rc"; return $rc; }
solved() {   # reaches tstop (32 d = 2764800 s) with the audit's WHOLE; a calm resume is accepted (stitched)
  [ -f $R/engine.txt ] && [ ! -d $R/restart_segments ] || return 1
  python -m nj_sfincs.premier $R 2>/dev/null | grep -q "output WHOLE" || return 1
  python - $R <<'PY'
import sys, netCDF4 as nc
d = nc.Dataset(f"{sys.argv[1]}/sfincs_map.nc"); t = float(d["time"][-1])
sys.exit(0 if abs(t - 2764800.0) <= 1 else 1)
PY
}
echo "######## $NJ_DOMAIN / $ARM"
python - "$ARM" "$REF" > $OA/registry.txt 2>&1 <<'PY' || { cat $OA/registry.txt; echo "🔴 registry check failed"; exit 1; }
import sys
from nj_sfincs.experiments import experiments, BIGRIVERS_CSV, _NJ2_NW_WEIR
x = experiments("nj2w_bed2026_final"); e, r = x[sys.argv[1]], x[sys.argv[2]]
d = {k for k in e.__dataclass_fields__ if k not in ("name", "description") and getattr(e, k) != getattr(r, k)}
assert d <= {"calm"}, sorted(d)
dc = {k for k in e.calm.__dataclass_fields__ if getattr(e.calm, k) != getattr(r.calm, k)}
assert dc <= {"offset_m", "boundary", "level_m"}, sorted(dc)
assert e.calm.baseflow == str(BIGRIVERS_CSV) and e.weir_from == _NJ2_NW_WEIR
print("OFFSET", e.calm.offset_m); print("BND", e.calm.boundary); print("WEIR", e.weir_from)
print(f"   registered; differs from the 0 rung in {sorted(dc)} only (s = {e.calm.offset_m})")
PY
tail -1 $OA/registry.txt
S=$(awk '$1=="OFFSET"{print $2}' $OA/registry.txt); BND=$(awk '$1=="BND"{print $2}' $OA/registry.txt); WEIR=$(awk '$1=="WEIR"{print $2}' $OA/registry.txt)

if solved; then
  echo "== solved — skipped"
else
  if [ -e $R ] && [ "${SLURM_RESTART_COUNT:-0}" -gt 0 ] && [ -f $R/sfincs.log ] && ls $R/sfincs.*.rst >/dev/null 2>&1; then
    echo "== requeue with restart files: resuming (calm run; mm-level, CLAUDE.md §4)"
  else
    [ -e $R ] && echo "== $R exists but is not solved — re-staging FRESH"
    step stage python -u - "$ARM" > $OA/stage.log 2>&1 <<'PY' || { tail -30 $OA/stage.log; exit 1; }
import sys
from nj_sfincs.config import BaseConfig
import run_experiments as rx
print("staged", rx.prepare_experiment(sys.argv[1], BaseConfig()))
PY
    python -m nj_sfincs.premier $R > $OA/staged_audit.txt 2>&1
    grep -E "^ +OK " $OA/staged_audit.txt | grep -qF "/$ARM " || { echo "🔴 staged dir has no OK audit line"; exit 1; }
    grep -q -E "^dtrstout += +21600" $R/sfincs.inp || { echo "🔴 dtrstout not 21600"; exit 1; }
    grep -q -E "^snapwave += +1" $R/sfincs.inp && { echo "🔴 snapwave on in a calm arm"; exit 1; }
    cmp -s $R/sfincs.weir $WEIR || { echo "🔴 staged sfincs.weir != $WEIR"; exit 1; }
    python - $R "$S" "$L" > $OA/staged_checks.txt 2>&1 <<'PY' || { cat $OA/staged_checks.txt; echo "🔴 staged checks failed"; exit 1; }
import sys
import numpy as np, pandas as pd, xarray as xr
from nj_sfincs.experiments import BIGRIVERS_CSV, SLR_PAPER_TIDE_DIR
R, s = sys.argv[1], float(sys.argv[2])
b = xr.open_dataset(f"{R}/sfincs_netbndbzsbzifile.nc"); b0 = xr.open_dataset(
    SLR_PAPER_TIDE_DIR / "sfincs_netbndbzsbzifile_tide_noaacuts_nj2_p000.nc")
dz = (b.zs - b0.zs).values
assert np.allclose(dz, s, atol=1e-9, rtol=0), (np.nanmin(dz), np.nanmax(dz))
print(f"   boundary = p000 + {s} m at all {b.sizes['stations']} points, {b.sizes['time']} steps")
q = xr.open_dataset(f"{R}/sfincs_netsrcdisfile.nc").discharge.values
big = pd.read_csv(BIGRIVERS_CSV)
on = np.flatnonzero(np.abs(q).max(0) > 0)
assert set(on) == set(big.index[big.q_used > 0]), (on, list(big.index[big.q_used > 0]))
print(f"   base flow on {len(on)} sources: {list(big.site[on])}, {q.max(0)[on].round(2).tolist()} m3/s")
PY
    cat $OA/staged_checks.txt
    python logs/walls_elizabeth_rahway_2026-11-05/engine_snap_f32.py $R $R/sfincs.weir > $OA/weir_predict.txt 2>&1
    grep -o "ENGINE [0-9]*" $OA/weir_predict.txt | head -1 | awk '{print $2}' > $OA/weir_predicted
    echo "   predicted engine weir u/v: $(cat $OA/weir_predicted)"
  fi
  step solve bash hpc/sfincs_run.slurm $R > $OA/solve.log 2>&1 || exit 1
  solved || { echo "🔴 not solved to tstop (read $OA/solve.log)"; exit 1; }
fi
n=$(grep -o "[0-9]* structure u/v points found" $R/sfincs.log | grep -o "^[0-9]*")
echo "   engine weir u/v: ${n:-none} (predicted $(cat $OA/weir_predicted 2>/dev/null))"
[ "${n:-0}" = "$(cat $OA/weir_predicted 2>/dev/null)" ] || echo "⚠️ weir u/v differs from the prediction — read it (CLAUDE.md §5)"
python -m nj_sfincs.premier $R > $OA/audit.txt 2>&1; tail -1 $OA/audit.txt
cat $R/restart_history.txt 2>/dev/null | tail -3
grep -E "^(label|host|job_id|restart_count|threads|cpu_model|repo_commit|repo_dirty)" $R/engine.txt
date > $OA/done
echo "== done $(date)"
