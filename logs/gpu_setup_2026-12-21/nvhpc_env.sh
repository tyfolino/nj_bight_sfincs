# NVIDIA HPC SDK on scratch (installed 2026-12-21 by logs/gpu_setup_2026-12-21/build_gpu.sh).
# bash:  source logs/gpu_setup_2026-12-21/nvhpc_env.sh
# ⚠️ /scratch is purged of files unread for 90 days: a GPU binary's runtime libraries live here.
NVHPC_ROOT=/scratch/tpj8/nvhpc
NVHPC_VER=25.5
NVCOMP=$NVHPC_ROOT/Linux_x86_64/$NVHPC_VER
export NVHPC_ROOT NVHPC_VER NVCOMP
export PATH=$NVCOMP/compilers/bin:$PATH
export MANPATH=${MANPATH:-}:$NVCOMP/compilers/man
export LD_LIBRARY_PATH=$NVCOMP/compilers/lib${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}
