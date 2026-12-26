#!/bin/bash
# One replay per array task (16 threads): start at hour 47 from the baseline's own wave-solver level, run to 48:02 = two wave calls, the second fed by the first as in the real run.
#   EXPECT_MD5=... sbatch --array=1-N%6 bench2.slurm LIST        LIST lines: name | source run | map run | hour | engine | KEY=VALUE ...
#SBATCH -J wave_bench2
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -n 1
#SBATCH -c 16
#SBATCH --mem=60G
#SBATCH -t 2:00:00
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/steepness_cap_2026-12-23/out/bench2_%A_%a.out
set -uo pipefail
cd /cache/home/tpj8/nj_bight_sfincs; ENV=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs
export PATH=$ENV/bin:$PATH PYTHONPATH=$PWD PROJ_DATA=$ENV/share/proj HDF5_USE_FILE_LOCKING=FALSE
if [ "${SLURM_RESTART_COUNT:-0}" = 0 ]; then for i in $(seq 1 30); do md5sum -c --quiet "$EXPECT_MD5" && break; sleep 10; done; md5sum -c --quiet "$EXPECT_MD5" || { echo "STALE FILES"; exit 3; }; fi
B=logs/steepness_cap_2026-12-23; G=/scratch/tpj8/engine_gate/steepness_cap_2026-12-23/r2; mkdir -p $G
IFS='|' read -r n s m h e k <<< "$(sed -n ${SLURM_ARRAY_TASK_ID}p $1)"; n=$(echo $n); s=$(echo $s); m=$(echo $m); h=$(echo $h); e=$(echo $e)
[ -f $G/$n/.staged ] || { [ -e $G/$n ] && { echo "half-made $G/$n"; exit 4; }; python $B/replay.py stage "$s" "$m" $h $G/$n $k || exit 4; touch $G/$n/.staged; }
python scripts/engine_gate.py run $G/$n --bin "$e" --threads 16 > $B/out/run_$n.txt 2>&1; tail -2 $B/out/run_$n.txt; grep -q "Simulation finished" $G/$n/sfincs.log || { echo "🔴 $n failed"; tail -5 $G/$n/sfincs.log; exit 5; }
rm -f $G/$n/snapwave.upw; grep -h "nj-miche-[24]" $G/$n/sfincs.log; python $B/freeze_log.py $G/$n/sfincs.log; python $B/ig_line.py $n $G/$n 47 48
