# nj30's sealed template (as nj3r's, logs/nj3r_first_runs_2026-12-20/template_nj3r.sh), beside the same mesh check on nj3r.
set -u; cd /cache/home/tpj8/nj_bight_sfincs; E=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs; export PATH=$E/bin:$PATH PYTHONPATH=$PWD PROJ_DATA=$E/share/proj GDAL_DATA=$E/share/gdal PYTHONUNBUFFERED=1; H=logs/nj30_freeze_2026-12-28; T=experiments/nj30/_template_sealed
NJ_DOMAIN=nj3r python -W ignore scripts/accept_domain.py > $H/accept_nj3r.txt 2>&1 & A=$!
export NJ_DOMAIN=nj30; mkdir -p experiments/nj30
( python -u - <<'PY'
import run_experiments as R
from nj_sfincs.config import BaseConfig
R.build_template(BaseConfig())
PY
python scripts/fix_meteo_grid_origin.py --era5-bilinear $T; python scripts/fix_meteo_grid_origin.py --check $T; python -m nj_sfincs.premier $T 2>&1 | tail -5 ) > $H/template.log 2>&1
grep -E "Error|^  OK|\[bnd\]|sources|moved" $H/template.log | cut -c1-200; tail -3 $H/template.log | cut -c1-200; wait $A; grep -E "arm|discharge|FAILED" $H/accept_nj3r.txt | cut -c1-200
