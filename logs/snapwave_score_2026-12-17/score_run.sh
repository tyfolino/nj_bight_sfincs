#!/bin/bash
# Formal scoring of ONE engine-gate run dir (2026-12-17): build its floodmap cache, then the paired HWM bootstrap vs
# 2.1.0 (+ optionally vs a second run dir), then the p26 keys (gauges, HWM, MOTF). Each step skips when its output
# exists. Fixes score.slurm's first try: pair_read.py stats the floodmap BEFORE anything builds it.
#   bash score_run.sh <label> <run_dir> <out_dir> [<second bar run_dir> <its label>]
set -uo pipefail
cd /cache/home/tpj8/nj_bight_sfincs
ENV=${NJ_TOOLCHAIN:-$HOME/nj_sandy_sfincs}/micromamba/envs/sfincs
export PATH=$ENV/bin:$PATH PYTHONPATH=$PWD NJ_ROOT=$PWD NJ_DOMAIN=nj2w_bed2012_final HDF5_USE_FILE_LOCKING=FALSE
export PROJ_LIB=$ENV/share/proj PROJ_DATA=$ENV/share/proj GDAL_DATA=$ENV/share/gdal
lab=$1 run=$2 OUT=$3 bar2=${4:-} lab2=${5:-}
P="p4-premier+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
T="/usr/bin/time -f elapsed_%e_s_maxRSS_%M_KB"
mkdir -p $OUT
echo "== floodmap $lab $(date)"
$T python -u -c "
from pathlib import Path
from nj_sfincs.validate import core
r = Path('$run'); fm = r / 'floodmap_hmax_lev3.tif'
if core.floodmap_cache_fresh(r, fm):
    print('fresh already:', fm)
else:
    core.load_floodmap(r, need_model=False, memo=False); print('built', fm)
" > $OUT/floodmap_${lab}.log 2>&1 || { echo "🔴 floodmap $lab failed"; exit 1; }
if [ ! -f $OUT/pair_${lab}_vs_v210_marks.csv ]; then
  echo "== pair $lab vs v210 $(date)"
  $T python -u logs/paper_read_2026-12-01/pair_read.py $run "$P" --by-basin --out $OUT/pair_${lab}_vs_v210 \
    > $OUT/pair_${lab}_vs_v210.txt 2>&1 || echo "🔴 pair $lab vs v210 failed"
fi
if [ -n "$bar2" ] && [ ! -f $OUT/pair_${lab}_vs_${lab2}_marks.csv ]; then
  if [ -f $bar2/floodmap_hmax_lev3.tif ]; then
    echo "== pair $lab vs $lab2 $(date)"
    $T python -u logs/paper_read_2026-12-01/pair_read.py $run $bar2 --by-basin --out $OUT/pair_${lab}_vs_${lab2} \
      > $OUT/pair_${lab}_vs_${lab2}.txt 2>&1 || echo "🔴 pair $lab vs $lab2 failed"
  else
    echo "⚠️ $bar2 has no floodmap yet — pair $lab vs $lab2 skipped (score it first)"
  fi
fi
if [ ! -f $OUT/p26_${lab}.json ]; then
  echo "== p26 $lab $(date)"
  $T python -u logs/snapwave_score_2026-12-17/score_p26_gate.py $run $OUT/p26_${lab}.json > $OUT/p26_${lab}.log 2>&1 \
    || echo "🔴 p26 $lab failed"
fi
echo "== $lab scored $(date)"
