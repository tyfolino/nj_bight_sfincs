#!/bin/bash
# toy_run.sh <case> <label> <binary> <threads>: the 4,560-face waves-on toy (long waves + wavemaker), our flux fix on
S=/scratch/tpj8/engine_gate/engine_upstream_2026-12-21/swomp/toy_src; d=/scratch/tpj8/engine_gate/gpu_waves_2026-12-28/toy/$1__$2
rm -rf "/scratch/tpj8/engine_gate/gpu_waves_2026-12-28/toy/$1__$2"; cp -a $S/$1 $d; echo "snapwave_nj_fluxform = 1" >> $d/sfincs.inp
ulimit -s unlimited; export HDF5_USE_FILE_LOCKING=FALSE OMP_STACKSIZE=1G OMP_NUM_THREADS=$4; cd $d; s=$(date +%s.%N); $3 > stdout.txt 2>&1
grep -q "Simulation finished" sfincs.log && echo "$1 $2 finished in $(echo "$(date +%s.%N) - $s" | bc) s" || { echo "🔴 $1 $2 did not finish"; tail -5 stdout.txt; }
