#!/bin/bash
# Thread scaling of the nj3r flow solver (12-21, user: "queue the thread-count test"; speed idea item 1).
# One whole icelake node (64 cores, as the production runs use). A 2 h cut of run 1 (waves off, production engine):
#   (A) one run at a time on 8 / 16 / 32 / 64 threads;
#   (B) FOUR 16-thread runs at once, each pinned to its own 16 cores — the throughput case (do they slow each other?).
# Then: wall seconds per run, and engine_gate compare 16 vs 64 (expect STRICT: the flow is thread-count bit-identical).
#SBATCH -J threads_test
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH --constraint=icelake
#SBATCH --exclusive
#SBATCH -N 1
#SBATCH -n 1
#SBATCH -c 64
#SBATCH --mem=200G
#SBATCH -t 3:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/threads_2026-12-21/threads_%j.out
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
grep -m1 "model name" /proc/cpuinfo; nproc
SRC=$REPO/experiments/nj3r_bed2012/p4-nowaves+river-iv+struct-registry2012
G=/scratch/tpj8/engine_gate/threads_2026-12-21
BIN=$(cat hpc/production_engine.txt)
L=$REPO/logs/threads_2026-12-21
mk() { [ -s $1/sfincs.inp ] || { rm -rf $1; python scripts/engine_gate.py make $SRC $1 --hours 2 --set storevel=0 >/dev/null || exit 4; }; }
done_() { grep -q "Simulation finished" $1/sfincs.log 2>/dev/null; }
# (A) one at a time
for T in 8 16 32 64; do
  D=$G/seq_t$T; mk $D
  done_ $D || { rm -f $D/sfincs_map.nc $D/sfincs_his.nc; python scripts/engine_gate.py run $D --bin $BIN --threads $T > $D/run.out 2>&1; }
  echo "seq T=$T  $(grep -E '^wall_s' $D/gate_run.txt)  $(grep 'Total time' $D/sfincs.log)"
done
# (B) four at once, 16 threads each, pinned to separate cores
for k in 0 1 2 3; do mk $G/par_$k; done
pids=()
for k in 0 1 2 3; do
  D=$G/par_$k
  if ! done_ $D; then
    rm -f $D/sfincs_map.nc $D/sfincs_his.nc
    taskset -c $((k*16))-$((k*16+15)) python scripts/engine_gate.py run $D --bin $BIN --threads 16 > $D/run.out 2>&1 &
    pids+=($!)
  fi
done
for p in "${pids[@]}"; do wait $p; done
for k in 0 1 2 3; do echo "par k=$k cores $((k*16))-$((k*16+15))  $(grep -E '^wall_s' $G/par_$k/gate_run.txt)  $(grep 'Total time' $G/par_$k/sfincs.log)"; done
python scripts/engine_gate.py compare $G/seq_t16 $G/seq_t64 > $L/compare_t16_t64.txt 2>&1; tail -5 $L/compare_t16_t64.txt
python scripts/engine_gate.py compare $G/seq_t16 $G/par_0 > $L/compare_t16_par0.txt 2>&1; tail -3 $L/compare_t16_par0.txt
echo "== done $(date)"
