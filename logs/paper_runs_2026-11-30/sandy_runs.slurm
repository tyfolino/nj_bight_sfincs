#!/bin/bash
# THE PAPER'S SANDY RUN SET on the final beds (2026-11-30, agent FR; logs/paper_runs_2026-11-30/README.md).
# 4-task array, one LANE per task, every lane on EMERALDRAPIDS (the premier and its null copies on ONE CPU type; the
# cross-CPU repeat is sandy_repeat_icelake.slurm). Each lane runs its arms in order:
#   registry check (arm vs its pair: only the declared delta) -> stage FRESH -> checks (audit OK, dtrstout, snapwave,
#   discharge file == the declared one, weir file == the declared one, rhoa, predicted engine weir u/v by the float32
#   rule) -> solve (production engine, 64 threads) -> clean full solve (no resume: a preempted rain-on / waves-on run
#   is RE-RUN, CLAUDE.md §4-5) -> engine weir u/v vs predicted (WARN) -> audit WHOLE -> SnapWave cap count ->
#   validate (metrics row) -> done marker.
# Then every lane runs the reads whose two runs are both done (flock per read), so the LAST lane out finishes them.
# Idempotent: a requeue skips done arms and re-stages a half-solved one.
# Submit from the repo root, AFTER the beds agent's build (domains nj2w_bed2012_final / nj2w_bed2026_final sealed,
# premier.EXPECTED) and after logs/paper_runs_2026-11-30/patch/discharge_from.patch is applied:
#   md5sum $(cat logs/paper_runs_2026-11-30/md5_files.txt) > logs/paper_runs_2026-11-30/expected.md5
#   EXPECT_MD5=logs/paper_runs_2026-11-30/expected.md5 sbatch logs/paper_runs_2026-11-30/sandy_runs.slurm
#SBATCH -J paper_sandy
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH --constraint=emeraldrapids
#SBATCH --array=0-3
#SBATCH -N 1
#SBATCH -c 64
#SBATCH --mem=300G
#SBATCH -t 30:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/paper_runs_2026-11-30/job/sandy_%A_%a.out
set -uo pipefail
REPO=/cache/home/tpj8/nj_bight_sfincs
cd $REPO
ENV=${NJ_TOOLCHAIN:-$HOME/nj_sandy_sfincs}/micromamba/envs/sfincs
export PATH=$ENV/bin:$PATH PYTHONPATH=$REPO NJ_ROOT=$REPO
export PROJ_LIB=$ENV/share/proj PROJ_DATA=$ENV/share/proj GDAL_DATA=$ENV/share/gdal
export HDF5_USE_FILE_LOCKING=FALSE
export SLURM_SUBMIT_DIR=$REPO
LANE=${SLURM_ARRAY_TASK_ID:-0}
echo "== job=${SLURM_JOB_ID:-none} lane=$LANE restart=${SLURM_RESTART_COUNT:-0} host=$(hostname) $(date)"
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
export SFINCS_BIN=$(cat $REPO/hpc/production_engine.txt)
unset SFINCS_SIF NJ_SWOMP_WAVEFRONT
[ -x "$SFINCS_BIN" ] || { echo "🔴 SFINCS_BIN=$SFINCS_BIN not executable"; exit 2; }
grep -q -i "emerald\|6538Y\|8592\|8562" /proc/cpuinfo || echo "⚠️ not an emeraldrapids CPU: $(grep -m1 'model name' /proc/cpuinfo)"
echo "engine bin:$SFINCS_BIN  cpu: $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2)"

L=logs/paper_runs_2026-11-30
O=$L/out; mkdir -p $O $L/job
D12=nj2w_bed2012_final; D26=nj2w_bed2026_final
S12=struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright
S26=struct-cohansey-checkvalve+weir-dikes-levees+weir-nwbulkhead+weir-seabright
P12=p4-premier+river-iv+$S12; N12=p4-nowaves+river-iv+$S12
P26=p4-premier+river-iv+$S26; N26=p4-nowaves+river-iv+$S26
srt() { echo "$1" | tr '+' '\n' | sort | paste -sd+; }   # CLAUDE.md §6 name order
# ARM table: domain|arm|kind(on/off)|pair domain|pair arm|declared delta (fields that differ from the pair)
row() { echo "$1|$(srt "$2")|$3|$4|$5|$6"; }
P201_12=p4-premier+$S12; P201_26=p4-premier+$S26
case $LANE in
0) ARMS=(
   "$(row $D12 $P12 on nj2w_bed2012 $P201_12 subgrid_from,discharge_from)"
   "$(row $D12 p4-premier+rain-off+river-iv+$S12 on $D12 $P12 rain)"
   "$(row $D12 $P12+wave-nowavemaker on $D12 $P12 waves)"
   "$(row $D12 $N12 off $D12 $P12 waves)" ) ;;
