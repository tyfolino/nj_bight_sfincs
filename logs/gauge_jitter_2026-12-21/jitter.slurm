#!/bin/bash
# Gauge jitter on nj3r (12-21, user: "near rivers + the resolution jump?"): a 6 h cut of run 1
# (waves off, nj3r_bed2012, production engine) with zs on EVERY face every 300 s and the gauges
# every 60 s; then face_jitter.py (where are the noisy faces, what do they share) and
# gauge_period.py (period of the wobble). Read-only on run 1 (engine_gate links inputs, never outputs).
#SBATCH -J gauge_jitter
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -n 1
#SBATCH -c 16
#SBATCH --mem=64G
#SBATCH -t 2:30:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/gauge_jitter_2026-12-21/jitter_%j.out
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
SRC=$REPO/experiments/nj3r_bed2012/p4-nowaves+river-iv+struct-registry2012
DST=/scratch/tpj8/engine_gate/gauge_jitter_2026-12-21/run1_6h
BIN=$(cat hpc/production_engine.txt)
L=$REPO/logs/gauge_jitter_2026-12-21
if [ ! -s $DST/sfincs.inp ]; then
  rm -rf $DST
  python scripts/engine_gate.py make $SRC $DST --hours 6 --set dtmapout=300 --set dthisout=60 --set storevel=0 --set dtmaxout=21600 || exit 4
fi
if ! grep -q "Simulation finished" $DST/sfincs.log 2>/dev/null; then
  rm -f $DST/sfincs_map.nc $DST/sfincs_his.nc
  python scripts/engine_gate.py run $DST --bin $BIN --threads 16 || exit 5
fi
echo "== solve done $(date)"
python $L/gauge_period.py $DST > $L/gauge_period.txt 2>&1; tail -60 $L/gauge_period.txt
python $L/face_jitter.py $DST $L/out > $L/face_jitter.txt 2>&1; cat $L/face_jitter.txt
echo "== done $(date)"
