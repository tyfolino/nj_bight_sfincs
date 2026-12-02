#!/usr/bin/env bash
# retire_T8.sh [--apply]: retire Model 1.x staging + runs on scratch (user go 2026-12-01 evening:
# "we're not going back to Model 1.x ... cool retiring that all"). T8 of README.md.
#   1. retire_arm.py on the 2 remaining 1.x runs (keeps his / inp / provenance / gallery in <domain>/_retired/<arm>/)
#   2. the bulk dirs retire_arm refuses (_template_sealed, _subgrid_*, floodmaps): every file < 5 MB is copied
#      to retired_tables/<domain>/<dir>/ here (inp, weir, obs, provenance, json, sha), then the dir is removed.
# Kept in place: <domain>/metrics.csv, report.html, _retired/ (earlier retirement records).
# ⚠️ The 1.1.0 premier's sfincs_map.nc / floodmap are NOT on OneDrive (no VERIFIED line) — user accepted.
# v1_monmouth (the port-verification fixture, ~3 G) is KEPT: verify_port.py and tests use it; it is not Model 1.x.
# Without --apply: manifests + the record-copy list only; nothing is deleted.
set -u
cd /cache/home/tpj8/nj_bight_sfincs || exit 2
export PATH=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs/bin:$PATH PYTHONPATH=$PWD
H=logs/scratch_survey_2026-12-01
E=/scratch/tpj8/nj_bight_sfincs/experiments
APPLY=(); MODE=manifest
[ "${1:-}" = --apply ] && { APPLY=(--apply --reason "Model 1.x retired (user 2026-12-01; T8, scratch_survey_2026-12-01)"); MODE=apply; }
LOG=$H/retire_T8_${MODE}_$(date +%F_%H%M%S).log
BULK=(v4_refreeze_swz/_template_sealed v4_refreeze_swz/_subgrid_v1_1c v4_refreeze_swz/_subgrid_modern2026b
      v4_refreeze_swz/floodmaps v4_refreeze_swz_v11/_template_sealed v4_refreeze_swz_v11/_subgrid_v1_1c
      v4_refreeze_swz_v11/_subgrid_modern2026b v4_refreeze_swz_v11/floodmaps)
{
  echo "== quota before"; /usr/lpp/mmfs/bin/mmlsquota -u tpj8 --block-size auto scratch 2>&1 | tail -1
  echo "== 1. runs"
  NJ_DOMAIN=v4_refreeze_swz_v11 python scripts/retire_arm.py 'p4-premier+weir-elizabeth-rahway' \
    'BRACKET+inlet-setup+p4-nowaves' ${APPLY[@]+"${APPLY[@]}"}; echo "rc=$?"
  echo "== 2. bulk dirs"
  for d in "${BULK[@]}"; do
    src=$E/$d; dst=$H/retired_tables/$d
    [ -d "$src" ] || { echo "SKIP (gone) $d"; continue; }
    echo "-- $d: $(du -s --apparent-size --block-size=1G "$src" | cut -f1) G apparent, $(find "$src" -type f | wc -l) files"
    find "$src" -type f -size -5M -printf '   record %P (%s B)\n'
    if [ $MODE = apply ]; then
      mkdir -p "$dst" && (cd "$src" && find . -type f -size -5M -print0 | xargs -0 -r cp --parents -p -t "$OLDPWD/$dst") \
        || { echo "RECORD COPY FAILED for $d: stop"; exit 3; }
      rm -rf -- "$src" && echo "   removed $d"
    fi
  done
  echo "== quota after (mmlsquota lags ~10 min)"; /usr/lpp/mmfs/bin/mmlsquota -u tpj8 --block-size auto scratch 2>&1 | tail -1
} > "$LOG" 2>&1
echo "$LOG"
