#!/usr/bin/env bash
# upw_sweeper.sh: every 30 min, delete snapwave.upw (a runtime table SnapWave rebuilds on demand) in FINISHED runs of the
# two final-bed domains (user go 2026-12-01). Finished = engine.txt present AND sfincs.log unchanged for 60 min AND the
# upw itself older than 60 min AND not hard-linked elsewhere. Stops when no paper_sandy / paper_slr job is left.
# Log: upw_sweeper_deleted.txt (size, mtime, path).
E=/scratch/tpj8/nj_bight_sfincs/experiments
LOG=/cache/home/tpj8/nj_bight_sfincs/logs/scratch_survey_2026-12-01/upw_sweeper_deleted.txt
while :; do
  for f in $(find "$E/nj2w_bed2012_final" "$E/nj2w_bed2026_final" -name snapwave.upw -mmin +60 2>/dev/null); do
    d=$(dirname "$f")
    [ -f "$d/engine.txt" ] || continue
    [ -n "$(find "$d/sfincs.log" -mmin +60 2>/dev/null)" ] || continue
    [ "$(stat -c %h "$f")" = 1 ] || continue
    echo "$(stat -c '%s %y' "$f") ${f#$E/}" >> "$LOG" && rm -f "$f"
  done
  squeue -u tpj8 -h -o '%j' | grep -q -E '^paper_(sandy|slr)$' || { echo "$(date '+%F %T') paper jobs gone, sweeper stops" >> "$LOG"; exit 0; }
  sleep 1800
done
