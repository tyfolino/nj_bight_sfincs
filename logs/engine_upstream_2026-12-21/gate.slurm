#!/bin/bash
#SBATCH -J up_gate
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -c 64
#SBATCH --mem=240G
#SBATCH -t 24:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/engine_upstream_2026-12-21/gate_%j.out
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
# ── Upstream-engine gate (2026-12-21, logs/engine_upstream_2026-12-21/README.md) ──
# R0: 1 h cold cut on the upstream stock engine -> reader_check (do our readers read its output?).
# Then FIVE cuts side by side (taskset core sets): PEAK (resume from the breaking_fix spin's hour-40 restart, 40-52 h)
# N2 = our miche-2 with rhoa 1.2501 (the noise band vs D0m2), U999 = upstream stock, U2 = upstream + gammax 2;
# COLD (0-6 h) S999 / S2 (S2 also writes a 3 h restart file, for the restart reader). Reads: read_gate.py + helpers.
export HDF5_USE_FILE_LOCKING=FALSE
H=logs/engine_upstream_2026-12-21
OUT=$H/out; mkdir -p $OUT
B=/scratch/tpj8/engine_gate/breaking_fix_2026-12-18
G=/scratch/tpj8/engine_gate/engine_upstream_2026-12-21; mkdir -p $G
NATIVE=$HOME/nj_sandy_sfincs/sfincs-native
UP=$NATIVE/up-2c4301b6-stock-gf11/bin/sfincs
MICHE2=$NATIVE/v2.3.3-winddir-igk-igseed-wmseed-swomp-2-miche-2-gf11/bin/sfincs
RST=$B/spin/sfincs.20121029.160000.rst
TSTOP="20121030 040000"
SW=logs/breaking_fix_2026-12-18/set_window.py
for f in $UP $MICHE2 $RST $B/spin/sfincs.inp $B/D0m2/sfincs_map.nc; do [ -e $f ] || { echo "🔴 missing $f"; exit 4; }; done
sha256sum $UP $MICHE2 | tee $OUT/engines.sha256
ok() { [ -f $G/$1/gate_run.txt ] && grep -q "^exit *0" $G/$1/gate_run.txt; }
solve() {   # <name> <engine> <threads> <cpu list>
  local W=$G/$1
  if ok $1; then echo "== $1 solved already"; return 0; fi
  rm -f $W/sfincs_map.nc $W/sfincs_his.nc $W/sfincs.log $W/gate_run.txt
  echo "== solve $1 ($(basename $(dirname $(dirname $2)))) on $3 threads [cpus $4] $(date +%T)"
  timeout 22h taskset -c "$4" python scripts/engine_gate.py run $W --bin "$2" --threads $3 > $OUT/${1}_run.txt 2>&1
  local rc=$?
  rm -f $W/snapwave.upw      # 4.6 GB rebuildable runtime table
  ok $1 && echo "== $1 solved $(date +%T)" || echo "🔴 $1 solve failed (rc $rc; $OUT/${1}_run.txt)"
}
# ── R0: reader check on a 1 h cold cut ──
if [ ! -f $G/R0/sfincs.inp ]; then python scripts/engine_gate.py make $B/spin $G/R0 --hours 1 || exit 4; fi
solve R0 $UP 64 0-63
python $H/reader_check.py $G/R0 $B/spin > $OUT/reader_check_R0.txt 2>&1 || true
cat $OUT/reader_check_R0.txt
ok R0 || { echo "🔴 the upstream engine did not finish a 1 h cut — stopping before the five"; exit 5; }
grep -m1 -iE "took|seconds" $G/R0/sfincs.log || true
# ── make the five ──
mk_peak() {   # <name> [--set K=V ...]
  local n=$1; shift
  [ -f $G/$n/sfincs.inp ] && return 0
  python scripts/engine_gate.py make $B/spin $G/$n || exit 4
  python $SW $G/$n --resume $RST --tstop "$TSTOP" "$@" || exit 4
}
mk_peak N2 --set rhoa=1.2501
mk_peak U999
mk_peak U2 --set snapwave_gammax=2
[ -f $G/S999/sfincs.inp ] || python scripts/engine_gate.py make $B/spin $G/S999 --hours 6 || exit 4
if [ ! -f $G/S2/sfincs.inp ]; then
  python scripts/engine_gate.py make $B/spin $G/S2 --hours 6 --set snapwave_gammax=2 || exit 4
  python $SW $G/S2 --dtrstout 10800 || exit 4
fi
for c in N2 U999 U2 S999 S2; do
  echo "-- $c: $(grep -E '^(tstart|tstop|tspinup|rstfile|dtrstout|rhoa|snapwave_gammax|snapwave_nj_)' $G/$c/sfincs.inp | sed 's/  */ /g' | tr '\n' ';')"
done
# ── solve the five side by side (64 cores) ──
solve U999 $UP     14 0-13  & P1=$!
solve U2   $UP     14 14-27 & P2=$!
solve N2   $MICHE2 12 28-39 & P3=$!
solve S999 $UP     12 40-51 & P4=$!
solve S2   $UP     12 52-63 & P5=$!
wait $P1 $P2 $P3 $P4 $P5
# ── reads ──
for c in N2 U999 U2 S999 S2; do
  [ -f $G/$c/sfincs.log ] && python logs/snapwave_theories_2026-12-14/log_calls.py $G/$c/sfincs.log > $OUT/${c}_log_calls.txt 2>&1 || true
done
python $H/reader_check.py $G/S2 $B/spin > $OUT/reader_check_S2.txt 2>&1 || true
for c in N2 U999 U2; do
  ok $c && python scripts/engine_gate.py compare $B/D0m2 $G/$c --json $OUT/${c}_vs_D0m2.json > $OUT/${c}_vs_D0m2.txt 2>&1 || true
done
EDG=logs/snapwave_score_2026-12-17/out/edges_warm.npz
for c in U999 U2; do
  ok $c || continue
  python logs/snapwave_full72_2026-12-14/approx_gauges.py $B/D0m2 $G/$c $G/N2 > $OUT/${c}_approx_gauges.txt 2>&1 || true
  python logs/snapwave_full72_2026-12-14/approx_hwm.py $EDG $B/D0m2 $G/$c $G/N2 > $OUT/${c}_approx_hwm.txt 2>&1 || true
  K=$(python -c "
import netCDF4 as nc; d = nc.Dataset('$G/$c/sfincs_map.nc')
t = [x.strftime('%Y-%m-%d %H') for x in nc.num2date(d['time'][:], d['time'].units)]
print(' '.join(str(t.index(h)) for h in ('2012-10-29 22', '2012-10-30 00', '2012-10-30 02') if h in t))" 2>/dev/null)
  [ -n "$K" ] && python logs/gammax_review_2026-12-18/clip_census.py $G/$c 2.0 $K > $OUT/${c}_clip_census.txt 2>&1 || true
done
python $H/read_gate.py $G $B > $OUT/read_gate.txt 2>&1 || echo "🔴 read_gate failed"
cat $OUT/read_gate.txt
du -sh $G
echo "== done $(date)"
