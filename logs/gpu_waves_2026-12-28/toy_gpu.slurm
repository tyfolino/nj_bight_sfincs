#!/bin/bash
#SBATCH -J gpuw_toy
#SBATCH -p gpu
#SBATCH --gres=gpu:1
#SBATCH --exclude=halk[0001-0159],gpuk[001-018]
#SBATCH -N 1
#SBATCH -c 4
#SBATCH --mem=16G
#SBATCH -t 0:15:00
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/gpu_waves_2026-12-28/toy_gpu_%j.out
cd /cache/home/tpj8/nj_bight_sfincs; H=logs/gpu_waves_2026-12-28; T=/scratch/tpj8/engine_gate/gpu_waves_2026-12-28/toy
for i in $(seq 1 30); do md5sum -c --quiet "$EXPECT_MD5" && break; sleep 10; done; md5sum -c --quiet "$EXPECT_MD5" || { echo "STALE FILES — refusing"; exit 3; }
source logs/gpu_setup_2026-12-21/nvhpc_env.sh; export PATH=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs/bin:$PATH
nvidia-smi --query-gpu=name,driver_version,memory.total --format=csv,noheader; echo "host $(hostname) CUDA_VISIBLE_DEVICES=$CUDA_VISIBLE_DEVICES"
B=$HOME/nj_sandy_sfincs/sfincs-native/up-2c4301b6-seeds-swomp-flux-1-nvhpc255-gpu/bin/sfincs
for c in ig_wm ig_wm_wind5; do for t in 1 4; do bash $H/toy_run.sh $c gpu_$t $B $t; done
  python $H/cmp.py $T/${c}__cpu_4 $T/${c}__gpu_4 "$c: GPU against its CPU twin"; python $H/cmp.py $T/${c}__gpu_1 $T/${c}__gpu_4 "$c: GPU, 1 against 4 wave threads"; done
grep -h -iE "wavefront|threads" $T/ig_wm__gpu_4/sfincs.log | head
