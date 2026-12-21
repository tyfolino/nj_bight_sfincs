#!/bin/bash
# Re-score the first nj3r Sandy run (65636670) and its nj2w twin on the FIXED north-up grid
# (validate.core.north_up_grid, 2026-12-21), then pair them mark by mark. Serial, one
# process per step (each validate holds ~4.5 Gpx rasters). README.md beside this file.
#   EXPECT_MD5=logs/nj3r_rescore_2026-12-21/expected.md5 sbatch logs/nj3r_rescore_2026-12-21/rescore.slurm
#SBATCH -J nj3r_rescore
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -c 16
#SBATCH --mem=180G
#SBATCH -t 6:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/nj3r_rescore_2026-12-21/rescore_%j.out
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
H=logs/nj3r_rescore_2026-12-21
A=p4-nowaves+river-iv+struct-registry2012
B=p4-nowaves+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright
fail=0

# 1. nj3r: rows file (for the comparison), then the domain's own metrics.csv row + gallery
#    tif (its 12-21 row is void: 2 of 251 marks, CSI 0.18).
if [ ! -f "$H/rows/nj3r_bed2012__$A.csv" ]; then
  echo "== 1a nj3r row $(date +%T)"
  NJ_DOMAIN=nj3r_bed2012 /usr/bin/time -v python $H/rescore_row.py "$A" > $H/step1a.log 2>&1 || { tail -30 $H/step1a.log; fail=1; }
  grep -E "done in|!!" $H/step1a.log
fi
if [ ! -f "$H/step1b.done" ]; then
  echo "== 1b nj3r metrics.csv row $(date +%T)"
  NJ_DOMAIN=nj3r_bed2012 flock experiments/nj3r_bed2012/.metrics.lock python run_experiments.py --experiments "$A" --validate-only --no-gallery > $H/step1b.log 2>&1 \
    && touch $H/step1b.done || { tail -30 $H/step1b.log; fail=1; }
fi
# 2. nj2w twin, row beside (its published row is left alone)
if [ ! -f "$H/rows/nj2w_bed2012_final__$B.csv" ]; then
  echo "== 2 nj2w row $(date +%T)"
  NJ_DOMAIN=nj2w_bed2012_final /usr/bin/time -v python $H/rescore_row.py "$B" > $H/step2.log 2>&1 || { tail -30 $H/step2.log; fail=1; }
  grep -E "done in|!!" $H/step2.log
fi
# 3. comparison table
echo "== 3 compare $(date +%T)"
python $H/compare.py > $H/step3.log 2>&1 || { tail -20 $H/step3.log; fail=1; }
# 4. paired HWM bootstrap, nj3r - nj2w, by basin
if [ ! -s "$H/paired.txt" ]; then
  echo "== 4 paired $(date +%T)"
  NJ_DOMAIN=nj3r_bed2012 /usr/bin/time -v python scripts/paired_hwm_bootstrap.py "$A" "../nj2w_bed2012_final/$B" --by-basin > $H/paired.txt 2> $H/step4.err || { tail -30 $H/step4.err; fail=1; }
fi
grep -E "Maximum resident" $H/step*.log $H/step4.err 2>/dev/null
echo "== done fail=$fail $(date)"
exit $fail
