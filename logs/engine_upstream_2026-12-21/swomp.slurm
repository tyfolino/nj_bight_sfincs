#!/bin/bash
#SBATCH -J up_swomp
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH --constraint=emeraldrapids
#SBATCH -N 1
#SBATCH -c 64
#SBATCH --mem=200G
#SBATCH -t 4:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/engine_upstream_2026-12-21/swomp_%j.out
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
# ── Sweep-port acceptance (2026-12-21, README §6): the wavefront sweep (nj-swomp-1 + nj-swomp-2) ported onto
# upstream 2c4301b + our seeds. All runs under $G (outside experiments/), one at a time unless noted.
#   T  toys (4,560 faces, 2 quadtree levels, IG + wavemaker; + Neumann sides; + wind 5° bins): serial build at
#      1 thread = the reference; serial at 16 / 64; port at 1 (serial path), 1 forced level schedule, 2, 4, 16, 64.
#   W  nj2w 2.1.0-premier inputs (breaking_fix spin), 1 h cold: port at 64 (and, last, 16) threads vs Q1 (serial seeds
#      build, 16 threads, repeat job 65680304). Pace vs R0 (stock serial, 64 threads alone, gate job 65680205).
#   J  nj3r_bed2012b waves-on premier inputs, 1 h cold: port at 64, then the serial seeds build at 64.
export HDF5_USE_FILE_LOCKING=FALSE OMP_STACKSIZE=1G
unset NJ_SWOMP_WAVEFRONT
H=logs/engine_upstream_2026-12-21
OUT=$H/out; mkdir -p $OUT
G=/scratch/tpj8/engine_gate/engine_upstream_2026-12-21/swomp; mkdir -p $G
NATIVE=$HOME/nj_sandy_sfincs/sfincs-native
SER=$NATIVE/up-2c4301b6-seeds-1-gf11/bin/sfincs
NEW=$NATIVE/up-2c4301b6-seeds-swomp-1-gf11/bin/sfincs
B=/scratch/tpj8/engine_gate/breaking_fix_2026-12-18/spin
Q1=/scratch/tpj8/engine_gate/engine_upstream_2026-12-21/Q1
J3=$REPO/experiments/nj3r_bed2012b/p4-premier+river-iv+struct-registry2012
CMP="python $H/swomp_bitcmp.py"
for f in $SER $NEW $B/sfincs.inp $Q1/sfincs_map.nc $G/toy_src/ig_wm_neu/sfincs.nc; do [ -e $f ] || { echo "🔴 missing $f"; exit 4; }; done
sha256sum $SER $NEW | tee $OUT/swomp_engines.sha256
echo "cpu: $(grep -m1 'model name' /proc/cpuinfo | cut -d: -f2)"
du -sh $G 2>/dev/null

