#!/bin/bash
# cut.sh <cut> <binary> <threads> <cpulist>
G=/scratch/tpj8/engine_gate/gpu_waves_2026-12-28; O=logs/gpu_waves_2026-12-28/out
grep -q "Simulation finished" $G/$1/sfincs.log 2>/dev/null && { echo "== $1 done already"; exit 0; }
echo "== $1, $3 threads $(date +%T)"; ulimit -s unlimited; export OMP_STACKSIZE=1G HDF5_USE_FILE_LOCKING=FALSE
taskset -c "$4" /usr/bin/time -f "$1 wall %e s, peak memory %M KB" python scripts/engine_gate.py run $G/$1 --bin $2 --threads $3 > $O/run_$1.txt 2>&1; grep "peak memory" $O/run_$1.txt
cp $G/$1/sfincs.log $O/$1.log; grep -q "Simulation finished" $G/$1/sfincs.log || { echo "🔴 $1 failed"; tail -5 $O/run_$1.txt; exit 1; }
grep -hE "wavefront sweep|structure u/v points found|Total time|Time in|threads ----" $G/$1/sfincs.log
