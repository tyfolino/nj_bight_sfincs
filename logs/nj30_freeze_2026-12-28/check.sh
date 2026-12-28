set -u; cd /cache/home/tpj8/nj_bight_sfincs; export PATH=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs/bin:$PATH PYTHONPATH=$PWD PROJ_DATA=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs/share/proj; O=$(mktemp -d)
NJ_DOMAIN=nj30 python -W ignore scripts/accept_domain.py > $O/accept 2>&1 &
NJ_DOMAIN=nj30 python -W ignore logs/nj3r_freeze_2026-12-20/base_support_count.py data/frozen_mesh_nj30 > $O/base 2>&1 &
i=0; for f in $(ls tests/test_*.py | xargs -n1 basename | sed 's/.py//'); do echo $f; done > $O/l; split -n r/6 $O/l $O/part.
for p in $O/part.*; do python -W ignore -m unittest $(sed 's/^/tests./' $p) > $p.out 2>&1 & done; wait
tail -45 $O/accept | cut -c1-220; tail -3 $O/base; for p in $O/part.*.out; do grep -E "^(FAIL|ERROR|Ran|OK|FAILED)" $p; grep -A12 "^Traceback" $p | head -40; done
