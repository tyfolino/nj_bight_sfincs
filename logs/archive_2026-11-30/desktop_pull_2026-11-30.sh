#!/usr/bin/env bash
# desktop_pull_2026-11-30.sh — run ON THE DESKTOP (WSL), on the Rutgers network (VPN off campus). PREPARED, NOT RUN.
#   bash desktop_pull_2026-11-30.sh            # tier A (~131 G, the paper's must-keep set) -> OneDrive
#   WITH_TIFS=1 bash desktop_pull_2026-11-30.sh   # ... plus B1, the subgrid/*.tif downscaling rasters (+144 G)
#   ONLY=A1,A3 bash desktop_pull_2026-11-30.sh    # just some groups
#
# Copies, by exact file list, what the paper needs that lives only on Amarel scratch (90-day purge, not backed up):
#   A1 frozen_mesh_nj2 (+ data/nj2_design)      37.2 G   only an HDD copy (11-24) so far
#   A2 the two sealed templates, minus tifs       8.4 G   never copied anywhere
#   A3 the two final2 bed tables, minus tifs      8.2 G   never copied anywhere
#   A4 every file the final2 recipes read        33.6 G   (21.9 G on scratch; the rest is ~/sfincs_data + data/ on home)
#   A5 the 2.0.1 Sandy runs as run (3 arms)      43.4 G   2012 premier, 2012 waves-off, 2026 premier (rain-off twin: OneDrive 11-24)
#   A6 forcing + validation sources, the engine   0.5 G   binary, its 49 shared libraries, the src-swomp-2 source tree
#   B1 subgrid/*.tif (optional)                 144.4 G   rebuildable from each provenance.txt recipe
# Lists and md5s: ~/nj_bight_sfincs/logs/archive_2026-11-30/pull/ (built from data/manifests/*.tsv by make_pull_lists.py).
# Files land under $DEST/root/<their absolute Amarel path> — one copy per inode; <group>.links.txt names the other
# hard-link names. Each group is then checked with md5sum -c against Amarel's md5 (VERIFIED / FAILED per group).
# Then step 2 refreshes the HDD inputs mirror (the 11-24 one predates bed_fixes_2026-11-29, reach_screen_2026-11-27, …).
# Delete NOTHING on scratch on the strength of this pull alone; that stays the user's call, after VERIFIED + "Up to date".
# AS RUN 2026-12-01 (desktop report): HDD = OneDrive/amarel_backup (WSL $HOME filled the disk on 11-30); tier A uses the
# OneDrive rsync flags; step 2 needs no patch since desktop_pull_backup.sh switches itself to OneDrive mode on /mnt/*.
# 9 A4/A6 FAILs were a stale list (2 files) and LOGIN-node glibc (7): desktop_fixup_2026-12-01.sh repairs them.
# Re-checking files pulled on an EARLIER day needs the folder pinned first (WSL cannot read cloud-only files).
set -uo pipefail
R=tpj8@amarel.rutgers.edu
OD="/mnt/c/Users/tpj8/OneDrive - Rutgers University"
DEST="${DEST:-$OD/amarel_archive/paper_2026-11-30}"
HDD="${HDD:-$OD/amarel_backup}"
L="nj_bight_sfincs/logs/archive_2026-11-30"
LOG="$HOME/pull_2026-11-30.log"
GROUPS_A="A1_frozen_mesh_nj2 A2_templates_core A3_bedtables_core A4_bed_inputs A5_runs_v201_core A6_forcing_validation_engine"
G="$GROUPS_A"; [ "${WITH_TIFS:-0}" = 1 ] && G="$G B1_subgrid_tifs"
exec > >(tee -a "$LOG") 2>&1
echo "== $(date '+%F %T') start -> $DEST"
mkdir -p "$DEST/root" "$DEST/lists"
rsync -a "$R:$L/pull/" "$DEST/lists/" && echo "lists fetched: $(ls "$DEST/lists" | wc -l) files"
RESULT=()
for g in $G; do
  if [ -n "${ONLY:-}" ] && [[ ",$ONLY," != *",${g%%_*},"* ]]; then continue; fi
  echo "== $g ($(wc -l < "$DEST/lists/$g.files.txt") files)"
  rsync -a --no-links --whole-file --modify-window=1 --partial --info=progress2,stats1 --files-from="$DEST/lists/$g.files.txt" "$R:/" "$DEST/root/"
  if ( cd "$DEST/root" && md5sum -c --quiet "$DEST/lists/$g.md5.txt" ); then RESULT+=("VERIFIED  $g")
  else RESULT+=("FAILED    $g (see md5sum output above)"); fi
done
printf '%s\n' "${RESULT[@]}"

echo "== 2. inputs mirror -> HDD ($HDD), incremental"
scp -q "$R:nj_bight_sfincs/scripts/desktop_pull_backup.sh" .
env DEST="$HDD" bash desktop_pull_backup.sh --only inputs

printf '%s\n' "${RESULT[@]}" > "pull_result_2026-11-30.txt"
scp -q "$LOG" "pull_result_2026-11-30.txt" "$R:$L/" ; echo "== $(date '+%F %T') all done — log + result copied to Amarel"
