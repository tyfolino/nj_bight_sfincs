#!/bin/bash
# MODEL 3.0 WAVES-ON PREMIER + RAIN-OFF TWIN on nj3r_bed2012b, miche-2 engine (2026-12-21; logs/nj3r_waves_2026-12-21/README.md):
# stage (idempotent) -> both solves side by side, 32 threads each -> validate -> re-score 2.1.0 premier -> pairs -> reads.
# fill in the steps. It carries the two guards every job here needs (CLAUDE.md §5):
#   - no halk node (late writes clobber good output);
#   - EXPECT_MD5: on the FIRST start, retry 5 min for the VS Code node's lagged writes, then
#     refuse on a mismatch; on a REQUEUE (preemption, SLURM_RESTART_COUNT > 0) check ONCE and
#     WARN-and-continue — an edit made while the job ran must not kill it (2026-11-04: job
#     63524748 lost 3.5 h to an additive edit). Keep both `|| true`s: under
#     `set -e` + pipefail a failing `md5sum -c | grep` exits the job before the next command.
# Inline this block; do not `source` it from a shared file — a sourced file is itself a
# lagged read, and an empty one skips the check silently.
# Submit from the repo root:
#   md5sum <every file the job reads> > logs/<campaign>/expected.md5
#SBATCH -J nj3r_waves
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -c 64
#SBATCH --mem=200G
#SBATCH -t 22:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/nj3r_waves_2026-12-21/waves_%j.out
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/nj3r_bed2012b_2026-12-21/run2_%j.out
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
export HDF5_USE_FILE_LOCKING=FALSE SLURM_SUBMIT_DIR=$REPO
MICHE=$HOME/nj_sandy_sfincs/sfincs-native/v2.3.3-winddir-igk-igseed-wmseed-swomp-2-miche-2-gf11/bin/sfincs
[ "${SFINCS_BIN:-}" = "$MICHE" ] || { echo "🔴 SFINCS_BIN must be the miche-2 build ($MICHE), got '${SFINCS_BIN:-}'"; exit 4; }
unset SFINCS_SIF
export NJ_DOMAIN=nj3r_bed2012b
A=p4-premier+river-iv+struct-registry2012
B=p4-premier+rain-off+river-iv+struct-registry2012
NW=p4-nowaves+river-iv+struct-registry2012
P21=p4-premier+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright
H=logs/nj3r_waves_2026-12-21; O=$H/out; mkdir -p $O
echo "engine $SFINCS_BIN  cpu: $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2)"
clean_solved() {   # a full 72 h solve with the audit's WHOLE (a resume is allowed here, but flagged below)
  local R=experiments/$NJ_DOMAIN/$1
  [ -f $R/engine.txt ] && [ -f $R/restart_history.txt ] || return 1
  python -m nj_sfincs.premier $R 2>/dev/null | grep -q "output WHOLE" || return 1
  python - $R <<'PY'
import sys, netCDF4 as nc
for f in ("sfincs_map.nc", "sfincs_his.nc"):
    d = nc.Dataset(f"{sys.argv[1]}/{f}"); t = float(d["time"][-1])
    if abs(t - 259200.0) > 1: print(f"   {f} ends at {t} s, not 259200"); sys.exit(1)
PY
}
inp_ok() {   # the 12-18 3.0 SnapWave setup + the run-2 recipe, on the staged inp
  local R=experiments/$NJ_DOMAIN/$1
  for k in "snapwave += +1" "snapwave_nj_fluxform += +1" "snapwave_gammax += +2" "wvmfile += +sfincs.wvm" "sbgfile += +sfincs_subgrid.nc" "dtrstout += +21600" "weirfile" "drnfile"; do
    grep -q -E "^$k" $R/sfincs.inp || { echo "🔴 $1: sfincs.inp lacks '$k'"; return 1; }
  done
  grep -q "^snapwave_nj_warmstart" $R/sfincs.inp && { echo "🔴 $1: warm start key present (3.0 = cold)"; return 1; }
  cmp -s $R/sfincs.weir data/nj3r_design/structures/sfincs_registry_2012-10-29_shut_nj3r.weir || { echo "🔴 $1 staged weir"; return 1; }
  return 0
}
python - <<'PY' || { echo "🔴 preconditions"; exit 4; }
from nj_sfincs import premier
from nj_sfincs.experiments import experiments
from nj_sfincs.model import engine_wave_keys
E = experiments()
print("expected", premier.expected())
for a in ("p4-premier+river-iv+struct-registry2012", "p4-premier+rain-off+river-iv+struct-registry2012"):
    e = E[a]
    assert e.waves.use_waves and e.waves.snapwave_domain == "rule", a
    assert engine_wave_keys(e.waves) == {"snapwave_nj_fluxform": 1, "snapwave_gammax": 2.0}, a
    assert e.waves.wavemaker_line.exists(), e.waves.wavemaker_line
    print("arm OK:", a, "rain", e.rain, e.subgrid_from)
