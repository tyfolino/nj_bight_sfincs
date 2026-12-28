#!/bin/bash
# The nj30 freeze, step 2: the 2012 tables WITH the ground rasters, the 2012-bed domain, the arm staged by the repo's code and checked against what
# Sandy run nj30c (65983878) was solved on, its output taken over (hard links, no new solve), then the scores. README.md beside this file.
#   EXPECT_MD5=logs/nj30_freeze_2026-12-28/expected.md5 sbatch logs/nj30_freeze_2026-12-28/score.slurm
#SBATCH -J nj30_score
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -c 24
#SBATCH --mem=200G
#SBATCH -t 4:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/nj30_freeze_2026-12-28/score_%j.out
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
export HDF5_USE_FILE_LOCKING=FALSE SLURM_SUBMIT_DIR=$REPO PYTHONUNBUFFERED=1
H=logs/nj30_freeze_2026-12-28; BED=_subgrid_nj30_2012; T=experiments/nj30/$BED; ARM=p4-nowaves+river-iv+struct-registry2012; R=experiments/nj30_bed2012/$ARM
SRC=/scratch/tpj8/sandy_nj30c_2026-12-27/p4-nowaves+river-iv+struct-registry2012-fairmount
B2=p4-nowaves+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright
if [ ! -f $H/tables.done ]; then
  echo "== 1 tables + rasters $(date +%T)"
  python -u scripts/build_subgrid_compose.py --mesh data/frozen_mesh_nj30 --date 2012 --pdir /scratch/tpj8/nj_bight_sfincs_data/bed_rules_nj30/products/2012 --dst $T \
    --work-dir /scratch/tpj8/s3_tables_nj30_2026-12-28 --workers 22 --heavy-cap 5 > $H/tables_2012.log 2>&1 || { tail -30 $H/tables_2012.log; exit 5; }
  touch $H/tables.done
fi
tail -1 $H/tables_2012.log; du -shL $T
if [ ! -f $H/facez.done ]; then
  echo "== 2 face z $(date +%T)"
  if [ -d experiments/nj30_bed2012 ]; then echo "   a half-made experiments/nj30_bed2012 is here: moved aside"; mv experiments/nj30_bed2012 experiments/nj30_bed2012_partial_$(date +%s); fi
  NJ_DOMAIN=nj30_bed2012 python -u scripts/setup_face_z.py --from nj30 --bed $BED > $H/face_z.log 2>&1 || { tail -30 $H/face_z.log; exit 6; }
  touch $H/facez.done
fi
export NJ_DOMAIN=nj30_bed2012
python -m nj_sfincs.premier experiments/nj30_bed2012/_template_sealed 2>&1 | tee $H/face_z_check.txt | tail -2
grep -q "^  OK" $H/face_z_check.txt || { echo "🔴 not the fingerprint the Sandy run was solved on"; exit 6; }
if [ ! -f $H/adopted.done ]; then
  echo "== 3 stage and compare $(date +%T)"
  python -u - "$ARM" > $H/stage.log 2>&1 <<'PY' || { tail -40 $H/stage.log; echo "🔴 stage"; exit 7; }
import sys
from nj_sfincs.config import BaseConfig
import run_experiments as rx
print("staged", rx.prepare_experiment(sys.argv[1], BaseConfig()))
PY
  grep -E "\[bnd\]|sources|moved" $H/stage.log | cut -c1-200
  python -W ignore -u $H/same_inputs.py $R $SRC > $H/same_inputs.txt 2>&1; rc=$?; cat $H/same_inputs.txt
  [ $rc -eq 0 ] || { echo "🔴 the registered model is not the one that was solved: nothing taken over, nothing scored"; exit 8; }
  G=/scratch/tpj8/engine_gate/nj30_facez; rm -rf /scratch/tpj8/engine_gate/nj30_facez; mkdir -p $G  # 1 h twin: nj30c's inputs with only sfincs.nc swapped for the registered one
  for g in a b; do python scripts/engine_gate.py make $SRC $G/$g --hours 1 > $H/gate_$g.log 2>&1 || { tail $H/gate_$g.log; exit 8; }; done
  rm -f /scratch/tpj8/engine_gate/nj30_facez/b/sfincs.nc && cp $R/sfincs.nc $G/b/sfincs.nc
  for g in a b; do python scripts/engine_gate.py run $G/$g --bin $(cat hpc/production_engine.txt) --threads 24 >> $H/gate_$g.log 2>&1 || { tail $H/gate_$g.log; exit 8; }; done
  python scripts/engine_gate.py compare $G/a $G/b > $H/gate_compare.txt 2>&1; rc=$?; tail -12 $H/gate_compare.txt; [ $rc -eq 0 ] || { echo "🔴 the twin differs: nothing taken over"; exit 8; }
  for f in sfincs_map.nc sfincs_his.nc sfincs.log sfincs_log.txt engine.txt restart_history.txt; do ln -f $SRC/$f $R/$f || exit 9; done
  echo "output = Sandy run nj30c (65983878), solved 2026-12-27 in $SRC before the registration; every input compared the same but face z on 351 cells the engine does not read ($H/same_inputs.txt)" > $R/SOLVED_AS.txt
  touch $H/adopted.done
fi
python -m nj_sfincs.premier $R 2>&1 | tail -3
echo "== 4 scores $(date +%T)"
python run_experiments.py --experiments "$ARM" --validate-only --no-gallery > $H/validate.log 2>&1 || { tail -30 $H/validate.log; echo "🔴 validate"; exit 10; }
grep -q "validation failed" $H/validate.log && { grep "validation failed" $H/validate.log; exit 10; }
python - <<'PY' | tee logs/nj30_freeze_2026-12-28/scores.txt
import pandas as pd
A = "p4-nowaves+river-iv+struct-registry2012"; B = "p4-nowaves+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
n, r3 = (pd.read_csv(f"experiments/{d}/metrics.csv", index_col=0).loc[A] for d in ("nj30_bed2012", "nj3r_bed2012c")); tw = pd.read_csv(f"logs/nj3r_rescore_2026-12-21/rows/nj2w_bed2012_final__{B}.csv").iloc[0]
k = ["hwm_n_scored", "hwm_rmse_scored_m", "hwm_bias_scored_m", "hwm_rmse_scored_excl_noted_m", "hwm_bias_scored_excl_noted_m", "motf_csi", "motf_pod", "motf_far", "motf_km2_excluded_boxes", "extent_admissible", "gauge_peak_err_mean_m"]
print(pd.DataFrame({"nj30": n.reindex(k), "run 3 (nj3r)": r3.reindex(k), "2.x twin": tw.reindex(k)}).to_string())
PY
for p in "vs_2x ../nj2w_bed2012_final/$B2" "vs_run3 ../nj3r_bed2012c/$ARM"; do set -- $p
  [ -s $H/paired_$1.txt ] && grep -q "^delta RMSE" $H/paired_$1.txt && continue
  echo "== 5 paired $1 $(date +%T)"; python scripts/paired_hwm_bootstrap.py "$ARM" "$2" --by-basin > $H/paired_$1.txt 2> $H/paired_$1.err || tail -20 $H/paired_$1.err
  grep -A4 "^delta RMSE" $H/paired_$1.txt; grep -E "Δ median" $H/paired_$1.txt
done
echo "== done $(date)"