1) ARMS=(
   "$(row $D12 null-rhoa1.2501+$P12 on $D12 $P12 rhoa)"
   "$(row $D12 null-rhoa1.2499+$P12 on $D12 $P12 rhoa)"
   "$(row $D12 null-rhoa1.2502+$P12 on $D12 $P12 rhoa)"
   "$(row $D12 $N12+wind-era5 off $D12 $N12 meteo_from)" ) ;;
2) ARMS=(
   "$(row $D12 null-rhoa1.2498+$P12 on $D12 $P12 rhoa)"
   "$(row $D12 $P12+tide-epoch0115 on $D12 $P12 boundary_point_offsets)"
   "$(row $D12 $P12+wave-niter400 on $D12 $P12 waves)"
   "$(row $D12 $N12+tide-epoch0115 off $D12 $N12 boundary_point_offsets)" ) ;;
3) ARMS=(
   "$(row $D26 $P26 on nj2w_bed2026 $P201_26 subgrid_from,discharge_from)"
   "$(row $D26 $N26 off $D26 $P26 waves)"
   "$(row $D12 p4-nowaves+river-off+$S12 off $D12 $N12 discharge_from)" ) ;;
*) echo "🔴 no lane $LANE"; exit 2 ;;
esac
# READS (run by whichever lane finds both runs done): domain|A|B|kind (pair = paired HWM by basin; band = his peaks)
READS=(
  "$D12|$(srt p4-premier+rain-off+river-iv+$S12)|$P12|pair"
  "$D12|$(srt $P12+wave-nowavemaker)|$P12|pair"
  "$D12|$(srt $P12+wave-niter400)|$P12|pair"
  "$D12|$(srt $P12+tide-epoch0115)|$P12|pair"
  "$D12|$N12|$P12|pair"
  "$D12|$(srt $N12+wind-era5)|$N12|pair"
  "$D12|$(srt p4-nowaves+river-off+$S12)|$N12|pair"
  "$D12|$(srt $N12+tide-epoch0115)|$N12|pair"
  "$D26|$N26|$P26|pair"
  "$D12|$(srt null-rhoa1.2501+$P12),$(srt null-rhoa1.2499+$P12),$(srt null-rhoa1.2502+$P12),$(srt null-rhoa1.2498+$P12)|$P12|band"
)
FAILED=()
step() { echo "== $1 $(date)"; /usr/bin/time -f "   $1: %e s  maxRSS %M KB" "${@:2}"; local rc=$?; [ "$rc" -eq 0 ] || { echo "🔴 $1 exit $rc"; FAILED+=("$1"); }; return $rc; }

clean_solved() {   # a full, uninterrupted 72 h solve with the audit's WHOLE
  local R=$1
  [ -f $R/engine.txt ] && [ -f $R/restart_history.txt ] && [ ! -d $R/restart_segments ] || return 1
  grep -q "'segments': 0" $R/restart_history.txt || return 1
  NJ_DOMAIN=$2 python -m nj_sfincs.premier $R 2>/dev/null | grep -q "output WHOLE" || return 1
  python - $R <<'PY'
import sys, netCDF4 as nc
for f in ("sfincs_map.nc", "sfincs_his.nc"):
    d = nc.Dataset(f"{sys.argv[1]}/{f}"); t = float(d["time"][-1])
    if abs(t - 259200.0) > 1: print(f"   {f} ends at {t} s, not 259200"); sys.exit(1)
PY
}

