#!/bin/bash
# Skeleton for a NEW job script (a campaign's logs/<campaign>/test.slurm): copy it, then
# fill in the steps. It carries the two guards every job here needs (CLAUDE.md §5):
#   - no halk node (late writes clobber good output);
#   - EXPECT_MD5: on the FIRST start, retry 5 min for the VS Code node's lagged writes, then
#     refuse on a mismatch; on a REQUEUE (preemption, SLURM_RESTART_COUNT > 0) check ONCE and
#     WARN-and-continue — an edit made while the job ran must not kill it (2026-11-04: job
#     63524748 lost 3.5 h to an additive edit). Keep both `|| true`s: under
#     `set -e` + pipefail a failing `md5sum -c | grep` exits the job before the next command.
# Inline this block; do not `source` it from a shared file — a sourced file is itself a
# lagged read, and an empty one skips the check silently.
# Submit from the repo root:
#   md5sum <every file the job reads> > logs/<campaign>/expected.md5
#   EXPECT_MD5=logs/<campaign>/expected.md5 sbatch logs/<campaign>/test.slurm
#SBATCH -J gpu_cpuside
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -c 64
#SBATCH --mem=150G
#SBATCH -t 5:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/gpu_setup_2026-12-21/cpuside_%j.out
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
# GPU setup, the CPU side (2026-12-21; logs/gpu_setup_2026-12-21/README.md):
#   1 SDK install (once)  2 two GPU builds (default + managed memory)  3 gate dirs  4 CPU twin runs (64 threads)
# The GPU job (gpu_tests.slurm, afterok) runs the GPU builds on the *_gpu copies and compares.
H=logs/gpu_setup_2026-12-21
G=/scratch/tpj8/engine_gate/gpu_2026-12-21
CPU_BIN=$HOME/nj_sandy_sfincs/sfincs-native/up-2c4301b6-stock-gf11/bin/sfincs
echo "== 1 SDK $(date +%T)"; bash $H/build_gpu.sh sdk || { echo "🔴 SDK"; exit 4; }
echo "== 2 builds $(date +%T)"
bash $H/build_gpu.sh sfincs gpu-2c4301b6-nvhpc255 "" || { echo "🔴 build default"; exit 5; }
bash $H/build_gpu.sh sfincs gpu-2c4301b6-nvhpc255-managed ",mem:managed" || echo "⚠️ managed build failed (default build OK; continuing)"
echo "== 3 gate dirs $(date +%T)"
mkdir -p $G
TOY=experiments/v1_monmouth/faber-waves-premier
NJ2=experiments/nj2w_bed2012_final/p4-nowaves+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright
for k in cpu gpu; do
  [ -f $G/toy_$k/sfincs.inp ] || python scripts/engine_gate.py make $TOY $G/toy_$k --hours 6 --set snapwave=0 || exit 6
done
for k in cpu gpu gpu_managed; do
  [ -f $G/nj2w6_$k/sfincs.inp ] || python scripts/engine_gate.py make $NJ2 $G/nj2w6_$k --hours 6 || exit 6
done
echo "== 4 CPU twin runs (up-2c4301b6-stock-gf11, 64 threads) $(date +%T)"
for c in toy nj2w6; do
  if [ -f $G/${c}_cpu/gate_run.txt ] && grep -q "^exit     0" $G/${c}_cpu/gate_run.txt; then echo "   $c cpu done"; continue; fi
  python scripts/engine_gate.py run $G/${c}_cpu --bin $CPU_BIN --threads 64 > $G/${c}_cpu/gate_stdout.txt 2>&1
  tail -3 $G/${c}_cpu/gate_stdout.txt; cat $G/${c}_cpu/gate_run.txt
  grep -E "structure u/v|drainage points|Total time|rror" $G/${c}_cpu/sfincs.log | head -8 || true
done
rm -f $G/*/snapwave.upw
echo "== done $(date +%T)"
