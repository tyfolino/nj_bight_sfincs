#!/bin/bash
# SnapWave nj-miche-2: T0 (all switches off == production, bit for bit) + T3 (flux form only, spikes?)
# on the first 18 h of the 2.1.0 2012-bed RAIN-OFF premier (covers the hour 15-18 spike window).
# PATCH.md test plan. Three solves on one node, sequential: production / miche-2 all off / miche-2 fluxform=1.
# Submit (from the repo root) only to start AFTER every paper task has started (user 12-01):
#   md5sum scripts/engine_gate.py logs/snapwave_spikes_2026-12-01/t3_spikes.py logs/snapwave_spikes_2026-12-01/t0t3.slurm \
#     > logs/snapwave_spikes_2026-12-01/t0t3_expected.md5
#   EXPECT_MD5=logs/snapwave_spikes_2026-12-01/t0t3_expected.md5 sbatch --dependency=after:64604376:64604378 \
#     logs/snapwave_spikes_2026-12-01/t0t3.slurm
#SBATCH -J sw_t0t3
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -c 64
#SBATCH --mem=128G
#SBATCH -t 7:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/snapwave_spikes_2026-12-01/t0t3_%j.out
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

SRC="experiments/nj2w_bed2012_final/p4-premier+rain-off+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
G=/scratch/tpj8/engine_gate/snapwave_t0t3_2026-12-01
OUT=logs/snapwave_spikes_2026-12-01/t0t3
PROD=$(cat hpc/production_engine.txt)
MICHE=$HOME/nj_sandy_sfincs/sfincs-native/v2.3.3-winddir-igk-igseed-wmseed-swomp-2-miche-2-gf11/bin/sfincs
HOURS=18
mkdir -p $G $OUT

mk() {  # name, extra make args...; idempotent
  local n=$1; shift
  [ -f $G/$n/sfincs.inp ] || python scripts/engine_gate.py make "$SRC" $G/$n --hours $HOURS "$@" || exit 4
}
rn() {  # name, engine; a requeue re-runs an unfinished solve from scratch (cuts are short)
  local n=$1 eng=$2
  if [ -f $G/$n/gate_run.txt ]; then echo "== $n done already"; return; fi
  rm -f $G/$n/sfincs_map.nc $G/$n/sfincs_his.nc $G/$n/sfincs.log
  python scripts/engine_gate.py run $G/$n --bin "$eng" --threads 64 || echo "🔴 $n solve failed (exit $?)"
}

mk prod
mk off
mk flux --set snapwave_nj_fluxform=1
rn prod "$PROD"
rn off "$MICHE"
grep -i "nj-miche" $G/off/sfincs.log | head -3
python scripts/engine_gate.py compare $G/prod $G/off --json $OUT/T0_compare.json | tee $OUT/T0_compare.txt
rn flux "$MICHE"
grep -i "nj-miche" $G/flux/sfincs.log | head -3
python scripts/engine_gate.py compare $G/prod $G/flux --json $OUT/T3_compare.json | tee $OUT/T3_compare.txt
python logs/snapwave_spikes_2026-12-01/t3_spikes.py $G/prod $G/flux fluxform | tee $OUT/T3_spikes.txt
echo "== done $(date)"
