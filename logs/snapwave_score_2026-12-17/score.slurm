#!/bin/bash
# Formal scoring of the candidate 3.0 SnapWave setup + a full-storm warm-start test (user 12-17). ONE job:
#   A  make + solve the 72 h 2012-bed premier with mask closure + flux form + WARM START (miche-2), 48 threads;
#   B  meanwhile, on the other 16 CPUs, score the 12-14 mask + flux 72 h premier formally:
#      paired HWM bootstrap vs the 2.1.0 premier (pair_read.py: p26 median-50 m, B 200 000, seed 20261007) and the
#      p26 keys incl. gauges + MOTF (score_p26_gate.py);
#   C  after A: the light reads (log_calls, compare, regions, dead edges, station peaks vs the K = 4 nulls,
#      start-up census) and the same formal scoring of the warm run, paired vs 2.1.0 AND vs mask + flux.
# Each step skips when its output exists (a requeue re-runs from the top; the solve has no restart files).
# Submit from the repo root:
#   md5sum scripts/engine_gate.py scripts/paired_hwm_bootstrap.py logs/paper_read_2026-12-01/pair_read.py \
#     logs/snapwave_score_2026-12-17/{score.slurm,score_p26_gate.py,start_transient.py} \
#     logs/snapwave_tests_2026-12-14/close_apex_hole.py logs/snapwave_full72_2026-12-14/t72_regions.py \
#     logs/snapwave_theories_2026-12-14/{log_calls.py,dead_edges.py} \
#     logs/snapwave_niter400_read_2026-12-14/his_vs_nullband.py > logs/snapwave_score_2026-12-17/expected.md5
#   EXPECT_MD5=logs/snapwave_score_2026-12-17/expected.md5 sbatch logs/snapwave_score_2026-12-17/score.slurm
#SBATCH -J sw_score
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -c 64
#SBATCH --mem=200G
#SBATCH -t 14:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/snapwave_score_2026-12-17/score_%j.out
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
MF=$G/premier            # mask + flux form (12-14, job 65264405)
WM=$G/premier_warm       # mask + flux form + warm start (this job)
OUT=logs/snapwave_score_2026-12-17/out
H=logs/snapwave_score_2026-12-17
TH=logs/snapwave_theories_2026-12-14
EDGES=logs/snapwave_tests_2026-12-14/out/edges_prod.npz
MICHE=$HOME/nj_sandy_sfincs/sfincs-native/v2.3.3-winddir-igk-igseed-wmseed-swomp-2-miche-2-gf11/bin/sfincs
T="/usr/bin/time -f elapsed_%e_s_maxRSS_%M_KB"
mkdir -p $OUT

# ── A: make the warm-start dir ──────────────────────────────────────────────────────────────
[ -f $WM/sfincs.inp ] || python scripts/engine_gate.py make "$E/$P" $WM \
    --set snapwave_nj_fluxform=1 --set snapwave_nj_warmstart=1 || exit 4
if [ ! -f $WM/.apex_closed ]; then
  python logs/snapwave_tests_2026-12-14/close_apex_hole.py $WM | tee $OUT/warm_mask.txt && touch $WM/.apex_closed || exit 5
fi

CPUS=($(python -c "import os; print(' '.join(map(str, sorted(os.sched_getaffinity(0)))))"))
NS=$(( ${#CPUS[@]} * 3 / 4 ))
SOLVE=$(IFS=,; echo "${CPUS[*]:0:$NS}"); SCORE=$(IFS=,; echo "${CPUS[*]:$NS}")
echo "== cpus ${#CPUS[@]}: solve on $NS [$SOLVE], scoring on [$SCORE]"

solve_warm() {
  if [ -f $WM/gate_run.txt ]; then echo "== warm solve done already"; return; fi
  rm -f $WM/sfincs_map.nc $WM/sfincs_his.nc $WM/sfincs.log
  echo "== solve warm $(date)"
  taskset -c "$SOLVE" python scripts/engine_gate.py run $WM --bin "$MICHE" --threads $NS > $OUT/warm_run.txt 2>&1 \
    || echo "🔴 warm solve failed (exit $?)"
  echo "== warm solved $(date)"
}

score() {  # label run_dir: paired HWM vs 2.1.0 (+ optional extra bar), then the p26 keys (gauges, HWM, MOTF)
  local lab=$1 run=$2 extra=${3:-}
  if [ ! -f $OUT/pair_${lab}_vs_v210_marks.csv ]; then
    echo "== pair $lab vs v210 $(date)"
    taskset -c "$SCORE" $T python -u logs/paper_read_2026-12-01/pair_read.py $run "$P" --by-basin \
      --out $OUT/pair_${lab}_vs_v210 > $OUT/pair_${lab}_vs_v210.txt 2>&1 || echo "🔴 pair $lab failed"
  fi
  if [ -n "$extra" ] && [ ! -f $OUT/pair_${lab}_vs_maskflux_marks.csv ]; then
    echo "== pair $lab vs maskflux $(date)"
    taskset -c "$SCORE" $T python -u logs/paper_read_2026-12-01/pair_read.py $run $extra --by-basin \
      --out $OUT/pair_${lab}_vs_maskflux > $OUT/pair_${lab}_vs_maskflux.txt 2>&1 || echo "🔴 pair $lab vs maskflux failed"
  fi
  if [ ! -f $OUT/p26_${lab}.json ]; then
    echo "== p26 $lab $(date)"
    taskset -c "$SCORE" $T python -u $H/score_p26_gate.py $run $OUT/p26_${lab}.json > $OUT/p26_${lab}.log 2>&1 \
      || echo "🔴 p26 $lab failed"
  fi
}

# ── A (background) + B (foreground) ─────────────────────────────────────────────────────────
solve_warm & PS=$!
score maskflux $MF
wait $PS

# ── C: the warm run ─────────────────────────────────────────────────────────────────────────
if [ -f $WM/gate_run.txt ]; then
  grep -i "nj-miche" $WM/sfincs.log | head -2
  [ -f $OUT/warm_regions.txt ] || {
    python $TH/log_calls.py $WM/sfincs.log > $OUT/warm_log_calls.txt 2>&1 || true
    python scripts/engine_gate.py compare "$E/$P" $WM --json $OUT/warm_vs_base.json > $OUT/warm_vs_base.txt 2>&1 || true
    python logs/snapwave_full72_2026-12-14/t72_regions.py $EDGES "$E/$P" $WM > $OUT/warm_regions.txt 2>&1 || true
    python logs/snapwave_full72_2026-12-14/t72_regions.py $EDGES $MF $WM > $OUT/warm_regions_vs_maskflux.txt 2>&1 || true
    python $TH/dead_edges.py $WM $OUT/edges_warm.npz > $OUT/warm_dead_edges.txt 2>&1 || true
    python logs/snapwave_niter400_read_2026-12-14/his_vs_nullband.py "$E/$P" $WM $NULLS > $OUT/warm_his_vs_nullband.txt 2>&1 || true
    python $H/start_transient.py $EDGES $WM > $OUT/warm_start_transient.txt 2>&1 || true
  }
  rm -f $WM/snapwave.upw   # 4.6 GB rebuildable runtime table
  score warm $WM $MF
else
  echo "🔴 warm: no gate_run.txt — no reads, no scoring"
fi
echo "== done $(date)"
