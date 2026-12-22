#!/bin/bash
# River / lake / bridge test on the frozen nj3r mesh; test.slurm runs this file. A step is skipped when its result exists (requeue-safe).
set -uo pipefail
main() {  # one function: bash has read the whole file before step 1
cd /cache/home/tpj8/nj_bight_sfincs
export NJ_DOMAIN=nj3r PYTHONUNBUFFERED=1 HDF5_USE_FILE_LOCKING=FALSE
H=logs/river_test_2026-12-22
W=/scratch/tpj8/engine_gate/river_test_2026-12-22
P=/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r/products_river_2026-12-22
MESH=$PWD/data/frozen_mesh_nj3r
RUN3=$PWD/experiments/nj3r_bed2012c/p4-nowaves+river-iv+struct-registry2012
BIN=$(cat hpc/production_engine.txt)
RUNS="river_slope river_width"
mkdir -p $W
say() { echo "== $* $(date +%T)"; }
waitall() { local r=0 p; for p in "$@"; do wait "$p" || r=1; done; return $r; }
die() { echo "🔴 $1"; tail -n 25 "$2"; exit "$3"; }

# 1. bed products in their own folders
if [ ! -e $P/done ]; then
  say "1 beds"; python -u $H/build.py build 24 > $H/build.log 2>&1 || die "beds" $H/build.log 4
  touch $P/done
fi
grep -hE "\[r6\]|\[r5 slope|\[r7\]" $H/build.log | cut -c1-230

# 2. tables, one after the other: 22 workers peak ~170 GB
for b in $RUNS; do
  mkdir -p $W/$b
  if [ ! -e $W/$b/tables.done ]; then
    say "2 tables $b"; cp --remove-destination $MESH/sfincs.nc $W/$b/sfincs.nc
    /usr/bin/time -v python -u scripts/build_subgrid_compose.py --mesh $MESH --dst $W/$b --date 2012 --pdir $P/$b --tables-only \
      --work-dir $W/work_$b --workers 22 --heavy-cap 5 > $H/tables_$b.log 2>&1 || die "tables $b" $H/tables_$b.log 5
    touch $W/$b/tables.done
  fi
done

# 3. run 3's inputs (hard links) + face z from each new table
if [ ! -s $W/base/sfincs.inp ]; then
  say "3 cut of run 3"; rm -rf $W/base
  python scripts/engine_gate.py make $RUN3 $W/base --hours 38 || exit 6
fi
P3=()
for b in $RUNS; do
  [ -e $W/$b/staged.done ] && continue
  python -u logs/mesh_buffer_2026-12-22/stage.py $W/$b $W/base > $H/stage_$b.log 2>&1 & P3+=($!)
done
waitall ${P3[@]+"${P3[@]}"} || { tail -n 25 $H/stage_*.log; echo "🔴 stage"; exit 7; }
grep -hE "sources|moved|⚠️|staged" $H/stage_*.log

# 4. both solves at once, 24 cores each
say "4 solve, engine $BIN"; P4=(); i=0
CORES=($(python -c "import os; print(*sorted(os.sched_getaffinity(0)))"))
for b in $RUNS; do
  C=$(IFS=,; echo "${CORES[*]:$((i * 24)):24}"); i=$((i + 1))
  grep -q "Simulation finished" $W/$b/sfincs.log 2>/dev/null && continue
  rm -f $W/$b/sfincs_map.nc $W/$b/sfincs_his.nc $W/$b/sfincs.log
  taskset -c $C python scripts/engine_gate.py run $W/$b --bin $BIN --threads 24 > $H/solve_$b.log 2>&1 & P4+=($!)
done
waitall ${P4[@]+"${P4[@]}"} || { tail -n 15 $H/solve_*.log; echo "🔴 solve"; exit 8; }
for b in $RUNS; do
  grep -q "Simulation finished" $W/$b/sfincs.log || die "$b did not finish" $W/$b/sfincs.log 8
  echo "   $b: $(grep -E 'u/v points found|no matching' $W/$b/sfincs.log | tr -s ' \n' ' ') $(grep 'Average time' $W/$b/sfincs.log)"
done

# 5. read
say "5 read"
python -W ignore -u $H/read_test.py run3=$RUN3 river_slope=$W/river_slope river_width=$W/river_width > $H/read_test.txt 2>&1 \
  || echo "⚠️ the reader failed; the runs are there, re-run read_test.py by hand"
cat $H/read_test.txt
say "done"
}
main
exit $?
