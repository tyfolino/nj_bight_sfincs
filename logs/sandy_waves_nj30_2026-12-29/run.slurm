#!/bin/bash
# Model 3.0 Sandy with waves ON (nj30_bed2012), rain on and rain off side by side, then the scores. Staged beforehand (stage.py). README.md here.
#   EXPECT_MD5=logs/sandy_waves_nj30_2026-12-29/expected.md5 sbatch logs/sandy_waves_nj30_2026-12-29/run.slurm
#SBATCH -J nj30_waves
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -n 1
#SBATCH -c 64
#SBATCH --mem=200G
#SBATCH -t 24:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/sandy_waves_nj30_2026-12-29/run_%j.out
set -uo pipefail
REPO=/cache/home/tpj8/nj_bight_sfincs; cd $REPO; ENV=${NJ_TOOLCHAIN:-$HOME/nj_sandy_sfincs}/micromamba/envs/sfincs
export PATH=$ENV/bin:$PATH PYTHONPATH=$REPO NJ_ROOT=$REPO PROJ_LIB=$ENV/share/proj PROJ_DATA=$ENV/share/proj GDAL_DATA=$ENV/share/gdal
export HDF5_USE_FILE_LOCKING=FALSE SLURM_SUBMIT_DIR=$REPO PYTHONUNBUFFERED=1 NJ_DOMAIN=nj30_bed2012
echo "== job=${SLURM_JOB_ID:-none} restart=${SLURM_RESTART_COUNT:-0} host=$(hostname) $(date)"
case "$(hostname)" in halk*) echo "🔴 on a halk node — refusing (CLAUDE.md §5)"; exit 3 ;; esac
[ -n "${EXPECT_MD5:-}" ] || { echo "🔴 no EXPECT_MD5 — refusing"; exit 3; }
if [ "${SLURM_RESTART_COUNT:-0}" -gt 0 ]; then md5sum -c --quiet "$EXPECT_MD5" || echo "⚠️ requeue: guarded files changed since submit — continuing"
else for i in $(seq 1 30); do md5sum -c --quiet "$EXPECT_MD5" && break; sleep 10; done; md5sum -c --quiet "$EXPECT_MD5" || { echo "STALE FILES — refusing"; exit 3; }; fi
export SFINCS_BIN=$HOME/nj_sandy_sfincs/sfincs-native/up-2c4301b6-seeds-swomp-flux-1-gf11/bin/sfincs; unset SFINCS_SIF
echo "f97f56fdc8aa76c44210788cf0460fdd593ea9704dcab33406c945c49b3cdcc0  $SFINCS_BIN" | sha256sum -c - || { echo "🔴 wrong engine"; exit 4; }
H=logs/sandy_waves_nj30_2026-12-29; O=$H/out; E=experiments/nj30_bed2012; NW=p4-nowaves+river-iv+struct-registry2012
A=p4-premier+river-iv+struct-registry2012; B=p4-premier+rain-off+river-iv+struct-registry2012; P21=../nj2w_bed2012_final/p4-premier+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright
solved() { [ -f $E/$1/engine.txt ] && python - $E/$1 <<'PY'
import sys, netCDF4 as nc
for f in ("sfincs_map.nc", "sfincs_his.nc"):
    t = float(nc.Dataset(f"{sys.argv[1]}/{f}")["time"][-1])
    if abs(t - 259200.0) > 1: sys.exit(f"{f} ends at {t} s, not 259200")
PY
}
CPUS=($(python -c "import os; print(' '.join(map(str, sorted(os.sched_getaffinity(0)))))")); N=$(( ${#CPUS[@]} / 2 ))
solve() {  # arm cpulist
  solved $1 && { echo "== $1 solved already"; return 0; }; echo "== solve $1 on $N cores $(date +%T)"
  SLURM_CPUS_PER_TASK=$N taskset -c "$2" bash hpc/sfincs_run.slurm $REPO/$E/$1 >> $O/solve_$1.log 2>&1 || { echo "🔴 $1 solve"; tail -20 $O/solve_$1.log; }; echo "== $1 ended $(date +%T)"
}
solve $A "$(IFS=,; echo "${CPUS[*]:0:$N}")" & solve $B "$(IFS=,; echo "${CPUS[*]:$N}")" & wait
for a in $A $B; do
  solved $a || { echo "🔴 $a: no full solve"; exit 7; }
  cat $E/$a/restart_history.txt; [ -d $E/$a/restart_segments ] && echo "⚠️ $a was RESUMED: a resumed waves-on run is a different run, and its soil restarted dry (CLAUDE.md §4, §5)"
  head -3 $E/$a/engine.txt; echo "levee links: $(grep -o '[0-9]* structure u/v points found' $E/$a/sfincs.log) (predicted 5813)"; python -m nj_sfincs.premier $E/$a 2>&1 | tail -2
done
for a in $A $B; do
  echo "== score $a $(date +%T)"; python run_experiments.py --experiments "$a" --validate-only --no-gallery > $O/validate_$a.log 2>&1 || { tail -30 $O/validate_$a.log; echo "🔴 validate $a"; }
  grep "validation failed" $O/validate_$a.log
done
echo "== false waves, gauges $(date +%T)"; python -W ignore $H/read.py 2>&1 | grep -v "No region" | tee $O/read.txt
pair() { echo "== paired $1 $(date +%T)"; python scripts/paired_hwm_bootstrap.py "$2" "$3" --by-basin > $O/paired_$1.txt 2> $O/paired_$1.err || tail -20 $O/paired_$1.err; grep -A4 "^delta RMSE" $O/paired_$1.txt; grep -E "Δ median" $O/paired_$1.txt; }
pair waves_vs_nowaves "$A" "$NW"; pair waves_vs_2.1.0 "$A" "$P21"
python - <<'PY' | tee $O/scores.txt
import pandas as pd
m = pd.read_csv("experiments/nj30_bed2012/metrics.csv", index_col=0); f = pd.read_csv("experiments/nj2w_bed2012_final/metrics.csv", index_col=0)
A, B, NW = "p4-premier+river-iv+struct-registry2012", "p4-premier+rain-off+river-iv+struct-registry2012", "p4-nowaves+river-iv+struct-registry2012"; S = "river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
k = ["hwm_n_scored", "hwm_rmse_scored_m", "hwm_bias_scored_m", "p26_hwm_n", "p26_hwm_rmse_m", "p26_hwm_bias_m", "p26_gauge_n", "p26_gauge_rmse_m", "gauge_peak_err_rmse_m", "gauge_peak_err_mean_m", "motf_csi", "motf_pod", "motf_far", "motf_km2_excluded_boxes", "engine", "engine_seed"]
c = {"3.0 waves": m.loc[A], "3.0 waves rain-off": m.loc[B], "3.0 waves-off": m.loc[NW], "2.1.0": pd.read_csv(f"logs/nj3r_rescore_2026-12-21/rows/nj2w_bed2012_final__p4-premier+{S}.csv").iloc[0], "2.1.0 rain-off (old scorer)": f.loc[f"p4-premier+rain-off+{S}"]}
print(pd.DataFrame({n: r.reindex(k) for n, r in c.items()}).to_string())
PY
echo "== done $(date)"