run_arm() {   # $1 = table row
  IFS='|' read -r DOM ARM KIND PDOM PAIR DELTA <<< "$1"
  export NJ_DOMAIN=$DOM
  local X=experiments/$DOM R=experiments/$DOM/$ARM OA=$O/$DOM/$ARM
  mkdir -p $OA
  echo; echo "######## lane $LANE: $DOM / $ARM  (kind $KIND; pair $PDOM / $PAIR; delta $DELTA)  -> $OA"
  [ -f $OA/done ] && { echo "== done earlier — skipped"; return 0; }
  # registry: the arm exists and differs from its pair ONLY in the declared delta; print the inputs the checks use
  python - "$DOM" "$ARM" "$PDOM" "$PAIR" "$DELTA" > $OA/registry.txt 2>&1 <<'PY' || { cat $OA/registry.txt; echo "🔴 registry check failed"; return 1; }
import sys
from nj_sfincs.experiments import experiments, HAS_DISCHARGE_FROM
dom, arm, pdom, pair, delta = sys.argv[1:]
assert HAS_DISCHARGE_FROM, "Experiment.discharge_from missing: apply logs/paper_runs_2026-11-30/patch/discharge_from.patch"
e, p = experiments(dom)[arm], experiments(pdom)[pair]
d = {k for k in e.__dataclass_fields__ if k not in ("name", "description") and getattr(e, k) != getattr(p, k)}
want = set(x for x in delta.split(",") if x)
assert d == want, (sorted(d), sorted(want))
print("WEIR", e.weir_from)
print("DIS", e.discharge_from)
print("RHOA", e.rhoa if e.rhoa is not None else 1.25)
print("WAVES", int(e.waves.use_waves))
print("NITER", e.waves.snapwave_niter if e.waves.use_waves and e.waves.tune_physics else "")
print("BPO", "yes" if e.boundary_point_offsets is not None else "no")
print(f"   registered; differs from {pdom}/{pair} in {sorted(d)} only")
PY
  tail -1 $OA/registry.txt
  local WEIR DIS RHOA WAV NITER BPO
  WEIR=$(awk '$1=="WEIR"{print $2}' $OA/registry.txt); DIS=$(awk '$1=="DIS"{print $2}' $OA/registry.txt)
  RHOA=$(awk '$1=="RHOA"{print $2}' $OA/registry.txt); WAV=$(awk '$1=="WAVES"{print $2}' $OA/registry.txt)
  NITER=$(awk '$1=="NITER"{print $2}' $OA/registry.txt); BPO=$(awk '$1=="BPO"{print $2}' $OA/registry.txt)
  case "$KIND$WAV" in on1|off0) ;; *) echo "🔴 kind $KIND but use_waves=$WAV"; return 1 ;; esac

  if clean_solved $R $DOM; then
    echo "== cleanly solved — skipped"
  else
    [ -e $R ] && echo "== $R exists but is not a clean full solve — re-staging FRESH, solving from t = 0"
    step stage python -u - "$ARM" > $OA/stage.log 2>&1 <<'PY' || { tail -30 $OA/stage.log; return 1; }
