#!/bin/bash
# Wave engines over Sandy's peak on nj30 + the trimmed wave area. README.md here. One job: 36 h spin-up (all cores), then six 30 h cuts from its one restart file, three at a time, then read_cuts.py.
#   EXPECT_MD5=logs/wave_engines_2026-12-28/expected.md5 sbatch logs/wave_engines_2026-12-28/engines.slurm          trial: SMOKE=1 bash engines.slurm on an allocation
#SBATCH -J wave_engines
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -n 1
#SBATCH -c 64
#SBATCH --mem=220G
#SBATCH -t 30:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/wave_engines_2026-12-28/engines_%j.out
set -uo pipefail
REPO=/cache/home/tpj8/nj_bight_sfincs; cd $REPO; ENV=${NJ_TOOLCHAIN:-$HOME/nj_sandy_sfincs}/micromamba/envs/sfincs
export PATH=$ENV/bin:$PATH PYTHONPATH=$REPO NJ_ROOT=$REPO PROJ_LIB=$ENV/share/proj PROJ_DATA=$ENV/share/proj GDAL_DATA=$ENV/share/gdal HDF5_USE_FILE_LOCKING=FALSE NJ_DOMAIN=nj30_bed2012 PYTHONUNBUFFERED=1
echo "== job=${SLURM_JOB_ID:-none} restart=${SLURM_RESTART_COUNT:-0} host=$(hostname) $(date)"
case "$(hostname)" in halk*) echo "🔴 on a halk node — refusing (CLAUDE.md §5)"; exit 3 ;; esac
SMOKE=${SMOKE:-0}
if [ $SMOKE = 0 ]; then
  [ -n "${EXPECT_MD5:-}" ] || { echo "🔴 no EXPECT_MD5 — refusing"; exit 3; }
  if [ "${SLURM_RESTART_COUNT:-0}" -gt 0 ]; then md5sum -c --quiet "$EXPECT_MD5" || echo "⚠️ requeue: guarded files changed since submit — continuing"
  else for i in $(seq 1 30); do md5sum -c --quiet "$EXPECT_MD5" && break; sleep 10; done; md5sum -c --quiet "$EXPECT_MD5" || { echo "STALE FILES — refusing"; exit 3; }; fi
fi
H=logs/wave_engines_2026-12-28; T=/scratch/tpj8/engine_gate/wave_engines_2026-12-28; SRC=$T/stage/p4-premier+river-iv+struct-registry2012; G=$T/cuts; O=$H/out; SW=logs/breaking_fix_2026-12-18/set_window.py
B=$HOME/nj_sandy_sfincs/sfincs-native; OURS=$B/v2.3.3-winddir-igk-igseed-wmseed-swomp-2-miche-2-gf11/bin/sfincs; NEW=$B/up-2c4301b6-seeds-swomp-flux-1-gf11/bin/sfincs
sha256sum -c - <<E2 || { echo "🔴 wrong engine"; exit 3; }
58c56db70e82a76e6b87fd56202e27db0f20b39fd16711a8916e2b3cd20b0ed5  $OURS
f97f56fdc8aa76c44210788cf0460fdd593ea9704dcab33406c945c49b3cdcc0  $NEW
E2
CUTS="ours ours_trim newflux ours_null new newflux_null"; PER=3; RST=$G/spin/sfincs.20121029.120000.rst; STOP="20121030 180000"
[ $SMOKE = 1 ] && { G=$T/smoke; O=$H/out/smoke; CUTS="ours_trim newflux"; PER=2; RST=$T/smoke_rst/sfincs.20121029.060000.rst; STOP="20121029 070000"; }
mkdir -p $G $O
declare -A SETS=([ours]="" [ours_null]="--set rhoa=1.2501" [ours_trim]="" [new]="--set snapwave_nj_fluxform=0" [newflux]="" [newflux_null]="--set rhoa=1.2501")
bin() { case $1 in new*) echo $NEW ;; *) echo $OURS ;; esac; }
ok() { grep -q "^exit *0$" $G/$1/gate_run.txt 2>/dev/null && grep -q "Simulation finished" $G/$1/sfincs.log 2>/dev/null; }
solve() {  # name threads cpulist
  ok $1 && { echo "== $1 solved already"; return 0; }; echo "== solve $1, $2 threads $(date +%T)"
  taskset -c "$3" /usr/bin/time -f "$1 peak memory %M KB" python scripts/engine_gate.py run $G/$1 --bin $(bin $1) --threads $2 > $O/run_$1.txt 2>&1; grep "peak memory" $O/run_$1.txt; rm -f "${G:?}/$1/snapwave.upw"
  if ok $1; then cp $G/$1/sfincs.log $O/$1.log; echo "== $1 solved $(date +%T)"; else echo "🔴 $1 failed"; tail -5 $O/run_$1.txt $G/$1/sfincs.log; return 1; fi
}
CPUS=($(python -c "import os; print(' '.join(map(str, sorted(os.sched_getaffinity(0)))))")); ALL=$(IFS=,; echo "${CPUS[*]}"); N=$(( ${#CPUS[@]} / PER ))
if [ $SMOKE = 0 ]; then
  if [ ! -f $G/spin/.ready ]; then rm -rf "${G:?}/spin"; python scripts/engine_gate.py make $SRC $G/spin --hours 36 --set dtmapout=43200 --set dtmaxout=129600 && python $SW $G/spin --dtrstout 129600 && touch $G/spin/.ready || exit 4; fi
  solve spin ${#CPUS[@]} "$ALL" || exit 5
fi
[ -s $RST ] || { echo "🔴 no restart file $RST"; exit 5; }
for c in $CUTS; do
  [ -f $G/$c/.ready ] && continue; rm -rf "${G:?}/$c"
  python scripts/engine_gate.py make $SRC $G/$c --set dtmaxout=3600 && python $SW $G/$c --resume $RST --tstop "$STOP" ${SETS[$c]} || exit 4
  [ $c = ours_trim ] && { rm $G/$c/sfincs.nc && ln $T/stage/trim_sfincs.nc $G/$c/sfincs.nc || exit 4; }
  touch $G/$c/.ready; echo "-- $c vs the source"; diff $SRC/sfincs.inp $G/$c/sfincs.inp
done
k=0; for c in $CUTS; do L=$(IFS=,; echo "${CPUS[*]:$((k*N)):$N}"); solve $c $N "$L" & k=$((k+1)); [ $k = $PER ] && { wait; k=0; }; done; wait
A=(); for c in $CUTS; do ok $c || { echo "⚠️ $c again, alone"; solve $c ${#CPUS[@]} "$ALL"; }; ok $c && A+=("$c=$G/$c"); done
for c in $CUTS; do echo "-- $c"; grep -hE "Build-Revision|nj-miche-2|wavefront sweep|structure u/v points found|Total time|Time in SnapWave" $G/$c/sfincs.log; done
OFF=experiments/nj30_bed2012/p4-nowaves+river-iv+struct-registry2012; [ -f $OFF/engine.txt ] && A=("off=$OFF" "${A[@]}") || echo "⚠️ the waves-off run is not finished: read without it"
python -W ignore $H/read_cuts.py "${A[@]}" > $O/read_cuts.txt 2> $O/read_cuts.err || { echo "🔴 read_cuts failed"; tail $O/read_cuts.err; }; cat $O/read_cuts.txt
echo "== done $(date)"
