#!/bin/bash
# THE ONE REBUILD of Model 3.0 (nj30): beds 2012 + 2026 -> area and cell-size rules -> mesh -> tables -> 6 h slosh check -> accept.txt.
# README.md beside this file. Freezes and registers nothing. The river rule has no default:
#   EXPECT_MD5=logs/rebuild_nj30_2026-12-22/expected.md5 sbatch --export=ALL,R5MODE=<flat|slope|slope_width> logs/rebuild_nj30_2026-12-22/rebuild.slurm
#SBATCH -J nj30_build
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -c 24
#SBATCH --mem=200G
#SBATCH -t 5:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/rebuild_nj30_2026-12-22/rebuild_%j.out
set -uo pipefail
REPO=/cache/home/tpj8/nj_bight_sfincs
cd $REPO
ENV=${NJ_TOOLCHAIN:-$HOME/nj_sandy_sfincs}/micromamba/envs/sfincs
export PATH=$ENV/bin:$PATH PYTHONPATH=$REPO NJ_ROOT=$REPO
export PROJ_LIB=$ENV/share/proj PROJ_DATA=$ENV/share/proj GDAL_DATA=$ENV/share/gdal
echo "== job=${SLURM_JOB_ID:-none} restart=${SLURM_RESTART_COUNT:-0} host=$(hostname) $(date) R5MODE=${R5MODE:-unset}"
case "$(hostname)" in halk*) echo "🔴 on a halk node — refusing (CLAUDE.md §5)"; exit 3 ;; esac
case "${R5MODE:-}" in flat|slope|slope_width) ;; *) echo "🔴 R5MODE must be flat, slope or slope_width (the river test decides)"; exit 3 ;; esac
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
bash logs/rebuild_nj30_2026-12-22/steps.sh