import sys
from nj_sfincs.config import BaseConfig
import run_experiments as rx
print("staged", rx.prepare_experiment(sys.argv[1], BaseConfig()))
PY
    python -m nj_sfincs.premier $R > $OA/staged_audit.txt 2>&1
    grep -E "^ +OK " $OA/staged_audit.txt | grep -qF "/$ARM " || { echo "🔴 staged dir has no OK audit line"; tail -3 $OA/staged_audit.txt; return 1; }
    grep -q -E "^dtrstout += +21600" $R/sfincs.inp || { echo "🔴 dtrstout not 21600"; return 1; }
    grep -q -E "^snapwave += +$WAV" $R/sfincs.inp || { echo "🔴 snapwave != $WAV"; return 1; }
    grep -q -E "^rhoa += +$RHOA\$" $R/sfincs.inp || { echo "🔴 rhoa != $RHOA: $(grep ^rhoa $R/sfincs.inp)"; return 1; }
    [ -z "$NITER" ] || grep -q -E "^snapwave_niter += +$NITER\$" $R/sfincs.inp || { echo "🔴 snapwave_niter != $NITER"; return 1; }
    cmp -s $R/sfincs.weir $WEIR || { echo "🔴 staged sfincs.weir != $WEIR"; return 1; }
    cmp -s $R/sfincs_netsrcdisfile.nc $DIS || { echo "🔴 staged discharge != $DIS"; return 1; }
    [ -f $R/discharge_from.json ] || { echo "🔴 no discharge_from.json"; return 1; }
    [ "$BPO" = no ] || [ -f $R/boundary_point_offsets.json ] || { echo "🔴 no boundary_point_offsets.json"; return 1; }
    [ "$KIND" = off ] || [ -f $R/sfincs.wvm ] || grep -q "wave-nowavemaker" <<< "$ARM" || { echo "🔴 no sfincs.wvm"; return 1; }
    # the engine's weir u/v count on THIS bed (float32 rule; CLAUDE.md §5: per bed, not per mesh)
    python logs/walls_elizabeth_rahway_2026-11-05/engine_snap_f32.py $R $R/sfincs.weir > $OA/weir_predict.txt 2>&1
    grep -o "ENGINE [0-9]*" $OA/weir_predict.txt | head -1 | awk '{print $2}' > $OA/weir_predicted
    echo "   predicted engine weir u/v: $(cat $OA/weir_predicted)"
    step solve bash hpc/sfincs_run.slurm $R > $OA/solve.log 2>&1 || return 1
    clean_solved $R $DOM || { echo "🔴 not a clean full solve (read $OA/solve.log, $R/restart_history.txt)"; return 1; }
  fi
  local n w
  n=$(grep -o "[0-9]* structure u/v points found" $R/sfincs.log | grep -o "^[0-9]*")
  echo "   engine weir u/v: ${n:-none} (predicted $(cat $OA/weir_predicted 2>/dev/null))"
  [ "${n:-0}" = "$(cat $OA/weir_predicted 2>/dev/null)" ] || echo "⚠️ weir u/v differs from the prediction — scoring anyway; read it (CLAUDE.md §5)"
  echo "${n:-none}" > $OA/weir_engine
  w=$(grep "Number of wavemaker u/v points" $R/sfincs.log | grep -o "[0-9]*$"); echo "   wavemaker u/v: ${w:-none}"
  if [ "$KIND" = on ]; then   # SnapWave calls that hit the iteration cap (A3 F1)
    awk '/Computing SnapWave at t/{n++} /ended at iteration/{c++; ok=$NF+0; if (lo==""||ok<lo) lo=ok} END{printf "   SnapWave calls %d, capped %d, lowest %%ok at a cap %s\n", n, c, lo}' $R/sfincs.log | tee $OA/snapwave_caps.txt
  fi
  python -m nj_sfincs.premier $R > $OA/audit.txt 2>&1; tail -1 $OA/audit.txt
  grep -E "^(label|host|job_id|restart_count|threads|cpu_model|nj_swomp_wavefront|swomp_wavefront_log|repo_commit|repo_dirty)" $R/engine.txt
  if grep -q "^$ARM," $X/metrics.csv 2>/dev/null && [ $R/floodmap_hmax_lev3.tif -nt $R/sfincs_map.nc ]; then echo "== validated — skipped"; else
    step validate flock $X/.metrics.lock python run_experiments.py --experiments "$ARM" --validate-only --no-gallery > $OA/validate.log 2>&1 || return 1
  fi
  date > $OA/done
}

do_reads() {
  local i DOM A B KIND T ok a
  for i in "${!READS[@]}"; do
    IFS='|' read -r DOM A B KIND <<< "${READS[$i]}"
    T=$(printf "%02d" $i); [ -f $O/read_$T.done ] && continue
    ok=1; for a in ${A//,/ } $B; do [ -f $O/$DOM/$a/done ] || ok=0; done
    [ $ok = 1 ] || continue
    (
      flock -n 9 || exit 0
      export NJ_DOMAIN=$DOM
      echo "== read $KIND: $DOM  $A  vs  $B" | tee $O/read_$T.txt
      if [ $KIND = pair ]; then
        step read_$T python -u scripts/paired_hwm_bootstrap.py "$A" "$B" --by-basin >> $O/read_$T.txt 2>&1
      else
        step read_$T python -u $L/read_null_band.py experiments/$DOM/$B $(for a in ${A//,/ }; do echo experiments/$DOM/$a; done) >> $O/read_$T.txt 2>&1
      fi && date > $O/read_$T.done
    ) 9> $O/read_$T.lock
  done
}

for a in "${ARMS[@]}"; do run_arm "$a" || FAILED+=("$(echo "$a" | cut -d'|' -f1-2)"); done
do_reads
# the cross-CPU repeat (sandy_repeat_icelake.slurm) byte-compares itself when the premier is done; if it finished
# first, lane 0 does it here.
if [ "$LANE" = 0 ] && [ -f $O/repeat_solved ] && [ ! -f $O/repeat_compare.done ]; then
  RP=experiments/$D12/$(srt null-repeat+$P12)
  python $REPO/logs/snapwave_fullrun_2026-11-01/fullrun_compare.py experiments/$D12/$P12 $RP $O/repeat_compare.json > $O/repeat_compare.txt 2>&1
  echo "== cross-CPU repeat byte compare exit $? (0 = bit-identical): $O/repeat_compare.txt"; date > $O/repeat_compare.done
fi
echo "== lane $LANE done $(date); failed: ${FAILED[*]:-none}"
[ ${#FAILED[@]} -eq 0 ]
