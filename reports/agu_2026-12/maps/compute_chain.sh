#!/bin/bash
# AGU poster maps (P2): the heavy reads, one after the other. Run via srun on a holder.
set -u
cd /cache/home/tpj8/nj_bight_sfincs
export PATH=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs/bin:$PATH PYTHONPATH=$PWD
M=reports/agu_2026-12/maps
/usr/bin/time -v env NJ_DOMAIN=nj2w_bed2026 python $M/slr_recount.py > $M/logs/slr_recount.log 2>&1
/usr/bin/time -v env NJ_DOMAIN=nj2w_bed2012 python $M/run_wet15.py p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright > $M/logs/wet15_2012.log 2>&1
/usr/bin/time -v env NJ_DOMAIN=nj2w_bed2026 python $M/run_wet15.py p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-nwbulkhead+weir-seabright > $M/logs/wet15_2026.log 2>&1
echo done