PY
# ── 1. stage (idempotent: a dir that already holds a solve is never re-staged) ──
for a in $A $B; do
  R=experiments/$NJ_DOMAIN/$a
  if clean_solved $a; then echo "== $a solved — not re-staged"; continue; fi
  if [ -f $R/sfincs_map.nc ] || [ -d $R/restart_segments ]; then echo "== $a has partial output — the solve step resumes it"; continue; fi
  python -u $H/stage.py $a >> $O/stage_$a.log 2>&1 || { tail -30 $O/stage_$a.log; echo "🔴 stage $a"; exit 5; }
  grep -E "^\[waves\] (snapwave_domain|[0-9]+ wave support)|^\[rain\]|^\[infiltration\]" $O/stage_$a.log | tail -4
done
for a in $A $B; do inp_ok $a || exit 6; done
grep -q "^netamprfile" experiments/$NJ_DOMAIN/$B/sfincs.inp && { echo "🔴 rain-off twin has rain"; exit 6; }
grep -q "^infiltration" experiments/$NJ_DOMAIN/$B/sfincs.inp && { echo "🔴 rain-off twin has infiltration"; exit 6; }
# ── 2. both solves, side by side on the two CPU halves (hpc/sfincs_run.slurm: resume + stitch on a requeue) ──
CPUS=($(python -c "import os; print(' '.join(map(str, sorted(os.sched_getaffinity(0)))))"))
NH=$(( ${#CPUS[@]} / 2 ))
HALF_A=$(IFS=,; echo "${CPUS[*]:0:$NH}"); HALF_B=$(IFS=,; echo "${CPUS[*]:$NH}")
echo "== cpus ${#CPUS[@]}: $A on [$HALF_A], $B on [$HALF_B]"
solve() {  # arm cpulist
  local a=$1 cl=$2 R=experiments/$NJ_DOMAIN/$1
  if clean_solved $a; then echo "== $a solved already"; return 0; fi
  echo "== solve $a $(date +%T)"
  SLURM_CPUS_PER_TASK=$NH taskset -c "$cl" bash hpc/sfincs_run.slurm $R >> $O/solve_$a.log 2>&1 || echo "🔴 $a solve exit $?"
  echo "== $a solve ended $(date +%T)"
}
solve $A "$HALF_A" & P1=$!
solve $B "$HALF_B" & P2=$!
wait $P1 $P2
ok=1
for a in $A $B; do
  R=experiments/$NJ_DOMAIN/$a
  if ! clean_solved $a; then echo "🔴 $a: not a full WHOLE solve ($O/solve_$a.log, $R/restart_history.txt)"; ok=0; continue; fi
  if [ -d $R/restart_segments ] || ! grep -q "'segments': 0" $R/restart_history.txt; then
    echo "⚠️ $a was RESUMED from a restart file: a resumed WAVES-ON run is a DIFFERENT run (SnapWave restarts cold; CLAUDE.md §4) — read against an uninterrupted twin or re-run"
  fi
  grep -iE "nj-miche" $R/sfincs.log | head -1
  n=$(grep -o "[0-9]* structure u/v points found" $R/sfincs.log | grep -o "^[0-9]*" || true)
  echo "   $a: engine weir u/v ${n:-none} (run 2 reads $(grep -o '[0-9]* structure u/v points found' experiments/$NJ_DOMAIN/$NW/sfincs.log 2>/dev/null | grep -o '^[0-9]*'))"
  grep -i "Total time" $R/sfincs.log || true
done
[ $ok = 1 ] || exit 7
rm -f experiments/$NJ_DOMAIN/$A/snapwave.upw experiments/$NJ_DOMAIN/$B/snapwave.upw   # rebuildable runtime tables
# ── 3. validate (serial: ~126 G each) ──
for a in $A $B; do
  echo "== validate $a $(date +%T)"
  flock experiments/$NJ_DOMAIN/.metrics.lock python run_experiments.py --experiments "$a" --validate-only --no-gallery > $O/validate_$a.log 2>&1 \
    || { tail -30 $O/validate_$a.log; echo "🔴 validate $a"; }
done
# ── 4. the 2.1.0 premier's row on the fixed (north-up) scorer; its rain-off twin's map was retired 12-20 ──
ROW=logs/nj3r_rescore_2026-12-21/rows/nj2w_bed2012_final__$P21.csv
if [ ! -s $ROW ]; then
  echo "== re-score 2.1.0 premier $(date +%T)"
  NJ_DOMAIN=nj2w_bed2012_final /usr/bin/time -v python logs/nj3r_rescore_2026-12-21/rescore_row.py "$P21" > $O/rescore_p21.log 2>&1 || tail -20 $O/rescore_p21.log
fi
# ── 5. pairs (serial, ~90 G each) ──
pair() {  # tag a b
  echo "== paired $1 $(date +%T)"
  /usr/bin/time -v python scripts/paired_hwm_bootstrap.py "$2" "$3" --by-basin > $O/paired_$1.txt 2> $O/paired_$1.err || tail -20 $O/paired_$1.err
  grep -A4 "^delta RMSE" $O/paired_$1.txt || true
}
pair premier_vs_p21 "$A" "../nj2w_bed2012_final/$P21"
pair premier_vs_nowaves "$A" "$NW"
pair rainoff_vs_premier "$B" "$A"
# ── 6. reads ──
echo "== tide-range flags $(date +%T)"
for a in $A $B; do python scripts/tide_range_flags.py "$a" --vs "nj2w_bed2012_final/$P21" "$NJ_DOMAIN/$NW" || true; done
echo "== hm0 spikes (read before any NY-bay delta) $(date +%T)"
python logs/paper_read_2026-12-01/hm0_spikes.py experiments/$NJ_DOMAIN/$A experiments/$NJ_DOMAIN/$B > $O/hm0_spikes.txt 2>&1 || true
tail -25 $O/hm0_spikes.txt
echo "== dead SnapWave edges $(date +%T)"
python logs/snapwave_theories_2026-12-14/dead_edges.py experiments/$NJ_DOMAIN/$A $O/edges_premier.npz > $O/dead_edges_premier.txt 2>&1 || true
tail -8 $O/dead_edges_premier.txt
python - <<'PY'
import pandas as pd
D = "experiments/nj3r_bed2012b/metrics.csv"
A, B, NW = ("p4-premier+river-iv+struct-registry2012", "p4-premier+rain-off+river-iv+struct-registry2012",
            "p4-nowaves+river-iv+struct-registry2012")
P21 = "p4-premier+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"
m = pd.read_csv(D, index_col=0)
f = pd.read_csv("experiments/nj2w_bed2012_final/metrics.csv", index_col=0)
cols = {"3.0 premier": m.loc[A] if A in m.index else None, "3.0 rain-off": m.loc[B] if B in m.index else None,
        "3.0 waves-off (run 2)": m.loc[NW] if NW in m.index else None}
try:
    cols["2.1.0 premier (re-scored)"] = pd.read_csv(f"logs/nj3r_rescore_2026-12-21/rows/nj2w_bed2012_final__{P21}.csv").iloc[0]
except FileNotFoundError:
    cols["2.1.0 premier (published)"] = f.loc[P21]
cols["2.1.0 rain-off (published, pre-fix)"] = f.loc["p4-premier+rain-off+river-iv+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright"]
keys = ["hwm_n_scored", "hwm_rmse_scored_m", "hwm_bias_scored_m", "p26_hwm_n", "p26_hwm_rmse_m", "p26_hwm_bias_m",
        "p26_gauge_n", "p26_gauge_rmse_m", "gauge_peak_err_rmse_m", "motf_csi", "motf_pod", "motf_far",
        "motf_km2_fa_connected", "motf_km2_fa_disconnected", "motf_csi_connected", "p26_motf_csi", "p26_motf_far",
        "engine", "engine_seed", "snapwave_direction"]
print(pd.DataFrame({k: (v.reindex(keys) if v is not None else pd.Series(index=keys, dtype=object))
                    for k, v in cols.items()}).to_string())
PY
echo "== done $(date)"
