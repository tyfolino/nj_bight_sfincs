#!/bin/bash
# Breaking-fix cuts (user 12-18; design logs/gammax_review_2026-12-18/REPORT.md §5 Step 2; README.md here).
# ONE job: a 0-40 h spin-up of the 3.0 SnapWave setup (mask + flux, gammax 2, miche-2) that writes a restart file
# at hour 40, then four 12 h cuts (hours 40-52, the storm peak) that all resume from that file, one after another
# at 64 threads: D0m2 (baseline), D0m3 (new engine, switch off: T0), D1 (hk_uncapped), D2 (hk_uncapped + Baldock
# cubic form). Then read_cuts.py + the review's clip census + the SnapWave call log per cut. ~4-5 h.
# Submit from the repo root:
#   md5sum scripts/engine_gate.py nj_sfincs/restart.py logs/breaking_fix_2026-12-18/{cuts.slurm,set_window.py,read_cuts.py} \
#     logs/gammax_review_2026-12-18/clip_census.py logs/snapwave_theories_2026-12-14/log_calls.py \
#     > logs/breaking_fix_2026-12-18/expected.md5
#   EXPECT_MD5=logs/breaking_fix_2026-12-18/expected.md5 sbatch logs/breaking_fix_2026-12-18/cuts.slurm
#SBATCH -J brk_cuts
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -c 64
#SBATCH --mem=200G
#SBATCH -t 8:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/breaking_fix_2026-12-18/cuts_%j.out
set -uo pipefail
REPO=/cache/home/tpj8/nj_bight_sfincs
cd $REPO
ENV=${NJ_TOOLCHAIN:-$HOME/nj_sandy_sfincs}/micromamba/envs/sfincs
export PATH=$ENV/bin:$PATH PYTHONPATH=$REPO NJ_ROOT=$REPO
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
export HDF5_USE_FILE_LOCKING=FALSE

SRC=/scratch/tpj8/engine_gate/snapwave_full72_2026-12-14/premier      # the scored mask + flux premier (apex closed)
B=/scratch/tpj8/engine_gate/breaking_fix_2026-12-18
H=logs/breaking_fix_2026-12-18
OUT=$H/out
NATIVE=$HOME/nj_sandy_sfincs/sfincs-native
MICHE2=$NATIVE/v2.3.3-winddir-igk-igseed-wmseed-swomp-2-miche-2-gf11/bin/sfincs
MICHE3=$NATIVE/v2.3.3-winddir-igk-igseed-wmseed-swomp-2-miche-3-gf11/bin/sfincs
EDGES=logs/snapwave_score_2026-12-17/out/edges_warm.npz
RST=$B/spin/sfincs.20121029.160000.rst
TSTOP="20121030 040000"
NT=$(python -c "import os; print(len(os.sched_getaffinity(0)))")
mkdir -p $B $OUT

# the engines must be the ones the README names
echo "58c56db70e82a76e6b87fd56202e27db0f20b39fd16711a8916e2b3cd20b0ed5  $MICHE2" > $OUT/engines.sha256
echo "634feaa525b538c12ce91a12d2e80c0eb779250e4feb8bcfbe9d8de4b7eac5c9  $MICHE3" >> $OUT/engines.sha256
sha256sum -c $OUT/engines.sha256 || { echo "🔴 engine sha256 mismatch — refusing"; exit 3; }

ok() { grep -q "^exit *0$" $B/$1/gate_run.txt 2>/dev/null; }   # gate_run.txt is written on failure too
solve() {   # <name> <engine>
  local W=$B/$1
  if ok $1; then echo "== $1 solved already"; return 0; fi
  rm -f $W/sfincs_map.nc $W/sfincs_his.nc $W/sfincs.log
  echo "== solve $1 ($(basename $(dirname $(dirname $2)))) on $NT threads $(date)"
  python scripts/engine_gate.py run $W --bin "$2" --threads $NT > $OUT/${1}_run.txt 2>&1
  local rc=$?
  rm -f $W/snapwave.upw      # 4.6 GB rebuildable runtime table
  [ $rc -eq 0 ] && ok $1 || { echo "🔴 $1 solve failed (exit $rc)"; return 1; }
  echo "== $1 solved $(date)"
}

# ── spin-up: hours 0-40, one restart file at hour 40 ──
if [ ! -f $B/spin/sfincs.inp ]; then
  python scripts/engine_gate.py make $SRC $B/spin --hours 40 || exit 4
  python $H/set_window.py $B/spin --dtrstout 144000 || exit 4
fi
solve spin $MICHE2 || exit 5
[ -f $RST ] || { echo "🔴 no $RST after the spin-up — refusing the cuts"; ls $B/spin; exit 5; }

# ── the four cuts, hours 40-52 ──
declare -A ENG=([D0m2]=$MICHE2 [D0m3]=$MICHE3 [D1]=$MICHE2 [D2]=$MICHE3)
declare -A SETS=([D0m2]="" [D0m3]="" [D1]="--set snapwave_nj_hk_uncapped=1" \
                 [D2]="--set snapwave_nj_hk_uncapped=1 --set snapwave_baldock_opt=2")
for c in D0m2 D0m3 D1 D2; do
  if [ ! -f $B/$c/sfincs.inp ]; then
    python scripts/engine_gate.py make $SRC $B/$c || exit 4
    python $H/set_window.py $B/$c --resume $RST --tstop "$TSTOP" ${SETS[$c]} || exit 4
  fi
  grep -E "^(tstart|tstop|tspinup|rstfile|snapwave_nj_|snapwave_baldock|snapwave_gammax)" $B/$c/sfincs.inp
  solve $c ${ENG[$c]} || continue
  grep -m3 "nj-miche" $B/$c/sfincs.log
done

# ── reads ──
for c in D0m2 D0m3 D1 D2; do
  ok $c || continue
  python logs/snapwave_theories_2026-12-14/log_calls.py $B/$c/sfincs.log > $OUT/${c}_log_calls.txt 2>&1 || true
  K=$(python -c "
import netCDF4 as nc; d = nc.Dataset('$B/$c/sfincs_map.nc')
t = [x.strftime('%Y-%m-%d %H') for x in nc.num2date(d['time'][:], d['time'].units)]
print(' '.join(str(t.index(h)) for h in ('2012-10-29 22', '2012-10-30 00', '2012-10-30 02') if h in t))")
  python logs/gammax_review_2026-12-18/clip_census.py $B/$c 2.0 $K > $OUT/${c}_clip_census.txt 2>&1 || true
done
python scripts/engine_gate.py compare $B/D0m2 $B/D0m3 --json $OUT/T0_compare.json > $OUT/T0_compare.txt 2>&1 || true
python $H/read_cuts.py $B > $OUT/read_cuts.txt 2>&1 || echo "🔴 read_cuts failed"
cat $OUT/read_cuts.txt
echo "== done $(date)"
