#!/bin/bash
# Score the three 72 h SnapWave candidates that sw_score (65419406) and sw_gammax (65427070) solve but cannot score
# (their scoring steps hit the floodmap bug fixed in logs/snapwave_score_2026-12-17/score_run.sh; they fail without
# writing). Runs after BOTH end (afterany), sequentially, ~1 h per run: floodmap → pair vs 2.1.0 → pair vs mask + flux
# → p26 keys. Mask + flux itself is scored inside sw_score's allocation (srun, 12-17).
# Submit from the repo root:
#   md5sum logs/snapwave_gammax_2026-12-17/score_all.slurm logs/snapwave_score_2026-12-17/{score_run.sh,score_p26_gate.py} \
#     logs/paper_read_2026-12-01/pair_read.py scripts/paired_hwm_bootstrap.py > logs/snapwave_gammax_2026-12-17/score_all.md5
#   EXPECT_MD5=logs/snapwave_gammax_2026-12-17/score_all.md5 sbatch --dependency=afterany:65419406:65427070 \
#     logs/snapwave_gammax_2026-12-17/score_all.slurm
#SBATCH -J sw_scoreall
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -c 16
#SBATCH --mem=170G
#SBATCH -t 8:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/snapwave_gammax_2026-12-17/score_all_%j.out
set -uo pipefail
REPO=/cache/home/tpj8/nj_bight_sfincs
cd $REPO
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
G=/scratch/tpj8/engine_gate/snapwave_full72_2026-12-14
S=logs/snapwave_score_2026-12-17
for spec in "warm:$G/premier_warm:$S/out" "gx06:$G/premier_gx06:logs/snapwave_gammax_2026-12-17/out" \
            "gx10:$G/premier_gx10:logs/snapwave_gammax_2026-12-17/out"; do
  IFS=: read -r lab run out <<< "$spec"
  if [ ! -f $run/gate_run.txt ]; then echo "🔴 $lab: not solved (no gate_run.txt) — skipped"; continue; fi
  bash $S/score_run.sh $lab $run $out $G/premier maskflux
done
echo "== done $(date)"
