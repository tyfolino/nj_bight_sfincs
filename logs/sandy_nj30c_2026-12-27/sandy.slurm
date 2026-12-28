#!/bin/bash
# Sandy, waves OFF, on nj30 (2012 bed) + ocean line shore end moved 3 km + levels interpolated along the line + Fairmount Dam (flow number 1.2). README.md beside this file.
# The run dir is staged already and sits OUTSIDE experiments/: nothing is registered or frozen by this job.
#SBATCH -J sandy_nj30c
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -c 64
#SBATCH --mem=180G
#SBATCH -t 10:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/sandy_nj30c_2026-12-27/sandy_%j.out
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
  echo "🔴 no EXPECT_MD5 — refusing"; exit 3
fi
export HDF5_USE_FILE_LOCKING=FALSE SLURM_SUBMIT_DIR=$REPO NJ_DOMAIN=nj3r_bed2012c   # the domain only names the gauges
: "${SFINCS_BIN:?export SFINCS_BIN=\$(cat hpc/production_engine.txt)}"
H=logs/sandy_nj30c_2026-12-27
ARM=p4-nowaves+river-iv+struct-registry2012-fairmount
D=/scratch/tpj8/sandy_nj30c_2026-12-27/$ARM
whole() { python - "$D" <<'PY'
import sys, netCDF4 as nc
for f in ("sfincs_map.nc", "sfincs_his.nc"):
    t = float(nc.Dataset(f"{sys.argv[1]}/{f}")["time"][-1])
    if abs(t - 259200.0) > 1: sys.exit(f"{f} ends at {t} s, not 259200")
PY
}
if [ -f $D/engine.txt ] && whole; then echo "== already solved"
else
  echo "== solve $(date +%T)"
  bash hpc/sfincs_run.slurm $D > $H/solve_$SLURM_JOB_ID.log 2>&1 || { tail -30 $H/solve_$SLURM_JOB_ID.log; echo "🔴 solve"; exit 7; }
  whole || { echo "🔴 the output does not reach hour 72"; exit 7; }
fi
cat $D/restart_history.txt
echo "levee links: $(grep -o '[0-9]* structure u/v points found' $D/sfincs.log) (predicted 5813)"
grep -iE "Total time|average time ?step|Maximum depth" $D/sfincs.log
echo "== read $(date +%T)"
python -W ignore $H/read_sandy.py > $H/read_sandy.txt 2>&1 || { tail -20 $H/read_sandy.txt; echo "🔴 read (the solve is fine)"; exit 8; }
cat $H/read_sandy.txt
echo "== the jet and the dam"
python -W ignore logs/henlopen_2026-12-27/flow.py nj30c=$D 2>&1 | grep -E "active cells|  t " || echo "⚠️ jet read failed"
python -W ignore logs/fairmount_dam_2026-12-27/read_dam.py nj30=/scratch/tpj8/sandy_nj30_2026-12-26/p4-nowaves+river-iv+struct-registry2012 nj30c=$D 2>&1 || echo "⚠️ dam read failed"
echo "== currents beside the old level jumps"; python -W ignore logs/henlopen_2026-12-27/step_speed.py $D 2>&1 || echo "⚠️ step read failed"
echo "== done $(date)"
