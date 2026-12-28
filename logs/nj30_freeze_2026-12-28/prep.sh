set -eu; cd /cache/home/tpj8/nj_bight_sfincs; export PATH=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs/bin:$PATH PYTHONPATH=$PWD PROJ_DATA=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs/share/proj; H=logs/nj30_freeze_2026-12-28
NJ_DOMAIN=nj3r python -W ignore $H/prep.py > $H/prep.txt 2>&1 & A=$!
python -W ignore logs/boundary_levels_2026-12-27/smooth_levels.py --catalog $PWD/data/gtsm/naccs_sandy_nj30.nc > $H/levels.txt 2>&1 & B=$!
wait $A || { tail -5 $H/prep.txt; exit 1; }; wait $B || { tail -5 $H/levels.txt; exit 1; }; cat $H/prep.txt; tail -3 $H/levels.txt
