#!/bin/bash
#SBATCH -J gpuw_gpu
#SBATCH -p gpu
#SBATCH --gres=gpu:1
#SBATCH --exclude=halk[0001-0159],gpuk[001-018]
#SBATCH -N 1
#SBATCH -c 16
#SBATCH --mem=80G
#SBATCH -t 1:30:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/gpu_waves_2026-12-28/gpu_cut_%j.out
cd /cache/home/tpj8/nj_bight_sfincs; H=logs/gpu_waves_2026-12-28
echo "== job=$SLURM_JOB_ID restart=${SLURM_RESTART_COUNT:-0} host=$(hostname) $(date) $(lscpu | grep "Model name")"
if [ "${SLURM_RESTART_COUNT:-0}" -gt 0 ]; then md5sum -c --quiet "$EXPECT_MD5" || echo "⚠️ requeue: guarded files changed since submit — continuing"
else for i in $(seq 1 30); do md5sum -c --quiet "$EXPECT_MD5" && break; sleep 10; done; md5sum -c --quiet "$EXPECT_MD5" || { echo "STALE FILES — refusing"; exit 3; }; fi
source $H/env.sh
# Flow on one GPU, SnapWave on 16 cores
source logs/gpu_setup_2026-12-21/nvhpc_env.sh; nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader; echo "CUDA_VISIBLE_DEVICES=$CUDA_VISIBLE_DEVICES"
( while sleep 10; do nvidia-smi --query-gpu=timestamp,index,memory.used,utilization.gpu --format=csv,noheader; done ) > $H/out/gpu_use_$SLURM_JOB_ID.csv 2>&1 & M=$!
bash $H/cut.sh gpu $GPU 16 $(L 0 16); r=$?; kill $M; echo "== done $(date)"; exit $r
