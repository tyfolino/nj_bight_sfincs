#!/usr/bin/env bash
# desktop_fixup_2026-12-01.sh: run ON THE DESKTOP (WSL bash), on the Rutgers network. Fixes the 9 A4/A6 "FAILED"
# files of the 11-30 pull (desktop report 2026-12-01) WITHOUT reading any older, cloud-only OneDrive file:
#
#   7 glibc libraries (A6): the pull read /usr/lib64 on the LOGIN node (glibc build of 2025-10-01); the engine runs
#     on COMPUTE nodes (glibc-2.34-168.el9_6.25, 2026-06-10), whose md5s the list holds. The compute-node copies are
#     staged on home at logs/archive_2026-11-30/engine_glibc_compute/ and land at root/usr/lib64/, over the login ones.
#   data/data_catalog.yml (A4), env/sfincs-linux-64.lock.txt (A6): the copies were already right; the LIST was stale
#     (both edited after it was built). The lists on Amarel are refreshed; both files are re-pulled so they are local
#     again and can be checked here.
#
# Then md5sum -c on exactly those 9 files, freshly written so still local. The rest of A4 / A6 passed md5sum -c on 12-01.
#   bash desktop_fixup_2026-12-01.sh
set -euo pipefail
R=tpj8@amarel.rutgers.edu
OD="/mnt/c/Users/tpj8/OneDrive - Rutgers University"
DEST="${DEST:-$OD/amarel_archive/paper_2026-11-30}"
L="nj_bight_sfincs/logs/archive_2026-11-30"
[ -d "$DEST/root" ] || { echo "no $DEST/root: is OneDrive mounted?" >&2; exit 2; }
# OneDrive: no symlinks / hard links; never read the old copy (cloud-only reads fail); whole-second mtimes
RS=(rsync -a --no-links --whole-file --modify-window=1 --partial --ignore-times)
LOG="$HOME/fixup_2026-12-01.log"; exec > >(tee "$LOG") 2>&1
echo "== $(date '+%F %T') fixup -> $DEST"

T=$(mktemp -d)
"${RS[@]}" "$R:$L/pull/A4_bed_inputs.md5.txt" "$R:$L/pull/A6_forcing_validation_engine.md5.txt" "$T/"
"${RS[@]}" "$T/A4_bed_inputs.md5.txt" "$T/A6_forcing_validation_engine.md5.txt" "$DEST/lists/"   # refreshed lists

"${RS[@]}" "$R:$L/engine_glibc_compute/usr/lib64/" "$DEST/root/usr/lib64/"
"${RS[@]}" "$R:$L/engine_glibc_compute/PROVENANCE.txt" "$DEST/root/usr/lib64/GLIBC_PROVENANCE.txt"
printf '%s\n' cache/home/tpj8/nj_bight_sfincs/data/data_catalog.yml \
              cache/home/tpj8/nj_bight_sfincs/env/sfincs-linux-64.lock.txt > "$T/two.txt"
"${RS[@]}" --files-from="$T/two.txt" "$R:/" "$DEST/root/"

LIBS='usr/lib64/lib(c|m|mvec|dl|rt|pthread|resolv)\.so\.[0-9]+$'
grep -h -E " ($LIBS|cache/home/tpj8/nj_bight_sfincs/(data/data_catalog\.yml|env/sfincs-linux-64\.lock\.txt))$" \
  "$T/A4_bed_inputs.md5.txt" "$T/A6_forcing_validation_engine.md5.txt" | sort -u > "$T/nine.md5"
echo "checking $(wc -l < "$T/nine.md5") files"
if ( cd "$DEST/root" && md5sum -c "$T/nine.md5" ); then
  RES="VERIFIED  A4_bed_inputs + A6_forcing_validation_engine: the 9 files re-pulled and checked $(date +%F); every other file in both groups passed md5sum -c on 2026-12-01"
else RES="FAILED    fixup: see the md5sum output above"; fi
echo "$RES" | tee "pull_result_2026-12-01_fixup.txt"
scp -q "$LOG" "pull_result_2026-12-01_fixup.txt" "$R:$L/" && echo "== log + result copied to Amarel"
rm -rf "$T"
echo "Afterwards, free the space again: cmd.exe /c attrib +U -P \"C:\\Users\\tpj8\\OneDrive - Rutgers University\\amarel_archive\\paper_2026-11-30\" /S /D"
