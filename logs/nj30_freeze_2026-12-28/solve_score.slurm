#!/bin/bash
# Sandy, waves off, rain on, on the REGISTERED Model 3.0 (nj30_bed2012), then its scores. The arm is staged already (score.slurm, 66005368); README.md.
#   SFINCS_BIN=$(cat hpc/production_engine.txt) EXPECT_MD5=logs/nj30_freeze_2026-12-28/expected.md5 sbatch logs/nj30_freeze_2026-12-28/solve_score.slurm
#SBATCH -J nj30_sandy
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -c 64
#SBATCH --mem=200G
#SBATCH -t 14:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/nj30_freeze_2026-12-28/solve_score_%j.out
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
export NJ_DOMAIN=nj30_bed2012
: "${SFINCS_BIN:?export SFINCS_BIN=\$(cat hpc/production_engine.txt)}"
H=logs/nj30_freeze_2026-12-28; ARM=p4-nowaves+river-iv+struct-registry2012; D=$REPO/experiments/nj30_bed2012/$ARM
B2=p4-nowaves+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright
whole() { python - "$D" <<'PY'
import sys, netCDF4 as nc
for f in ("sfincs_map.nc", "sfincs_his.nc"):
    t = float(nc.Dataset(f"{sys.argv[1]}/{f}")["time"][-1])
    if abs(t - 259200.0) > 1: sys.exit(f"{f} ends at {t} s, not 259200")
PY
}
if [ -f $D/engine.txt ] && whole; then echo "== already solved"
else
  echo "== solve $(date +%T)"
  bash hpc/sfincs_run.slurm $D > $H/solve_$SLURM_JOB_ID.log 2>&1 || { tail -30 $H/solve_$SLURM_JOB_ID.log; echo "🔴 solve"; exit 7; }
  whole || { echo "🔴 the output does not reach hour 72"; exit 7; }
fi
cat $D/restart_history.txt $D/engine.txt
echo "levee links: $(grep -o '[0-9]* structure u/v points found' $D/sfincs.log) (predicted 5813)"
python -m nj_sfincs.premier $D 2>&1 | tail -3
echo "== against nj30c, the run before the registration"
python -W ignore - $D/sfincs_map.nc /scratch/tpj8/sandy_nj30c_2026-12-27/p4-nowaves+river-iv+struct-registry2012-fairmount/sfincs_map.nc <<'PY' | tee $H/vs_nj30c.txt
import sys, numpy as np, netCDF4
p, q = (np.nanmax(np.ma.filled(netCDF4.Dataset(f)["zsmax"][:].astype(float), np.nan), 0).ravel() for f in sys.argv[1:3]); k = np.isfinite(p) & np.isfinite(q); d = np.abs(p - q)[k]
print("peak level: wet in both %d, in one only %d; |change| p99.9 %.4f m, max %.3f m; cells > 1 cm %d, > 5 cm %d" % (k.sum(), (np.isfinite(p) != np.isfinite(q)).sum(), np.percentile(d, 99.9), d.max(), (d > .01).sum(), (d > .05).sum()))
PY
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
