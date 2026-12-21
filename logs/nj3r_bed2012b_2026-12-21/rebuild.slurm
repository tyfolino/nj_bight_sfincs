#!/bin/bash
# Rule C-T (user 2026-12-21: an eHydro survey > 2 m below R2 lidar wins; bedrules.LIDAR_SURFACE_GAP_M): rebuild
# the bed products (pass 1 -> R4 / R5 / R7) for BOTH dates, the 2012 tables as _subgrid_nj3r_2012b + the nj3r_bed2012b
# face z + its engine weir count, then the 2026 tables (old ones moved aside). README.md beside this file.
#   EXPECT_MD5=logs/nj3r_bed2012b_2026-12-21/expected.md5 sbatch logs/nj3r_bed2012b_2026-12-21/rebuild.slurm
#SBATCH -J bed2012b
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -c 24
#SBATCH --mem=200G
#SBATCH -t 4:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/nj3r_bed2012b_2026-12-21/rebuild_%j.out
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
set -e
H=logs/nj3r_bed2012b_2026-12-21
P=/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r/products
B="python -I scripts/build_bed_rules.py"
grep -q "LIDAR_SURFACE_GAP_M = 2.0" nj_sfincs/bedrules.py || { echo "🔴 bedrules.py has no C-T rule"; exit 4; }

# 1. products: keep a real copy of the pre-C-T composed / downstream products for the diff, then rebuild
for d in 2012 2026; do
  if [ ! -d $P/preCT_$d ]; then
    mkdir -p $P/preCT_$d
    cp -a $P/$d/pass1.tif $P/$d/pass1_src.tif $P/$d/r4_continuity*.tif $P/$d/r5_sections*.tif $P/$d/r7_crossings*.tif $P/preCT_$d/
  fi
done
if [ ! -f $H/products.done ]; then
  echo "== 1 products $(date +%T)"
  for d in 2012 2026; do
    ( $B products --date $d --only pass1,r4,r5,r7 --workers 12 ) > $H/products_$d.log 2>&1 &
  done
  wait -n; wait -n
  for d in 2012 2026; do tail -1 $H/products_$d.log; grep -q "\[r7\] $d: {" $H/products_$d.log || { echo "🔴 products $d incomplete"; exit 5; }; done
  touch $H/products.done
fi

# 2. the 2012 tables, new dir, fresh work dir
export NJ_DOMAIN=nj3r
MESH=$REPO/data/frozen_mesh_nj3r
D12=$REPO/experiments/nj3r/_subgrid_nj3r_2012b
if [ ! -s $D12/sfincs_subgrid.nc ] || [ ! -f $H/s3_2012.done ]; then
  echo "== 2 S3 2012 -> $D12 $(date +%T)"
  /usr/bin/time -v python -u scripts/build_subgrid_compose.py --mesh $MESH --date 2012 --dst $D12 \
    --work-dir /scratch/tpj8/s3_tables_2026-12-21/work_2012b --workers 22 --heavy-cap 5 > $H/s3_2012.log 2>&1 \
    || { tail -30 $H/s3_2012.log; exit 6; }
  touch $H/s3_2012.done
fi
python -m nj_sfincs.premier $D12 2>&1 | tail -2

# 3. nj3r_bed2012b face z (prints the fingerprint to register) + engine weir u/v on this bed
if [ ! -d experiments/nj3r_bed2012b/_template_sealed ]; then
  echo "== 3 face z $(date +%T)"
  NJ_DOMAIN=nj3r_bed2012b python -u scripts/setup_face_z.py --from nj3r --bed _subgrid_nj3r_2012b > $H/face_z.log 2>&1 \
    || { tail -30 $H/face_z.log; exit 7; }
fi
tail -4 $H/face_z.log
W=$H/weir_predict; mkdir -p $W; rm -f $W/sfincs.nc $W/sfincs_subgrid.nc
ln -s $REPO/experiments/nj3r_bed2012b/_template_sealed/sfincs.nc $W/sfincs.nc
ln -s $REPO/experiments/nj3r_bed2012b/_subgrid_nj3r_2012b/sfincs_subgrid.nc $W/sfincs_subgrid.nc
( cd $W && python $REPO/logs/walls_elizabeth_rahway_2026-11-05/engine_snap_f32.py $REPO/$W \
    $REPO/data/nj3r_design/structures/sfincs_registry_2012-10-29_shut_nj3r.weir ) > $W/predict.log 2>&1 || true
tail -3 $W/predict.log
echo "== 2012 READY $(date +%T) — register NJ3R_BED2012B, then submit the solve"

# 4. the 2026 tables: the old ones moved aside (no run uses them), rebuilt under the same name
D26=$REPO/experiments/nj3r/_subgrid_nj3r_2026
if [ ! -f $H/s3_2026.done ]; then
  [ -d $D26 ] && [ ! -d ${D26}_preCT ] && mv $D26 ${D26}_preCT
  echo "== 4 S3 2026 -> $D26 $(date +%T)"
  /usr/bin/time -v python -u scripts/build_subgrid_compose.py --mesh $MESH --date 2026 --dst $D26 \
    --work-dir /scratch/tpj8/s3_tables_2026-12-21/work_2026ct --workers 22 --heavy-cap 5 > $H/s3_2026.log 2>&1 \
    || { tail -30 $H/s3_2026.log; exit 8; }
  touch $H/s3_2026.done
fi
python -m nj_sfincs.premier $D26 2>&1 | tail -2
grep -h "Maximum resident\|Elapsed" $H/s3_*.log
echo "== done $(date)"
