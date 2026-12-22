#!/bin/bash
# The rebuild, step by step (rebuild.slurm runs this). A step is skipped when its .done marker exists, so a requeue goes on.
set -uo pipefail
main() {  # one function: bash has read the whole file before step 1
cd /cache/home/tpj8/nj_bight_sfincs
export PYTHONUNBUFFERED=1 HDF5_USE_FILE_LOCKING=FALSE
H=logs/rebuild_nj30_2026-12-22
S=/scratch/tpj8/rebuild_nj30_2026-12-22
R=/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj30
DD=data/nj30_design
CAND=$S/frozen_mesh_nj30_candidate
BASE=/scratch/tpj8/engine_gate/mesh_buffer_2026-12-22/base   # the finished 6 h cut of run 3 on nj3r (0.90 % noisy water)
BIN=$(cat hpc/production_engine.txt)
D=$S/done_${R5MODE:?}
mkdir -p $D $DD
say() { echo "== $* $(date +%T)"; }
waitall() { local r=0 p; for p in "$@"; do wait "$p" || r=1; done; return $r; }
die() { echo "🔴 $1"; tail -n 25 "$2"; exit "$3"; }
for o in $S/done_*; do [ "$o" = "$D" ] || { echo "🔴 $o: a build with another river rule is here. Move it and $R aside first"; exit 4; }; done
[ -s $BASE/sfincs_map.nc ] || { echo "🔴 no reference cut $BASE"; exit 4; }

# 1. bed products, both dates side by side
if [ ! -e $D/products ]; then
  say "1 products, river rule $R5MODE"; P=()
  for d in 2012 2026; do python -W ignore -u $H/build_beds.py products $d $R5MODE 12 > $H/products_$d.log 2>&1 & P+=($!); done
  waitall "${P[@]}" || { tail -n 15 $H/products_*.log; echo "🔴 products"; exit 5; }
  touch $D/products
fi
grep -hE "\[r6\]|\[r5 slope|\[r7\]" $H/products_*.log | cut -c1-230
[ -s $H/check_river.txt ] || python -W ignore -u $H/build_beds.py check $R5MODE > $H/check_river.txt 2>&1 || echo "⚠️ the river-test comparison failed"
cat $H/check_river.txt

# 2. the 25 m gate beds, then the area / wave area / cell-size rules on them
if [ ! -e $D/bed25 ]; then
  say "2 gate beds"
  ( for d in 2012 2026 lower; do python -W ignore -u $H/build_beds.py bed25 $d 24 || exit 6; done ) > $H/bed25.log 2>&1 || die "bed25" $H/bed25.log 6
  touch $D/bed25
fi
if [ ! -e $D/chain ]; then
  say "2 rules"; bash $H/chain.sh $R/bed25/bed25_min_lower.tif $(basename $H) $S/chain > $H/chain.log 2>&1 || die "rules" $H/chain.log 6
  touch $D/chain
fi

# 3. design files; stops here if the river inflows, the forced line or the wave band changed (nj30 uses nj3r's)
say "3 design files"
python -W ignore -u $H/design.py $H $S/chain/fill_level.tif $DD > $H/design.txt 2>&1 || die "design files" $H/design.txt 7
cat $H/design.txt

# 4. the mesh twice (audited script, repo freeze script): they must agree
export NJ_DOMAIN=nj30
if [ ! -e $D/mesh ]; then
  say "4 mesh x2"; rm -rf ${S:?}/audit/nj3r_build ${CAND:?}
  mkdir -p $H/audit $S/audit
  sed -e 's#"nj3r"#"nj30"#g' -e "s#/scratch/tpj8/grid_rules_2026-12-20_rulebed#$S/audit#" \
      -e "s#bed_rules_nj3r/bed25#bed_rules_nj30/bed25#" -e "s#nj3r frame#nj30 frame#" \
      -e "s#^ROOT = .*#ROOT = Path('$PWD')#" logs/grid_rules_2026-12-20_rulebed/nj3r_build/frame_mask_nj3r.py > $H/audit/frame_mask_nj30.py
  python -W ignore $H/audit/frame_mask_nj30.py > $H/mesh_audit.log 2>&1 & P=($!)
  python -W ignore scripts/freeze_mesh.py --mesh-only $CAND > $H/mesh_freeze.log 2>&1 & P+=($!)
  waitall "${P[@]}" || { tail -n 20 $H/mesh_*.log; echo "🔴 mesh"; exit 8; }
  touch $D/mesh
fi
grep -E "invariants|faces [0-9]|by level" $H/mesh_audit.log

# 5. 2012 tables (no tifs: made after the review), run 3's inputs, the 6 h run, then the 2026 tables
tables() {  # <date>
  [ -e $D/tables_$1 ] && return 0
  say "5 tables $1"; mkdir -p $S/t$1; cp --remove-destination $CAND/sfincs.nc $S/t$1/sfincs.nc
  python -u scripts/build_subgrid_compose.py --mesh $CAND --dst $S/t$1 --date $1 --pdir $R/products/$1 --tables-only \
    --work-dir $S/work_$1 --workers 22 --heavy-cap 5 > $H/tables_$1.log 2>&1 || die "tables $1" $H/tables_$1.log 9
  touch $D/tables_$1
}
tables 2012
if [ ! -e $D/staged ]; then
  say "6 stage"; python -u logs/mesh_buffer_2026-12-22/stage.py $S/t2012 $BASE > $H/stage.log 2>&1 || die "stage" $H/stage.log 10
  python -W ignore - >> $H/stage.log 2>&1 <<'PY' || die "gauge points" $H/stage.log 10
# run 3's obs file carries the published gauge points: move the ones nj30 moves, in a fresh file (sfincs.obs is a hard link)
from pathlib import Path
import nj_sfincs  # noqa: F401
from pyproj import Transformer
from nj_sfincs.domain import NJ30_MOVED_GAUGES as M
f = Path("/scratch/tpj8/rebuild_nj30_2026-12-22/t2012/sfincs.obs")
t, out, n = Transformer.from_crs(4326, 32618, always_xy=True), [], 0
for ln in f.read_text().splitlines():
    name = ln.split('"')[1]
    if name in M:
        x, y = t.transform(*M[name])
        ln, n = f'{x:.2f} {y:.2f} "{name}"', n + 1
    out.append(ln)
assert n == len(M), (n, M)
f.unlink()
f.write_text("\n".join(out) + "\n")
print(f"  moved gauge points: {n}")
PY
  touch $D/staged
fi
grep -hE "sources|moved|⚠️|staged" $H/stage.log
# the engine's levee count, predicted (one slow core: runs beside the solve)
( cd logs/walls_elizabeth_rahway_2026-11-05 && timeout 3600 python -W ignore engine_snap_f32.py $S/t2012 $S/t2012/sfincs.weir ) > $H/weir.txt 2>&1 & WEIR=$!
if ! grep -q "Simulation finished" $S/t2012/sfincs.log 2>/dev/null; then
  say "7 six-hour run, engine $BIN"; rm -f $S/t2012/sfincs_map.nc $S/t2012/sfincs_his.nc $S/t2012/sfincs.log
  python scripts/engine_gate.py run $S/t2012 --bin $BIN --threads 23 > $H/solve.log 2>&1 || die "solve" $H/solve.log 11
  grep -q "Simulation finished" $S/t2012/sfincs.log || die "the run did not finish" $S/t2012/sfincs.log 11
fi
tables 2026

# 8. the acceptance table
say "8 accept"
wait $WEIR || echo "⚠️ the weir count failed ($H/weir.txt)"
python -W ignore logs/mesh_buffer_2026-12-22/compare.py base=$BASE nj30=$S/t2012 > $H/compare.txt 2>&1 || echo "⚠️ compare.py failed: expected if the frame moved; accept.py does not need it"
python -W ignore -u $H/accept.py > $H/accept.txt 2>&1 || echo "🔴 NOT ACCEPTED (or the check broke): read accept.txt"
cat $H/accept.txt
du -sh $S $R 2>/dev/null
say "done"
}
main
exit $?
