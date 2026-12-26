#!/bin/bash
# One cut per array task: 1 relax, 2 iterref, 3 iterref_relax. README.md here.   EXPECT_MD5=... sbatch --array=1-3 storm.slurm
#   Staging only (compute node): bash storm.slurm stage
#SBATCH -J wave_storm
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -n 1
#SBATCH -c 16
#SBATCH --mem=64G
#SBATCH -t 12:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/wave_storm_2026-12-23/storm_%A_%a.out
set -uo pipefail
REPO=/cache/home/tpj8/nj_bight_sfincs; cd $REPO; ENV=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs
export PATH=$ENV/bin:$PATH PYTHONPATH=$REPO NJ_ROOT=$REPO PROJ_LIB=$ENV/share/proj PROJ_DATA=$ENV/share/proj GDAL_DATA=$ENV/share/gdal HDF5_USE_FILE_LOCKING=FALSE
echo "== job=${SLURM_JOB_ID:-none} restart=${SLURM_RESTART_COUNT:-0} host=$(hostname) $(date)"
case "$(hostname)" in halk*) echo "halk node, refusing"; exit 3 ;; esac
SRC=$REPO/experiments/nj3r_bed2012b/p4-premier+river-iv+struct-registry2012; G=/scratch/tpj8/engine_gate/wave_storm_2026-12-23; RST=/scratch/tpj8/engine_gate/wave_test_2026-12-22/spin/sfincs.20121029.120000.rst
BIN=$HOME/nj_sandy_sfincs/sfincs-native/v2.3.3-winddir-igk-igseed-wmseed-swomp-2-miche-4-gf11/bin/sfincs; H=logs/wave_storm_2026-12-23
CUTS=(relax iterref iterref_relax); R="--set snapwave_nj_relax=0.25"; I="--set snapwave_iterative_srcig=1 --set snapwave_nj_freezeref=2"; Q="--set snapwave_nj_trace=1"; SETS=("$R $Q" "$I $Q" "$I $R $Q")
if [ "${1:-}" = stage ]; then
  mkdir -p $G; for i in 0 1 2; do c=${CUTS[$i]}; [ -f $G/$c/.ready ] && continue
    python scripts/engine_gate.py make $SRC $G/$c --set dtmaxout=3600 && python logs/breaking_fix_2026-12-18/set_window.py $G/$c --resume $RST --tstop "20121030 060000" ${SETS[$i]} && touch $G/$c/.ready || exit 4
    echo "-- $c vs asis"; diff /scratch/tpj8/engine_gate/wave_test_2026-12-22/asis/sfincs.inp $G/$c/sfincs.inp; done; exit 0
fi
if [ "${SLURM_RESTART_COUNT:-0}" = 0 ]; then for i in $(seq 1 30); do md5sum -c --quiet "$EXPECT_MD5" && break; sleep 10; done; md5sum -c --quiet "$EXPECT_MD5" || { echo "STALE FILES, refusing"; exit 3; }; fi
c=${CUTS[$((SLURM_ARRAY_TASK_ID-1))]}; [ -f $G/$c/.ready ] || { echo "$c not staged"; exit 4; }
/usr/bin/time -f "$c peak memory %M KB" python scripts/engine_gate.py run $G/$c --bin $BIN --threads 16 > $H/out/run_$c.txt 2>&1; tail -3 $H/out/run_$c.txt
grep -q "Simulation finished" $G/$c/sfincs.log && grep -q "^exit *0$" $G/$c/gate_run.txt || { echo "🔴 $c failed"; tail -5 $G/$c/sfincs.log; exit 5; }
rm -f $G/$c/snapwave.upw; cp $G/$c/sfincs.log $H/out/$c.log; grep -hE "Total time|Time in SnapWave|nj-miche-[24]" $G/$c/sfincs.log; python logs/steepness_cap_2026-12-23/ig_line.py $c $G/$c 44 51; echo "== done $(date)"
