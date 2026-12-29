#!/bin/bash
# Sandy, waves off, rain on, on Model 3.0's December 2026 bed (nj30_bed2026). Solve + light reads; no flood map (ground rasters not built). README.md. Staged beforehand (stage.sh).
#   SFINCS_BIN=$(cat hpc/production_engine.txt) EXPECT_MD5=logs/sandy_2026bed_2026-12-28/expected.md5 sbatch logs/sandy_2026bed_2026-12-28/solve.slurm
#SBATCH -J sandy_2026
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -c 64
#SBATCH --mem=200G
#SBATCH -t 14:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/sandy_2026bed_2026-12-28/solve_%j.out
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
export HDF5_USE_FILE_LOCKING=FALSE SLURM_SUBMIT_DIR=$REPO PYTHONUNBUFFERED=1
export NJ_DOMAIN=nj30_bed2026
: "${SFINCS_BIN:?export SFINCS_BIN=\$(cat hpc/production_engine.txt)}"
H=logs/sandy_2026bed_2026-12-28; D=$REPO/experiments/nj30_bed2026/p4-nowaves+river-iv+struct-registry2026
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
cat $D/restart_history.txt $D/engine.txt
echo "levee links: $(grep -o '[0-9]* structure u/v points found' $D/sfincs.log) (predicted 6293)"
python -m nj_sfincs.premier $D 2>&1 | tail -3
echo "== against the 2012 bed $(date +%T)"
python -W ignore $H/compare.py | tee $H/compare.txt
echo "== done $(date)"
