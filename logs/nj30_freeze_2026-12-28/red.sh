cd /cache/home/tpj8/nj_bight_sfincs; export PATH=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs/bin:$PATH PYTHONPATH=$PWD PROJ_DATA=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs/share/proj; O=$(mktemp -d)
python -W ignore logs/nj30_freeze_2026-12-28/dry_forced.py > $O/a 2>&1 &
NJ_DOMAIN=nj3r timeout 100 python -W ignore scripts/accept_domain.py > $O/b 2>&1 &
wait; cat $O/a; grep -E "arm|discharge|FAILED" $O/b | cut -c1-200
