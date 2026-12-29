#!/bin/bash
#SBATCH -J gpuw_cpu
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -c 64
#SBATCH --mem=180G
#SBATCH -t 3:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/gpu_waves_2026-12-28/cpu_cut_%j.out
cd /cache/home/tpj8/nj_bight_sfincs; H=logs/gpu_waves_2026-12-28
echo "== job=$SLURM_JOB_ID restart=${SLURM_RESTART_COUNT:-0} host=$(hostname) $(date) $(lscpu | grep "Model name")"
if [ "${SLURM_RESTART_COUNT:-0}" -gt 0 ]; then md5sum -c --quiet "$EXPECT_MD5" || echo "⚠️ requeue: guarded files changed since submit — continuing"
else for i in $(seq 1 30); do md5sum -c --quiet "$EXPECT_MD5" && break; sleep 10; done; md5sum -c --quiet "$EXPECT_MD5" || { echo "STALE FILES — refusing"; exit 3; }; fi
source $H/env.sh
# The CPU twin and the gfortran engine at 64 threads, one after the other (clean timings); then 32 / 16 threads and a null (rhoa 1.2501) side by side.
bash $H/cut.sh nv64 $NV 64 $(L 0 64); bash $H/cut.sh gf64 $GF 64 $(L 0 64)
bash $H/cut.sh nv32 $NV 32 $(L 0 32) & bash $H/cut.sh nv16 $NV 16 $(L 32 16) & bash $H/cut.sh nv16_null $NV 16 $(L 48 16) & wait; echo "== done $(date)"
