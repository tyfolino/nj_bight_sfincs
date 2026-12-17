#!/bin/bash
# Tighter SnapWave depth cap (user 12-17, after the Sea Bright check: hm0 2.4-2.9 m at the seawall vs USGS ~1.2 m,
# set by snapwave_gammax 2 = Hrms <= 2 h). ONE job: two 72 h 2012-bed premiers with mask closure + flux form
# (miche-2) and snapwave_gammax 0.6 / 1.0, side by side at half the CPUs each; then per run the light reads, the
# shoreline census, and the formal scoring vs 2.1.0 (pair_read + score_p26_gate). Pairs vs mask + flux are NOT made
# here (sw_score 65419406 writes that run's floodmap; no concurrent writer) — read them afterwards.
# Submit from the repo root:
#   md5sum scripts/engine_gate.py scripts/paired_hwm_bootstrap.py logs/paper_read_2026-12-01/pair_read.py \
#     logs/snapwave_gammax_2026-12-17/{gammax.slurm,shore_census.py} \
#     logs/snapwave_score_2026-12-17/{score_p26_gate.py,start_transient.py} logs/snapwave_score_2026-12-17/score_run.sh \
#     logs/snapwave_tests_2026-12-14/close_apex_hole.py logs/snapwave_full72_2026-12-14/t72_regions.py \
#     logs/snapwave_theories_2026-12-14/log_calls.py logs/snapwave_niter400_read_2026-12-14/his_vs_nullband.py \
#     > logs/snapwave_gammax_2026-12-17/expected.md5
#   EXPECT_MD5=logs/snapwave_gammax_2026-12-17/expected.md5 sbatch logs/snapwave_gammax_2026-12-17/gammax.slurm
#SBATCH -J sw_gammax
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -c 64
#SBATCH --mem=200G
#SBATCH -t 16:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/snapwave_gammax_2026-12-17/gammax_%j.out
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
export NJ_DOMAIN=nj2w_bed2012_final HDF5_USE_FILE_LOCKING=FALSE

E=experiments/nj2w_bed2012_final
P="p4-premier+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"     # 2.1.0, 2012 bed
NULLS=""; for r in 1.2501 1.2499 1.2502 1.2498; do NULLS="$NULLS $E/null-rhoa$r+$P"; done
G=/scratch/tpj8/engine_gate/snapwave_full72_2026-12-14
declare -A GX=([gx06]=0.6 [gx10]=1.0)
OUT=logs/snapwave_gammax_2026-12-17/out
H=logs/snapwave_gammax_2026-12-17
S=logs/snapwave_score_2026-12-17
TH=logs/snapwave_theories_2026-12-14
EDGES=logs/snapwave_tests_2026-12-14/out/edges_prod.npz
MICHE=$HOME/nj_sandy_sfincs/sfincs-native/v2.3.3-winddir-igk-igseed-wmseed-swomp-2-miche-2-gf11/bin/sfincs
T="/usr/bin/time -f elapsed_%e_s_maxRSS_%M_KB"
mkdir -p $OUT

for n in gx06 gx10; do
  W=$G/premier_$n
  [ -f $W/sfincs.inp ] || python scripts/engine_gate.py make "$E/$P" $W \
      --set snapwave_nj_fluxform=1 --set snapwave_gammax=${GX[$n]} || exit 4
  if [ ! -f $W/.apex_closed ]; then
    python logs/snapwave_tests_2026-12-14/close_apex_hole.py $W | tee $OUT/${n}_mask.txt && touch $W/.apex_closed || exit 5
  fi
  grep -i "gammax\|fluxform" $W/sfincs.inp
done

CPUS=($(python -c "import os; print(' '.join(map(str, sorted(os.sched_getaffinity(0)))))"))
NH=$(( ${#CPUS[@]} / 2 ))
HALF_A=$(IFS=,; echo "${CPUS[*]:0:$NH}"); HALF_B=$(IFS=,; echo "${CPUS[*]:$NH}")
echo "== cpus ${#CPUS[@]}: gx06 on [$HALF_A], gx10 on [$HALF_B]"
solve() {
  local n=$1 cl=$2 W=$G/premier_$1
  if [ -f $W/gate_run.txt ]; then echo "== $n done already"; return; fi
  rm -f $W/sfincs_map.nc $W/sfincs_his.nc $W/sfincs.log
  echo "== solve $n $(date)"
  taskset -c "$cl" python scripts/engine_gate.py run $W --bin "$MICHE" --threads $NH > $OUT/${n}_run.txt 2>&1 \
    || echo "🔴 $n solve failed (exit $?)"
  echo "== $n solved $(date)"
}
solve gx06 "$HALF_A" & P1=$!
solve gx10 "$HALF_B" & P2=$!
wait $P1 $P2

for n in gx06 gx10; do
  W=$G/premier_$n
  [ -f $W/gate_run.txt ] || { echo "🔴 $n: no gate_run.txt — no reads, no scoring"; continue; }
  if [ ! -f $OUT/${n}_shore.txt ]; then
    python $TH/log_calls.py $W/sfincs.log > $OUT/${n}_log_calls.txt 2>&1 || true
    python scripts/engine_gate.py compare "$E/$P" $W --json $OUT/${n}_vs_base.json > $OUT/${n}_vs_base.txt 2>&1 || true
    python logs/snapwave_full72_2026-12-14/t72_regions.py $EDGES "$E/$P" $W > $OUT/${n}_regions.txt 2>&1 || true
    python logs/snapwave_niter400_read_2026-12-14/his_vs_nullband.py "$E/$P" $W $NULLS > $OUT/${n}_his_vs_nullband.txt 2>&1 || true
    python $S/start_transient.py $EDGES $W > $OUT/${n}_start_transient.txt 2>&1 || true
    python $H/shore_census.py $EDGES $W > $OUT/${n}_shore.txt 2>&1 || true
  fi
  rm -f $W/snapwave.upw   # 4.6 GB rebuildable runtime table
  # floodmap → pair vs 2.1.0 → pair vs mask + flux (only if its floodmap exists) → p26 (score_run.sh, 12-17 fix:
  # pair_read.py stats the floodmap before anything builds it)
  bash $S/score_run.sh $n $W $OUT $G/premier maskflux
done
# sw_score (65419406) hits the same floodmap bug for its warm run: score it here if it is solved and unscored.
if [ -f $G/premier_warm/gate_run.txt ] && [ ! -f $S/out/p26_warm.json ]; then
  bash $S/score_run.sh warm $G/premier_warm $S/out $G/premier maskflux
fi
echo "== done $(date)"
