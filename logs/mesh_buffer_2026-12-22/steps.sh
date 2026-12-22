#!/bin/bash
# The mesh-buffer test, step by step; test.slurm sources nothing, it runs this file (both are in expected.md5).
#   SMOKE=1 bash steps.sh   = the whole chain on a ~12 km box at South Amboy, 1 thread per run (~10 min on 4 cores)
# Every step is skipped when its result exists, so a requeue continues where it stopped.
set -uo pipefail
main() {  # one function, so bash has read the whole file before step 1 (an edit during a run cannot shift it)
cd /cache/home/tpj8/nj_bight_sfincs
export NJ_DOMAIN=nj3r PYTHONUNBUFFERED=1 HDF5_USE_FILE_LOCKING=FALSE
S=/scratch/tpj8/engine_gate/mesh_buffer_2026-12-22
H=logs/mesh_buffer_2026-12-22
RUN3=$PWD/experiments/nj3r_bed2012c/p4-nowaves+river-iv+struct-registry2012
BIN=$(cat hpc/production_engine.txt)
if [ "${SMOKE:-0}" = 1 ]; then
  W=$S/smoke; O=$H/smoke; BOX="--box -74.30 40.45 -74.15 40.53"; SM=--smoke; NW=4; NT=1; RUNS="b000 b100 b200"
else
  W=$S; O=$H; BOX=""; SM=""; NW=22; NT=16; RUNS="base b100 b200"
fi
mkdir -p $W $O
say() { echo "== $* $(date +%T)"; }
waitall() { local r=0 p; for p in "$@"; do wait "$p" || r=1; done; return $r; }
die() { echo "🔴 $1"; tail -n 25 "$2"; exit "$3"; }

# 1. the reference: a 6 h cut of run 3 on the existing mesh (hard links), jitter.slurm's output settings
if [ ! -s $W/base/sfincs.inp ]; then
  say "1 cut of run 3"; rm -rf $W/base
  python scripts/engine_gate.py make $RUN3 $W/base --hours 6 --set dtmapout=300 --set dthisout=60 --set storevel=0 --set dtmaxout=21600 || exit 4
fi

# 2. meshes side by side (~20 GB each); b000 = the default rule, must be the frozen mesh again.
say "2 meshes"; P=()
for b in b000 b100 b200; do
  [ -s $W/$b/mesh.json ] || [ -e $W/$b.checked ] && continue
  rm -rf $W/$b
  python -u $H/build_mesh.py $S/refinement_$b.geojson $W/$b $BOX > $O/mesh_$b.log 2>&1 & P+=($!)
done
waitall ${P[@]+"${P[@]}"} || { tail -n 15 $O/mesh_b*.log; echo "🔴 mesh"; exit 5; }
for b in b000 b100 b200; do
  [ -s $W/$b/mesh.json ] && cp $W/$b/mesh.json $O/mesh_$b.json
  echo "   $b: $(grep -E '"(faces|invariants|same_as_frozen_nj3r)"' $O/mesh_$b.json | cut -c1-90 | tr -s ' \n' ' ')"
done
# b000 has done its work: only the fingerprint was needed (3.3 GB)
if [ -z "$SM" ] && [ -d $W/b000 ]; then touch $W/b000.checked && rm -rf $W/b000; fi

# 3. subgrid tables, 2012 bed (the 2012c products), no tifs; one after the other: 22 workers peak ~170 GB
for b in ${RUNS/base/}; do
  if [ ! -e $W/$b/tables.done ]; then
    say "3 tables $b"
    /usr/bin/time -v python -u scripts/build_subgrid_compose.py --mesh $W/$b --dst $W/$b --date 2012 --tables-only \
      --work-dir $W/work_$b --workers $NW --heavy-cap 5 > $O/tables_$b.log 2>&1 || die "tables $b" $O/tables_$b.log 6
    touch $W/$b/tables.done
  fi
done

# 4. run 3's inputs on the new meshes
say "4 stage"; P=()
for b in ${RUNS/base/}; do
  [ -e $W/$b/staged.done ] && continue
  python -u $H/stage.py $W/$b $W/base $SM > $O/stage_$b.log 2>&1 & P+=($!)
done
waitall ${P[@]+"${P[@]}"} || { tail -n 25 $O/stage_b*.log; echo "🔴 stage"; exit 7; }
grep -hE "sources|moved|⚠️|gauge|staged" $O/stage_b*.log

# 5. the three solves at once, same thread count, each on its own cores: same node, same load
say "5 solve, engine $BIN"; P=(); i=0
CORES=($(python -c "import os; print(*sorted(os.sched_getaffinity(0)))"))
for b in $RUNS; do
  C=$(IFS=,; echo "${CORES[*]:$((i * NT)):$NT}"); i=$((i + 1))
  grep -q "Simulation finished" $W/$b/sfincs.log 2>/dev/null && continue
  rm -f $W/$b/sfincs_map.nc $W/$b/sfincs_his.nc $W/$b/sfincs.log
  taskset -c $C python scripts/engine_gate.py run $W/$b --bin $BIN --threads $NT > $O/solve_$b.log 2>&1 & P+=($!)
done
waitall ${P[@]+"${P[@]}"} || { tail -n 15 $O/solve_*.log; echo "🔴 solve"; exit 8; }
for b in $RUNS; do
  grep -q "Simulation finished" $W/$b/sfincs.log || die "$b did not finish" $W/$b/sfincs.log 8
  echo "   $b: $(grep -E 'drainage points found|u/v points found|no matching' $W/$b/sfincs.log | tr -s ' \n' ' ') $(grep 'Average time' $W/$b/sfincs.log)"
done

# 6. read
say "6 read"; P=(); A=""
for b in $RUNS; do
  A="$A $b=$W/$b"
  python $H/../gauge_jitter_2026-12-21/face_jitter.py $W/$b $W/$b/jitter 3 6 > $O/face_jitter_$b.txt 2>&1 & P+=($!)
  python $H/../gauge_jitter_2026-12-21/gauge_period.py $W/$b > $O/gauge_period_$b.txt 2>&1 & P+=($!)
done
python $H/compare.py $A > $O/compare.txt 2>&1 & P+=($!)
waitall ${P[@]+"${P[@]}"} || echo "⚠️ a reader failed (see $O/*.txt); the runs are there, re-run compare.py by hand"
cat $O/compare.txt
du -sh $W/base/sfincs_map.nc $W/b?00 2>/dev/null
say "done"
}
main
exit $?
