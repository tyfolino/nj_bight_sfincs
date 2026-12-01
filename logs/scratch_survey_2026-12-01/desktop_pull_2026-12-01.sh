#!/usr/bin/env bash
# desktop_pull_2026-12-01.sh: run ON THE DESKTOP (WSL bash), on the Rutgers network. Archives the 24 run units of the
# 12-01 scratch survey (logs/scratch_survey_2026-12-01/README.md) into OneDrive amarel_archive, so they can leave scratch:
#   T2 superseded bed tests (cooper / c / f2 runs + the final_c / final_cooper tables), T3 the old-weir SLR / still set,
#   T4 the 2.0.1 2026 waves-off run, T5 Dec 2022 x2 + Irene x2, T6 three 1.1.0 runs.
# Each unit: rsync (OneDrive mode), md5sum -c against Amarel's list, VERIFIED -> marked online-only (frees the desktop).
# A unit whose folder ALREADY exists on OneDrive is skipped (Irene / 1.1.0 may have landed on 11-29; check pull_log.txt).
#   bash desktop_pull_2026-12-01.sh
set -uo pipefail
R=tpj8@amarel.rutgers.edu
OD="/mnt/c/Users/tpj8/OneDrive - Rutgers University"
DEST="${DEST:-$OD/amarel_archive}"
L="nj_bight_sfincs/logs/scratch_survey_2026-12-01"
LOG="$HOME/pull_2026-12-01.log"
exec > >(tee "$LOG") 2>&1
[ -d "$DEST" ] || { echo "no $DEST: is OneDrive mounted?"; exit 2; }
echo "== $(date '+%F %T') start -> $DEST"
scp -q "$R:nj_bight_sfincs/scripts/desktop_pull_backup.sh" "$R:$L/units_pull_2026-12-01.txt" . || exit 2
grep -q 'ONEDRIVE=1' desktop_pull_backup.sh || { echo "!! old desktop_pull_backup.sh (no OneDrive mode): stop"; exit 2; }
UNITS=()
while read -r u; do
  [ -n "$u" ] || continue
  if [ -d "$DEST/nj_bight_sfincs/experiments/$u" ]; then echo "   skip (already on OneDrive): $u"; else UNITS+=("$u"); fi
done < units_pull_2026-12-01.txt
echo "== ${#UNITS[@]} units to pull"
[ "${#UNITS[@]}" -gt 0 ] && env DEST="$DEST" bash desktop_pull_backup.sh --units "$(IFS=,; echo "${UNITS[*]}")"
grep -h -E '^(VERIFIED|FAILED|UNCHECKED)' "$LOG" > pull_result_2026-12-01.txt
scp -q "$LOG" pull_result_2026-12-01.txt "$R:$L/" && echo "== $(date '+%F %T') log + result copied to Amarel"
