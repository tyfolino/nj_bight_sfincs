#!/bin/bash
#SBATCH -J up_repeat
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -c 64
#SBATCH --mem=200G
#SBATCH -t 6:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/engine_upstream_2026-12-21/repeat_%j.out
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
# ── Seeds-port repeat test (2026-12-21, README §4): 1 h cold cuts of the 2.1.0 premier inputs (breaking_fix spin),
# IG on + wavemaker. Q1/Q2 = upstream + nj-igseed-1 + nj-wmseed-1 (must be BIT-IDENTICAL); P1/P2 = upstream stock
# (unseeded Herbers + wavemaker draws: expected to differ). 4 runs side by side, 16 threads each.
export HDF5_USE_FILE_LOCKING=FALSE
H=logs/engine_upstream_2026-12-21
OUT=$H/out; mkdir -p $OUT
B=/scratch/tpj8/engine_gate/breaking_fix_2026-12-18
G=/scratch/tpj8/engine_gate/engine_upstream_2026-12-21; mkdir -p $G
NATIVE=$HOME/nj_sandy_sfincs/sfincs-native
UP=$NATIVE/up-2c4301b6-stock-gf11/bin/sfincs
SEEDS=$NATIVE/up-2c4301b6-seeds-1-gf11/bin/sfincs
for f in $UP $SEEDS $B/spin/sfincs.inp; do [ -e $f ] || { echo "🔴 missing $f"; exit 4; }; done
sha256sum $UP $SEEDS | tee $OUT/repeat_engines.sha256
ok() { [ -f $G/$1/gate_run.txt ] && grep -q "^exit *0" $G/$1/gate_run.txt; }
solve() {   # <name> <engine> <threads> <cpu list>
  local W=$G/$1
  if ok $1; then echo "== $1 solved already"; return 0; fi
  rm -f $W/sfincs_map.nc $W/sfincs_his.nc $W/sfincs.log $W/gate_run.txt
  echo "== solve $1 ($(basename $(dirname $(dirname $2)))) on $3 threads [cpus $4] $(date +%T)"
  timeout 5h taskset -c "$4" python scripts/engine_gate.py run $W --bin "$2" --threads $3 > $OUT/${1}_run.txt 2>&1
  rm -f $W/snapwave.upw
  ok $1 && echo "== $1 solved $(date +%T)" || echo "🔴 $1 solve failed ($OUT/${1}_run.txt)"
}
for q in Q1 Q2 P1 P2; do [ -f $G/$q/sfincs.inp ] || python scripts/engine_gate.py make $B/spin $G/$q --hours 1 || exit 4; done
solve Q1 $SEEDS 16 0-15  & A=$!
solve Q2 $SEEDS 16 16-31 & C=$!
solve P1 $UP    16 32-47 & E=$!
solve P2 $UP    16 48-63 & F=$!
wait $A $C $E $F
grep -m2 "Rev:" $G/Q1/sfincs.log || true
for pr in "Q1 Q2" "P1 P2" "P1 Q1"; do set -- $pr
  python scripts/engine_gate.py compare $G/$1 $G/$2 --json $OUT/repeat_$1_vs_$2.json > $OUT/repeat_$1_vs_$2.txt 2>&1
  echo "== $1 vs $2: compare exit $? (0 STRICT / 1 ACCEPT / 2 FAIL)"; tail -12 $OUT/repeat_$1_vs_$2.txt
done
for c in Q1 P1; do python logs/snapwave_theories_2026-12-14/log_calls.py $G/$c/sfincs.log > $OUT/repeat_${c}_log_calls.txt 2>&1 || true; done
du -sh $G
echo "== done $(date)"
