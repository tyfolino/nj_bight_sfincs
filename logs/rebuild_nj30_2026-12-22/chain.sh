#!/bin/bash
# The Step 1 rules (area, inflows, wave area, cell sizes) on ONE 25 m gate bed, in a private copy of the 12-20 scripts, so that
# nothing of nj3r is read back or overwritten.      bash chain.sh <gate_bed.tif> <work_name> <scratch_dir>
#   work_name = a dir made beside this file's campaign dir (logs/<work_name>): the scripts find the repo by their depth
# Outputs: logs/<work_name>/step1/out_c, step1d/out; <scratch_dir>/fill_level.tif. The scratch dir must be empty or this run's own.
set -euo pipefail
BED=$1; NAME=$2; SCR=$3
cd /cache/home/tpj8/nj_bight_sfincs
SRC=logs/grid_rules_2026-12-20_rulebed; W=logs/$NAME
[ -s "$BED" ] || { echo "🔴 no $BED"; exit 2; }
case "$SCR" in /scratch/tpj8/rebuild_nj30_*) ;; *) echo "🔴 scratch dir $SCR is not this campaign's"; exit 2 ;; esac
# start clean: the 12-20 chain re-read a cached minimum bed from an earlier build (7 km2 gained / 15 km2 lost, of 22,000)
rm -rf "${SCR:?}"/{*.npy,*.npz,*.tif,rivers_work}
mkdir -p $SCR $W/step1/out $W/step1/out_c $W/step1d/out $W/step1d/rivers
[ -e $SCR/dl ] || ln -s /scratch/tpj8/grid_rules_2026-12-19/dl $SCR/dl
STEPS="step1/forced_line_nj3.py step1/flood_fill_domain.py step1/fill_level_nj3.py step1/gauges_rule_nj3.py step1/build_c_domain.py
 step1/step1c_tables.py step1/wave_band_nj3.py step1d/rivers/rivers_rule.py step1d/build_refinement_rules.py"
for s in $STEPS; do
  sed -e "s#/scratch/tpj8/grid_rules_2026-12-20_rulebed#$SCR#g" \
      -e "s#/scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj3r/bed25/bed25_min_lower.tif#$BED#g" \
      -e "s#logs/grid_rules_2026-12-20_rulebed#$W#g" \
      -e "s#^OUT = ROOT / \"data\" / \"nj3r_design\" / \"fill_level_nj3r.tif\"#OUT = SCR / \"fill_level.tif\"#" $SRC/$s > $W/$s
done
if grep -nE "bed_rules_nj3r|grid_rules_2026-12-20|\"nj3r_design\"" $(for s in $STEPS; do echo $W/$s; done) | grep -vE "^[^:]+:[0-9]+: *(#|\"\"\")|update_tags|source=|what="; then
  echo "⚠️ the lines above still name an nj3r path (docstrings are fine)"
fi
for s in $STEPS; do
  a=""; [ $s = step1/flood_fill_domain.py ] && a=dilate
  echo "=== $(date +%T) $s"
  python -W ignore $W/$s $a > $W/$(basename $s .py).run.log 2>&1 || { tail -n 25 $W/$(basename $s .py).run.log; echo "🔴 $s"; exit 3; }
done
echo "=== ALL DONE $(date +%T)"
