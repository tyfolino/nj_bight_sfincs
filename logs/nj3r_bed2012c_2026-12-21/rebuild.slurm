#!/bin/bash
# The fixed chart-depth rule (bedrules.CHART_TOL_M, logs/chart_rule_2026-12-21): rebuild the bed products for BOTH
# dates, the 2012 tables as _subgrid_nj3r_2012c + the nj3r_bed2012c face z, REGISTER its fingerprint in premier.py,
# then the 2026 tables (old ones moved aside). README.md beside this file.
#   EXPECT_MD5=logs/nj3r_bed2012c_2026-12-21/expected.md5 sbatch logs/nj3r_bed2012c_2026-12-21/rebuild.slurm
#SBATCH -J bed2012c
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -c 24
#SBATCH --mem=200G
#SBATCH -t 4:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/nj3r_bed2012c_2026-12-21/rebuild_%j.out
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
H=logs/nj3r_bed2012c_2026-12-21
P=/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r/products
B="python -I scripts/build_bed_rules.py"
grep -q "CHART_TOL_M = 0.25" nj_sfincs/bedrules.py || { echo "🔴 bedrules.py has no chart tolerance"; exit 4; }

# 1. products: a real copy of the old-chart-rule products first, then rebuild. r3n one date at a time (shared unzip dir)
for d in 2012 2026; do
  if [ ! -f $P/preCHART_$d/.copied ]; then
    mkdir -p $P/preCHART_$d
    cp -a $P/$d/r3_enc* $P/$d/pass1.tif $P/$d/pass1_src.tif $P/$d/r4_continuity*.tif $P/$d/r5_sections*.tif $P/$d/r7_crossings*.tif $P/preCHART_$d/
    touch $P/preCHART_$d/.copied
  fi
done
if [ ! -f $H/products.done ]; then
  echo "== 1 products $(date +%T)"
  for d in 2012 2026; do
    $B products --date $d --only r3n --workers 24 > $H/r3n_$d.log 2>&1 || { tail -20 $H/r3n_$d.log; exit 5; }
  done
  for d in 2012 2026; do
    ( $B products --date $d --only pass1,r4,r5,r7 --workers 12 ) > $H/products_$d.log 2>&1 &
  done
  wait -n; wait -n
  for d in 2012 2026; do tail -1 $H/products_$d.log; grep -q "\[r7\] $d: {" $H/products_$d.log || { echo "🔴 products $d incomplete"; exit 5; }; done
  touch $H/products.done
fi
echo "== the 2012 products against the test build (expect 0 px differ) $(date +%T)"
python -u $H/same_as_test.py || true

# 2. the 2012 tables, new dir
export NJ_DOMAIN=nj3r
MESH=$REPO/data/frozen_mesh_nj3r
W=/scratch/tpj8/s3_tables_2026-12-22
D12=$REPO/experiments/nj3r/_subgrid_nj3r_2012c
if [ ! -s $D12/sfincs_subgrid.nc ] || [ ! -f $H/s3_2012.done ]; then
  echo "== 2 S3 2012 -> $D12 $(date +%T)"
  /usr/bin/time -v python -u scripts/build_subgrid_compose.py --mesh $MESH --date 2012 --dst $D12 \
    --work-dir $W/work_2012c --workers 22 --heavy-cap 5 > $H/s3_2012.log 2>&1 \
    || { tail -30 $H/s3_2012.log; exit 6; }
  touch $H/s3_2012.done
fi
python -m nj_sfincs.premier $D12 2>&1 | tail -2

# 3. nj3r_bed2012c face z, then its sha into premier.py (the placeholder line only; counts must be nj3r's)
if [ ! -f experiments/nj3r_bed2012c/_template_sealed/face_z_report.json ]; then
  echo "== 3 face z $(date +%T)"
  NJ_DOMAIN=nj3r_bed2012c python -u scripts/setup_face_z.py --from nj3r --bed _subgrid_nj3r_2012c > $H/face_z.log 2>&1 \
    || { tail -30 $H/face_z.log; exit 7; }
fi
tail -4 $H/face_z.log
SHA=$(grep -o "'nj3r_bed2012c': DomainFingerprint(7265990, 4416, '[0-9a-f]\{16\}')" $H/face_z.log | grep -o "[0-9a-f]\{16\}") \
  || { echo "🔴 no nj3r_bed2012c fingerprint with nj3r's counts in face_z.log"; exit 7; }
sed -i "s/^NJ3R_BED2012C = DomainFingerprint(7265990, 4416, \"0000000000000000\")/NJ3R_BED2012C = DomainFingerprint(7265990, 4416, \"$SHA\")/" nj_sfincs/premier.py
grep "^NJ3R_BED2012C" nj_sfincs/premier.py
NJ_DOMAIN=nj3r_bed2012c python - <<'PY' || { echo "🔴 registration"; exit 7; }
from nj_sfincs import premier
fp = premier.domain_fingerprint("experiments/nj3r_bed2012c/_template_sealed")
assert fp == premier.expected(), (fp, premier.expected())
print("registered", fp)
PY
touch $H/ready_2012.done
echo "== 2012 READY $(date +%T)"

# 4. the 2026 tables: the old ones moved aside (no run uses them), rebuilt under the same name
D26=$REPO/experiments/nj3r/_subgrid_nj3r_2026
if [ ! -f $H/s3_2026.done ]; then
  [ -d $D26 ] && [ ! -d ${D26}_preCHART ] && mv $D26 ${D26}_preCHART
  echo "== 4 S3 2026 -> $D26 $(date +%T)"
  /usr/bin/time -v python -u scripts/build_subgrid_compose.py --mesh $MESH --date 2026 --dst $D26 \
    --work-dir $W/work_2026c --workers 22 --heavy-cap 5 > $H/s3_2026.log 2>&1 \
    || { tail -30 $H/s3_2026.log; exit 8; }
  touch $H/s3_2026.done
fi
python -m nj_sfincs.premier $D26 2>&1 | tail -2
grep -h "Maximum resident\|Elapsed" $H/s3_*.log
echo "== done $(date)"
