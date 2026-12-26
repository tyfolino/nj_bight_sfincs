#!/bin/bash
# The trial creek mesh: rule check, mesh, 2012c tables, stage, two 38 h solves (factor 100 and 1).   README.md beside this file.
#SBATCH -J creek_mesh
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -n 1
#SBATCH -c 48
#SBATCH --mem=200G
#SBATCH -t 8:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/creek_mesh_2026-12-23/creek_%j.out
set -uo pipefail
REPO=/cache/home/tpj8/nj_bight_sfincs; cd $REPO
ENV=${NJ_TOOLCHAIN:-$HOME/nj_sandy_sfincs}/micromamba/envs/sfincs
export PATH=$ENV/bin:$PATH PYTHONPATH=$REPO NJ_ROOT=$REPO NJ_DOMAIN=nj3r HDF5_USE_FILE_LOCKING=FALSE PYTHONUNBUFFERED=1
export PROJ_LIB=$ENV/share/proj PROJ_DATA=$ENV/share/proj GDAL_DATA=$ENV/share/gdal
R=${SLURM_RESTART_COUNT:-0}
echo "== job=$SLURM_JOB_ID restart=$R host=$(hostname) $(date)"
case "$(hostname)" in halk*) echo "on a halk node, refusing"; exit 3 ;; esac
if [ -z "${EXPECT_MD5:-}" ]; then echo "no EXPECT_MD5, refusing"; exit 3; fi
if [ "$R" -gt 0 ]; then md5sum -c "$EXPECT_MD5" 2>&1 | grep -v ': OK$' || true
else for i in $(seq 1 30); do md5sum -c --quiet "$EXPECT_MD5" && break; sleep 10; done
  md5sum -c --quiet "$EXPECT_MD5" || { echo "STALE FILES, refusing"; exit 3; }; fi
H=logs/creek_mesh_2026-12-23; S=/scratch/tpj8/engine_gate/creek_mesh_2026-12-23; mkdir -p $S
BIN=$(cat hpc/production_engine.txt); RUN3=$REPO/experiments/nj3r_bed2012c/p4-nowaves+river-iv+struct-registry2012
fin() { grep -q "Simulation finished" $1/sfincs.log 2>/dev/null; }
die() { echo "FAILED: $1"; tail -n 25 "$2"; exit "$3"; }
C=$S/creek; REF=$S/refinement_creek.geojson
if [ ! -e $S/ref.done ]; then echo "== 1 refinement $(date +%T)"; rm -f $REF
  python -W ignore $H/creek_refinement.py check > $H/refinement_check.txt 2>&1 & a=$!
  python -W ignore $H/creek_refinement.py build $REF > $H/refinement_creek.txt 2>&1 & b=$!
  wait $a || die "today's rule not reproduced" $H/refinement_check.txt 4; wait $b || die refinement $H/refinement_creek.txt 4; touch $S/ref.done; fi
tail -n 2 $H/refinement_check.txt $H/refinement_creek.txt
if [ ! -s $C/mesh.json ]; then echo "== 2 mesh $(date +%T)"; rm -rf ${C:?}
  python logs/mesh_buffer_2026-12-22/build_mesh.py $REF $C > $H/mesh.log 2>&1 || die mesh $H/mesh.log 5; fi
cp $C/mesh.json $H/mesh.json; grep -E '"(faces|invariants|same_as_frozen_nj3r)"' $H/mesh.json
if [ ! -e $C/tables.done ]; then echo "== 3 tables $(date +%T)"
  python scripts/build_subgrid_compose.py --mesh $C --dst $C --date 2012 --tables-only --work-dir $S/work --workers 22 --heavy-cap 5 > $H/tables.log 2>&1 || die tables $H/tables.log 6
  touch $C/tables.done; fi
if [ ! -e $C/staged.done ]; then echo "== 4 stage $(date +%T)"
  python logs/mesh_buffer_2026-12-22/stage.py $C /scratch/tpj8/engine_gate/river_test_2026-12-22/base > $H/stage.log 2>&1 || die stage $H/stage.log 7; fi
grep -hE "sources|moved|gauge|staged" $H/stage.log
echo "== 5 solves $(date +%T)"; CO=($(python -c "import os; print(*sorted(os.sched_getaffinity(0)))")); P=(); i=0
for v in 100 1; do D=$S/creek_f$v; X=$(IFS=,; echo "${CO[*]:$((i * 24)):24}"); i=$((i + 1)); fin $D && continue; rm -rf ${D:?}
  python scripts/engine_gate.py make $C $D --hours 38 --set nuviscfac=$v --set dtmapout=3600 --set dthisout=60 --set storevel=0 --set dtmaxout=21600 || exit 8
  taskset -c $X python scripts/engine_gate.py run $D --bin $BIN --threads 24 > $H/solve_f$v.log 2>&1 & P+=($!); done
for p in ${P[@]+"${P[@]}"}; do wait $p || echo "a solve failed"; done
for v in 100 1; do fin $S/creek_f$v || die "factor $v did not finish" $H/solve_f$v.log 8; grep -E "Average time step|u/v points found" $S/creek_f$v/sfincs.log; done
python -W ignore $H/read_creek.py > $H/read_creek.txt 2>&1; cat $H/read_creek.txt; echo "== done $(date)"
