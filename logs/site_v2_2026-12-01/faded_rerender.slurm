#!/bin/bash
# FADED class (user 12-01) + the per-frame rule: re-run depth / tiles / landcover for the two STORM maps and the
# hourly animation frames, from a SNAPSHOT of the two scripts (.site_job_snap/, made at submit time) so edits to the
# live scripts during the run cannot change it. Ends with the LIVE `site` + `check` (non-fatal; re-run by hand).
# Submit from the repo root:
#   md5sum .site_job_snap/*.py > logs/site_v2_2026-12-01/faded_expected.md5
#   EXPECT_MD5=logs/site_v2_2026-12-01/faded_expected.md5 sbatch logs/site_v2_2026-12-01/faded_rerender.slurm
#SBATCH -J site_faded
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -c 8
#SBATCH --mem=64G
#SBATCH -t 2:30:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/site_v2_2026-12-01/faded_rerender_%j.out
set -uo pipefail
REPO=/cache/home/tpj8/nj_bight_sfincs
cd $REPO
ENV=${NJ_TOOLCHAIN:-$HOME/nj_sandy_sfincs}/micromamba/envs/sfincs
export PATH=$ENV/bin:$PATH PYTHONPATH=$REPO NJ_ROOT=$REPO
export PROJ_LIB=$ENV/share/proj PROJ_DATA=/home/tpj8/nj_sandy_sfincs/micromamba/envs/sfincs/share/proj GDAL_DATA=$ENV/share/gdal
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
SNAP=$REPO/.site_job_snap
T="/usr/bin/time -v"
step() { echo "== $(date +%T) $*"; "$@" || { echo "🔴 step failed: $*"; exit 4; }; }
export NJ_DOMAIN=nj2w_bed2026   # domain.active() only; the depth reads name their domain
step $T python $SNAP/build_site_v2.py depth sandy-2012 sandy-today
step $T python $SNAP/build_site_v2.py tiles sandy-2012 sandy-today
step $T python $SNAP/build_site_v2.py landcover sandy-2012 sandy-today
NJ_DOMAIN=nj2w_bed2012 step $T python $SNAP/site_animation_frames.py
echo "== $(date +%T) live site + check (non-fatal)"
python $REPO/scripts/build_site_v2.py site || echo "⚠️ live site step failed (re-run by hand)"
python $REPO/scripts/build_site_v2.py check || echo "⚠️ check failed (re-run by hand)"
echo "== done $(date)"
