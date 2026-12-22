#!/bin/bash
# Wave test (user 12-22, "Submit it"): does the 3.0 wave solver behave at the storm peak with more iterations, or with a
# steepness-aware breaker height? README.md here. One job: a 36 h spin-up of the 2012b waves-on premier that writes a
# restart file at 10-29 12:00 (the premier's own were deleted when it finished), then four 18 h cuts from that ONE file,
# side by side, 16 threads each: asis / null (rhoa 1.2501, the noise) / niter400 / miche. Then read_cuts.py.
#   EXPECT_MD5=logs/wave_test_2026-12-22/expected.md5 sbatch logs/wave_test_2026-12-22/test.slurm
#SBATCH -J wave_test
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -n 1
#SBATCH -c 64
#SBATCH --mem=240G
#SBATCH -t 14:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/wave_test_2026-12-22/test_%j.out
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
export HDF5_USE_FILE_LOCKING=FALSE
SRC=$REPO/experiments/nj3r_bed2012b/p4-premier+river-iv+struct-registry2012
G=/scratch/tpj8/engine_gate/wave_test_2026-12-22
H=logs/wave_test_2026-12-22
O=$H/out
mkdir -p $G $O
SW=logs/breaking_fix_2026-12-18/set_window.py
RST=$G/spin/sfincs.20121029.120000.rst
BIN=$HOME/nj_sandy_sfincs/sfincs-native/v2.3.3-winddir-igk-igseed-wmseed-swomp-2-miche-2-gf11/bin/sfincs   # the premier's engine
echo "58c56db70e82a76e6b87fd56202e27db0f20b39fd16711a8916e2b3cd20b0ed5  $BIN" | sha256sum -c - || { echo "🔴 not the premier's engine"; exit 3; }
CUTS="asis null niter400 miche"
declare -A SETS=([asis]="" [null]="--set rhoa=1.2501" [niter400]="--set snapwave_niter=400" [miche]="--set snapwave_nj_miche=1")
ok() { grep -q "^exit *0$" $G/$1/gate_run.txt 2>/dev/null && grep -q "Simulation finished" $G/$1/sfincs.log 2>/dev/null; }

# ── stage: inputs hard-linked, outputs never. A half-made dir (no .ready) stops the job: engine_gate refuses a non-empty one ──
if [ ! -f $G/spin/.ready ]; then
  python scripts/engine_gate.py make $SRC $G/spin --hours 36 --set dtmapout=43200 --set dtmaxout=129600 || exit 4
  python $SW $G/spin --dtrstout 129600 || exit 4
  touch $G/spin/.ready
fi
solve() {  # name threads cpulist; engine_gate.py run clears an earlier partial map / his itself
  ok $1 && { echo "== $1 solved already"; return 0; }
  echo "== solve $1, $2 threads $(date +%T)"
  taskset -c "$3" /usr/bin/time -f "$1 peak memory %M KB" python scripts/engine_gate.py run $G/$1 --bin $BIN --threads $2 > $O/run_$1.txt 2>&1
  grep "peak memory" $O/run_$1.txt
  if ok $1; then echo "== $1 solved $(date +%T)"; else echo "🔴 $1 failed"; tail -5 $O/run_$1.txt $G/$1/sfincs_log.txt; return 1; fi
}
CPUS=($(python -c "import os; print(' '.join(map(str, sorted(os.sched_getaffinity(0)))))"))
ALL=$(IFS=,; echo "${CPUS[*]}"); N=$(( ${#CPUS[@]} / 4 ))
solve spin ${#CPUS[@]} "$ALL" || exit 5
[ -s $RST ] || { echo "🔴 no $RST after the spin-up"; ls $G/spin; exit 5; }

for c in $CUTS; do
  [ -f $G/$c/.ready ] && continue
  python scripts/engine_gate.py make $SRC $G/$c --set dtmaxout=3600 || exit 4
  python $SW $G/$c --resume $RST --tstop "20121030 060000" ${SETS[$c]} || exit 4
  touch $G/$c/.ready
done
for c in null niter400 miche; do echo "-- $c vs asis"; diff $G/asis/sfincs.inp $G/$c/sfincs.inp; done
k=0
for c in $CUTS; do L=$(IFS=,; echo "${CPUS[*]:$((k*N)):$N}"); solve $c $N "$L" & k=$((k+1)); done
wait
for c in $CUTS; do ok $c || { echo "⚠️ $c again, alone"; solve $c ${#CPUS[@]} "$ALL"; }; done
A=()
for c in $CUTS; do
  ok $c || continue
  A+=("$c=$G/$c")
  echo "-- $c"; grep -m1 "nj-miche-2" $G/$c/sfincs.log; grep -hE "Total time|Time in SnapWave" $G/$c/sfincs.log
done
python $H/read_cuts.py "${A[@]}" > $O/read_cuts.txt 2>&1 || echo "🔴 read_cuts failed"
cat $O/read_cuts.txt
# the solver's rebuildable upwind tables, 4-5 GB each
find /scratch/tpj8/engine_gate/wave_test_2026-12-22 -maxdepth 2 -name snapwave.upw -delete
echo "== done $(date)"
