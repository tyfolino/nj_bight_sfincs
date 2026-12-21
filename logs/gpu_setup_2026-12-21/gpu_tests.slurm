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
#SBATCH -J gpu_tests
#SBATCH -p gpu
#SBATCH --gres=gpu:1
#SBATCH --exclude=halk[0001-0159],gpuk[001-018]
#SBATCH -N 1
#SBATCH -c 4
#SBATCH --mem=96G
#SBATCH -t 4:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/gpu_setup_2026-12-21/gputests_%j.out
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
# GPU side (2026-12-21; README.md here): hardware facts, then the GPU builds on the *_gpu gate copies made by
# cpu_side.slurm, each compared with its CPU twin (up-2c4301b6-stock-gf11 at 64 threads). One GPU; host serial
# (--disable-openmp, as Deltares' recipe).
H=logs/gpu_setup_2026-12-21
G=/scratch/tpj8/engine_gate/gpu_2026-12-21
source $H/nvhpc_env.sh
NB=$HOME/nj_sandy_sfincs/sfincs-native
echo "== hardware $(date +%T)"
nvidia-smi
nvidia-smi --query-gpu=name,driver_version,memory.total,compute_cap --format=csv
nvaccelinfo | grep -E "CUDA Driver Version|Device Name|Global Memory Size|Default Target|Device Revision" || true
echo "CUDA_VISIBLE_DEVICES=${CUDA_VISIBLE_DEVICES:-unset}"
( while sleep 10; do nvidia-smi --query-gpu=timestamp,memory.used,utilization.gpu --format=csv,noheader; done ) > $H/gpu_mem_${SLURM_JOB_ID}.csv 2>&1 & MON=$!
run_gpu() {   # case variant
  local c=$1 v=$2 d=$G/$1
  if [ -f $d/gate_run.txt ] && grep -q "^exit     0" $d/gate_run.txt; then echo "   $c done already"; return; fi
  rm -f $d/sfincs_map.nc $d/sfincs_his.nc $d/sfincs.log
  echo "== $c on $v $(date +%T)"
  NV_ACC_TIME=0 python scripts/engine_gate.py run $d --bin $NB/$v/bin/sfincs --threads 1 > $d/gate_stdout.txt 2>&1
  tail -3 $d/gate_stdout.txt; cat $d/gate_run.txt
  grep -E "structure u/v|drainage points|Total time|GPU|acc|rror" $d/sfincs.log | head -10 || true
}
run_gpu toy_gpu gpu-2c4301b6-nvhpc255
run_gpu nj2w6_gpu gpu-2c4301b6-nvhpc255
[ -x $NB/gpu-2c4301b6-nvhpc255-managed/bin/sfincs ] && run_gpu nj2w6_gpu_managed gpu-2c4301b6-nvhpc255-managed
kill $MON 2>/dev/null || true
echo "== compare $(date +%T)"
for p in "toy_cpu toy_gpu" "nj2w6_cpu nj2w6_gpu" "nj2w6_cpu nj2w6_gpu_managed" "nj2w6_gpu nj2w6_gpu_managed"; do
  set -- $p
  [ -f $G/$2/sfincs_map.nc ] || continue
  python scripts/engine_gate.py compare $G/$1 $G/$2 --json $H/cmp_${1}__${2}.json 2>&1 | tail -14
  python $H/compare_extra.py $G/$1 $G/$2 2>&1 | tail -12
done
echo "== peak GPU memory: $(sort -t, -k2 -n $H/gpu_mem_${SLURM_JOB_ID}.csv | tail -1)"
rm -f $G/*/snapwave.upw
echo "== done $(date +%T)"
