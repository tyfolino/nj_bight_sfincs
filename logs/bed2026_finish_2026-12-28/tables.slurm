#!/bin/bash
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -c 24
#SBATCH --mem=200G
#SBATCH -t 2:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/bed2026_finish_2026-12-28/tables_%j.out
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
export HDF5_USE_FILE_LOCKING=FALSE SLURM_SUBMIT_DIR=$REPO PYTHONUNBUFFERED=1
# nj30's 2026 tables with the Long Slip fill (README.md beside this file). --tables-only: enough to solve and for the fingerprint; the ground rasters
# (~43 GB) are built when a 2026 flood map is needed.   EXPECT_MD5=$H/expected.md5 sbatch $H/tables.slurm
H=logs/bed2026_finish_2026-12-28; T=experiments/nj30/_subgrid_nj30_2026
python -u scripts/build_subgrid_compose.py --mesh data/frozen_mesh_nj30 --date 2026 --pdir /scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj30/products/2026 --dst $T --tables-only \
  --work-dir /scratch/tpj8/s3_tables_nj30_2026b --workers 22 --heavy-cap 5 > $H/tables_2026.log 2>&1 || { tail -30 $H/tables_2026.log; exit 5; }
tail -1 $H/tables_2026.log
python -W ignore - $T/sfincs_subgrid.nc /scratch/tpj8/rebuild_nj30_2026-12-22/t2026/sfincs_subgrid.nc <<'PY' | tee $H/tables_compare.txt
import sys, numpy as np, netCDF4
sys.path.insert(0, "logs/mesh_buffer_2026-12-22"); from faces import Faces
a, b = (netCDF4.Dataset(p) for p in sys.argv[1:3]); F = Faces("data/frozen_mesh_nj30/sfincs.nc"); ch = np.zeros(F.x.size, bool)
for k in ("z_zmin", "z_zmax", "z_volmax"):
    p, q = (np.ma.filled(v[k][:].astype(float), np.nan).ravel() for v in (a, b)); d = ~np.isclose(p, q, equal_nan=True, atol=1e-4); ch |= d; print(k, "faces changed", d.sum())
print("changed faces: x %.0f-%.0f y %.0f-%.0f" % (F.x[ch].min(), F.x[ch].max(), F.y[ch].min(), F.y[ch].max()) if ch.any() else "none", "| outside the Long Slip box:", int((ch & ~((F.x > 581000) & (F.x < 582050) & (F.y > 4509500) & (F.y < 4509800))).sum()))
PY
echo "== done $(date)"
