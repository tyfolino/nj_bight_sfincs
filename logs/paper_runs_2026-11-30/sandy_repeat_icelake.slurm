#!/bin/bash
# The CROSS-CPU EXACT REPEAT of the paper premier (2026-11-30, agent FR; paper audit A3 F5): the premier, byte for
# byte under the name `null-repeat+…` (nj2w_bed2012_final), solved at 16 THREADS on an ICELAKE node, while the
# premier itself runs at 64 threads on emeraldrapids (sandy_runs.slurm lane 0). One run closes three gaps: an exact
# repeat on nj2 / 2.0.x, cross-CPU identity of the swomp-2 engine, and 16 vs 64 threads.
#   registry check (identical to the premier bar the name) -> stage -> checks -> solve (16 threads) -> clean full
#   solve -> marker -> wait for the premier (up to 12 h, polling its done marker) -> byte compare every variable of
#   sfincs_map.nc + sfincs_his.nc (logs/snapwave_fullrun_2026-11-01/fullrun_compare.py; exit 0 = bit-identical).
#   NOT validated when identical (its scores are the premier's); validated when it differs.
# Submit from the repo root together with sandy_runs.slurm (same expected.md5):
#   EXPECT_MD5=logs/paper_runs_2026-11-30/expected.md5 sbatch logs/paper_runs_2026-11-30/sandy_repeat_icelake.slurm
#SBATCH -J paper_repeat
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH --constraint=icelake
#SBATCH -N 1
#SBATCH -c 16
#SBATCH --mem=160G
#SBATCH -t 36:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/paper_runs_2026-11-30/job/repeat_%j.out
set -uo pipefail
REPO=/cache/home/tpj8/nj_bight_sfincs
cd $REPO
ENV=${NJ_TOOLCHAIN:-$HOME/nj_sandy_sfincs}/micromamba/envs/sfincs
export PATH=$ENV/bin:$PATH PYTHONPATH=$REPO NJ_ROOT=$REPO
export PROJ_LIB=$ENV/share/proj PROJ_DATA=$ENV/share/proj GDAL_DATA=$ENV/share/gdal
export HDF5_USE_FILE_LOCKING=FALSE
export SLURM_SUBMIT_DIR=$REPO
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
export SFINCS_BIN=$(cat $REPO/hpc/production_engine.txt)
unset SFINCS_SIF NJ_SWOMP_WAVEFRONT
[ -x "$SFINCS_BIN" ] || { echo "🔴 SFINCS_BIN=$SFINCS_BIN not executable"; exit 2; }
CPU=$(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2)
echo "engine bin:$SFINCS_BIN  cpu:$CPU  threads ${SLURM_CPUS_PER_TASK:-?}"
grep -q "6538Y" /proc/cpuinfo && { echo "🔴 this is the premier's CPU type (emeraldrapids) — the test needs the other one"; exit 2; }

L=logs/paper_runs_2026-11-30
O=$L/out; mkdir -p $O $L/job
export NJ_DOMAIN=nj2w_bed2012_final
S12=struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright
P12=p4-premier+river-iv+$S12
ARM=null-repeat+$P12
R=experiments/$NJ_DOMAIN/$ARM; P=experiments/$NJ_DOMAIN/$P12
OA=$O/$NJ_DOMAIN/$ARM; OP=$O/$NJ_DOMAIN/$P12; mkdir -p $OA
step() { echo "== $1 $(date)"; /usr/bin/time -f "   $1: %e s  maxRSS %M KB" "${@:2}"; local rc=$?; [ "$rc" -eq 0 ] || echo "🔴 $1 exit $rc"; return $rc; }
clean_solved() {
  local R=$1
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

python - "$ARM" "$P12" <<'PY' || { echo "🔴 registry check failed"; exit 1; }
import sys
from nj_sfincs.experiments import experiments, HAS_DISCHARGE_FROM
assert HAS_DISCHARGE_FROM
x = experiments("nj2w_bed2012_final"); e, p = x[sys.argv[1]], x[sys.argv[2]]
d = {k for k in e.__dataclass_fields__ if k not in ("name", "description") and getattr(e, k) != getattr(p, k)}
assert d == set(), sorted(d)
print("   registered; identical to the premier bar the name")
PY

if clean_solved $R; then
  echo "== cleanly solved — skipped"
else
  [ -e $R ] && echo "== $R exists but is not a clean full solve — re-staging FRESH"
  step stage python -u - "$ARM" > $OA/stage.log 2>&1 <<'PY' || { tail -30 $OA/stage.log; exit 1; }
import sys
from nj_sfincs.config import BaseConfig
import run_experiments as rx
print("staged", rx.prepare_experiment(sys.argv[1], BaseConfig()))
PY
  python -m nj_sfincs.premier $R > $OA/staged_audit.txt 2>&1
  grep -E "^ +OK " $OA/staged_audit.txt | grep -qF "/$ARM " || { echo "🔴 staged dir has no OK audit line"; exit 1; }
  grep -q -E "^dtrstout += +21600" $R/sfincs.inp && grep -q -E "^snapwave += +1" $R/sfincs.inp || { echo "🔴 inp"; exit 1; }
  step solve bash hpc/sfincs_run.slurm $R > $OA/solve.log 2>&1 || exit 1
  clean_solved $R || { echo "🔴 not a clean full solve"; exit 1; }
fi
date > $O/repeat_solved
grep -E "^(label|host|threads|cpu_model|swomp_wavefront_log)" $R/engine.txt
# inputs as staged must equal the premier's (a difference here would void the test, not the engine)
if [ -f $OP/done ]; then
  for f in sfincs.inp sfincs.weir sfincs.drn sfincs.wvm sfincs_netsrcdisfile.nc sfincs_netbndbzsbzifile.nc sfincs_netamuv.nc \
           sfincs_netamp.nc sfincs_netampr.nc snapwave.bnd snapwave.bhs snapwave.btp snapwave.bwd snapwave.bds sfincs.nc sfincs_subgrid.nc; do
    [ -f $R/$f ] || continue; cmp -s $R/$f $P/$f && echo "   input $f: identical" || echo "   input $f: DIFFERS"
  done | tee $OA/inputs_vs_premier.txt
fi
for i in $(seq 1 72); do [ -f $OP/done ] && break; [ -f $O/repeat_compare.done ] && break; echo "   waiting for the premier ($i/72) $(date)"; sleep 600; done
if [ -f $O/repeat_compare.done ]; then echo "== compared by lane 0 already"; cat $O/repeat_compare.txt | tail -20; exit 0; fi
[ -f $OP/done ] || { echo "⚠️ premier not done after 12 h — lane 0 of sandy_runs.slurm compares when it finishes"; exit 0; }
python $REPO/logs/snapwave_fullrun_2026-11-01/fullrun_compare.py $P $R $O/repeat_compare.json > $O/repeat_compare.txt 2>&1
rc=$?; date > $O/repeat_compare.done
echo "== cross-CPU repeat byte compare exit $rc (0 = bit-identical)"; tail -20 $O/repeat_compare.txt
if [ $rc -ne 0 ]; then
  echo "== NOT identical: validating the repeat so its scores can be read as one more null member"
  flock experiments/$NJ_DOMAIN/.metrics.lock python run_experiments.py --experiments "$ARM" --validate-only --no-gallery > $OA/validate.log 2>&1
fi
echo "== done $(date)"