# ── T: toys ──
for c in ig_wm ig_wm_wind5 ig_wm_neu ig_wm_neu_wind5; do
  for v in ser_1 ser_16 ser_64 new_1 newwf_1 new_2 new_4 new_16 new_64; do
    d=$G/toy/${c}__$v
    if [ -f $d/done.txt ]; then continue; fi
    rm -rf $d; mkdir -p $G/toy; cp -a $G/toy_src/$c $d
    bin=$NEW; [ ${v%_*} = ser ] && bin=$SER
    wf=; [ ${v%_*} = newwf ] && wf=1
    t0=$(date +%s.%N)
    (cd $d && env ${wf:+NJ_SWOMP_WAVEFRONT=1} OMP_NUM_THREADS=${v#*_} $bin > sfincs_stdout.txt 2>&1) \
      || { echo "🔴 toy $c $v failed"; tail -5 $d/sfincs_stdout.txt; continue; }
    t1=$(date +%s.%N)
    printf "%s %s wall %.1f s | %s\n" $c $v $(awk "BEGIN{print $t1 - $t0}") "$(grep -h 'nj-swomp-2' $d/sfincs.log | head -1 | tr -s ' ')" | tee $d/done.txt
  done
done
{
  for c in ig_wm ig_wm_wind5 ig_wm_neu ig_wm_neu_wind5; do
    r=$G/toy/${c}__ser_1
    $CMP $r $G/toy/${c}__{ser_16,ser_64,new_1,newwf_1,new_2,new_4,new_16,new_64}
    echo "   $c exit $?"
  done
  echo "-- negative control (Neumann sides vs none, serial build; must DIFFER):"
  $CMP $G/toy/ig_wm__ser_1 $G/toy/ig_wm_neu__ser_1; echo "   exit $?"
} 2>&1 | tee $OUT/swomp_toys.txt

ok() { [ -f $G/$1/gate_run.txt ] && grep -q "^exit *0" $G/$1/gate_run.txt; }
solve() {   # <name> <engine> <threads> <cpu list>
  local W=$G/$1
  if ok $1; then echo "== $1 solved already"; return 0; fi
  rm -f $W/sfincs_map.nc $W/sfincs_his.nc $W/sfincs.log $W/gate_run.txt
  echo "== solve $1 ($(basename $(dirname $(dirname $2)))) on $3 threads [cpus $4] $(date +%T)"
  timeout 150m taskset -c "$4" python scripts/engine_gate.py run $W --bin "$2" --threads $3 > $OUT/swomp_${1}_run.txt 2>&1
  rm -f $W/snapwave.upw
  ok $1 && echo "== $1 solved $(date +%T)" || echo "🔴 $1 solve failed ($OUT/swomp_${1}_run.txt)"
  grep -h "nj-swomp-2\|SnapWave at t\|Total time\|Time in input\|Time in SnapWave" $W/sfincs.log 2>/dev/null | tr -s ' ' || true
}
pace() { grep -h "wall_s\|threads\|host" $G/$1/gate_run.txt 2>/dev/null | tr '\n' ' '; echo; }

# ── W: nj2w, 1 h cold ──
for w in W64 W16; do [ -f $G/$w/sfincs.inp ] || python scripts/engine_gate.py make $B $G/$w --hours 1 || exit 4; done
solve W64 $NEW 64 0-63
$CMP $Q1 $G/W64 2>&1 | tee $OUT/swomp_W64_vs_Q1.txt
python scripts/engine_gate.py compare $Q1 $G/W64 --json $OUT/swomp_W64_vs_Q1.json > $OUT/swomp_W64_vs_Q1_gate.txt 2>&1 || true
echo "pace W64: $(pace W64) | R0 (stock serial, 64 thr): $(grep -h 'wall_s\|host' /scratch/tpj8/engine_gate/engine_upstream_2026-12-21/R0/gate_run.txt | tr '\n' ' ')"

# ── J: nj3r, 1 h cold (inputs hard-linked from the waves-on premier; outputs are never linked, so the 30-min
#      young-map guard -- there for a source still being WRITTEN -- is waived for this inputs-only cut) ──
if [ -f $J3/sfincs.inp ]; then
  for j in J64 JS64; do
    [ -f $G/$j/sfincs.inp ] || python -c "import sys; sys.path.insert(0, 'scripts'); import engine_gate as g; g.STALE_MIN = 0; g.make(sys.argv[1], sys.argv[2], 1.0)" $J3 $G/$j || exit 4
  done
  solve J64 $NEW 64 0-63
  solve JS64 $SER 64 0-63
  $CMP $G/JS64 $G/J64 2>&1 | tee $OUT/swomp_J64_vs_JS64.txt
  echo "pace J64: $(pace J64) | JS64: $(pace JS64)"
else
  echo "🔴 no nj3r source at $J3 — J skipped"
fi
# W16 last (the least needed: toys cover 1-64 threads; W64 vs Q1 covers the real domain)
solve W16 $NEW 16 0-15
$CMP $Q1 $G/W16 2>&1 | tee $OUT/swomp_W16_vs_Q1.txt
du -sh $G
echo "== done $(date)"
