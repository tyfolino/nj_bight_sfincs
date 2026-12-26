#!/bin/bash
# resume after the 12-20 snapwave.bnd path fix: wave band onward
set -euo pipefail
export PATH=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs/bin:$PATH PROJ_DATA=/home/tpj8/nj_sandy_sfincs/micromamba/envs/sfincs/share/proj
export PYTHONPATH=/cache/home/tpj8/nj_bight_sfincs
cd /cache/home/tpj8/nj_bight_sfincs/logs/grid_rules_2026-12-20_rulebed
for s in step1/wave_band_nj3.py step1d/rivers/rivers_rule.py step1d/build_refinement_rules.py; do
  echo "=== $(date +%H:%M:%S) $s"; python $s
done
echo "=== ALL DONE $(date +%H:%M:%S)"
