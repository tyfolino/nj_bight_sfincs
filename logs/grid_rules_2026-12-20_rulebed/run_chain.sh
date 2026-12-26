#!/bin/bash
# Step 1 chain rerun on the rule-built bed (12-20). Run: srun --jobid=<holder> --overlap -n 1 -c 16 bash run_chain.sh
set -euo pipefail
export PATH=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs/bin:$PATH PROJ_DATA=/home/tpj8/nj_sandy_sfincs/micromamba/envs/sfincs/share/proj
export PYTHONPATH=/cache/home/tpj8/nj_bight_sfincs
cd /cache/home/tpj8/nj_bight_sfincs/logs/grid_rules_2026-12-20_rulebed
for s in step1/forced_line_nj3.py "step1/flood_fill_domain.py dilate" step1/fill_level_nj3.py step1/gauges_rule_nj3.py \
         step1/build_c_domain.py step1/step1c_tables.py step1/wave_band_nj3.py step1d/rivers/rivers_rule.py \
         step1d/build_refinement_rules.py; do
  echo "=== $(date +%H:%M:%S) $s"
  python $s
done
echo "=== ALL DONE $(date +%H:%M:%S)"
