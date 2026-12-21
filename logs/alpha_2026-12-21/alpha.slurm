#!/bin/bash
# alpha test (12-21, user: "start with item 2"): does a larger CFL factor speed nj3r up without
# changing the answer? Three 18 h cuts from run 2's restart at 10-29 12:00 (nj3r_bed2012b, waves
# off, production engine) through the peak to 10-30 06:00, alpha 0.5 / 0.7 / 0.6, same node, 16
# threads; then compare_alpha.py (pace, gauges, zsmax) and face_jitter.py (noise) on each.
# Starts after run 2 (65679548) ends OK; engine_gate refuses a map < 30 min old, so it waits for that.
# NB the restart resets the soil (cna, CLAUDE.md §5) — equally in all three, so the PAIRS are fair.
#SBATCH -J alpha_test
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -n 1
#SBATCH -c 16
#SBATCH --mem=64G
#SBATCH -t 6:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/alpha_2026-12-21/alpha_%j.out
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
SRC=$REPO/experiments/nj3r_bed2012b/p4-nowaves+river-iv+struct-registry2012
G=/scratch/tpj8/engine_gate/alpha_2026-12-21
RST=$G/rst/sfincs.20121029.120000.rst
BIN=$(cat hpc/production_engine.txt)
L=$REPO/logs/alpha_2026-12-21
[ -s $RST ] || { echo "🔴 missing $RST"; exit 4; }
while [ $(( $(date +%s) - $(stat -c %Y $SRC/sfincs_map.nc) )) -lt 1900 ]; do sleep 60; done
for A in 0.5 0.7 0.6; do
  D=$G/a$A
  if [ ! -s $D/sfincs.inp ]; then
    rm -rf $D
    python scripts/engine_gate.py make $SRC $D --hours 54 --set alpha=$A --set dtmapout=600 --set dthisout=60 --set storevel=0 --set dtmaxout=64800 || exit 5
    ln $RST $D/ || cp $RST $D/
    python - $D <<'PY' || exit 6
import sys; from pathlib import Path; from nj_sfincs.restart import inp_set
p = Path(sys.argv[1]) / "sfincs.inp"
p.write_text(inp_set(p.read_text(), {"tstart": "20121029 120000", "tspinup": "0.0", "rstfile": "sfincs.20121029.120000.rst"}))
PY
    grep -E "^(alpha|tstart|tstop|tspinup|rstfile|dtmapout|dthisout|dtmaxout)" $D/sfincs.inp
  fi
  if ! grep -q "Simulation finished" $D/sfincs.log 2>/dev/null; then
    rm -f $D/sfincs_map.nc $D/sfincs_his.nc
    python scripts/engine_gate.py run $D --bin $BIN --threads 16 || exit 7
  fi
  grep -E "Total time|Average time step" $D/sfincs.log
done
for A in 0.7 0.6; do
  python $L/compare_alpha.py $G/a0.5 $G/a$A > $L/compare_a$A.txt 2>&1; cat $L/compare_a$A.txt
done
for A in 0.5 0.7 0.6; do
  python $REPO/logs/gauge_jitter_2026-12-21/face_jitter.py $G/a$A $L/jitter_a$A > $L/jitter_a$A.txt 2>&1
  grep -E "^wet faces|^map:" $L/jitter_a$A.txt
done
echo "== done $(date)"
