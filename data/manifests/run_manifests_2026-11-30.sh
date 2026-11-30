#!/usr/bin/env bash
# Build the 2026-11-30 checksum manifests (paper audit A1 A3 / A3 F4). Read-only on every input.
# Run on a compute node, low priority, <= 8 cores / 8 G:
#   srun --jobid=<holder> --overlap -n 1 -c 8 --mem=8G nice -n 19 bash data/manifests/run_manifests_2026-11-30.sh
# Re-runnable: hashes are cached by inode (data/manifests/.hashcache.tsv), so a re-run only hashes new files.
# A NEW bed recipe (e.g. final3): one more `recipe` line with its provenance.txt, --key <its CN key>, --tree <its table dir>.
set -uo pipefail
cd /cache/home/tpj8/nj_bight_sfincs
export PATH=$HOME/nj_sandy_sfincs/micromamba/envs/sfincs/bin:$PATH
M="python data/manifests/build_manifest.py"
J=${J:-8}
E=experiments
KSAT=data/infiltration_v4_refreeze/ksat_v4_refreeze.tif
ONLY=${ONLY:-all}
want() { [ "$ONLY" = all ] || [[ ",$ONLY," == *",$1,"* ]]; }

# 1. the two final2 bed recipes: every elevation / roughness file read (VRT members included), the CN raster
#    the template's scs was built from, ksat, and the built table itself
want bed2012 && $M recipe $E/nj2w_bed2012/_subgrid_nj2_2012_final2/provenance.txt --name bed_nj2w_2012_final2 -j $J \
  --key cn_v4 --path cn_ksat=$KSAT --tree $E/nj2w_bed2012/_subgrid_nj2_2012_final2
want bed2026 && $M recipe $E/nj2w_bed2026/_subgrid_nj2_2026_final2/provenance.txt --name bed_nj2w_2026_final2 -j $J \
  --key cn_2025_v4 --key cn_v4 --path cn_ksat=$KSAT --tree $E/nj2w_bed2026/_subgrid_nj2_2026_final2

# 2. the frozen mesh + its design inputs
want mesh && $M paths --name frozen_mesh_nj2 --role frozen_mesh -j $J data/frozen_mesh_nj2 \
  --path design=data/nj2_design --path design=data/region_nj2.geojson

# 3. the two sealed templates (every file; hard links to the runs are hashed once)
want templates && $M paths --name template_nj2w_bed2012 --role template -j $J $E/nj2w_bed2012/_template_sealed
want templates && $M paths --name template_nj2w_bed2026 --role template -j $J $E/nj2w_bed2026/_template_sealed

# 4. the Model 2.0.1 Sandy runs as run (inputs + outputs), and the forcing / validation sources they name
R12=$E/nj2w_bed2012
R26=$E/nj2w_bed2026
want runs && $M paths --name runs_v2_0_1_sandy --role run -j $J \
  "$R12/p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright" \
  "$R12/p4-premier+rain-off+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright" \
  "$R12/p4-nowaves+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright" \
  "$R26/p4-premier+struct-cohansey-checkvalve+weir-dikes-levees+weir-nwbulkhead+weir-seabright" \
  --path forcing_source=data/gtsm/naccs_sandy_nj2.nc \
  --path forcing_source=data/waves/cora_waves_nj.nc \
  --path forcing_source=data/wind_v4/naccs_blend \
  --path forcing_source=data/precip/aorc_sandy_nj.nc \
  --path forcing_source=data/discharge_v4/usgs_sandy_discharge_v4_refreeze.nc \
  --path forcing_source=data/nj2_design/structures \
  --path forcing_source=$KSAT \
  --path validation=data/validation_nj2/sandy_hwms_nj2.geojson \
  --path validation=data/validation/sandy_motf_extent.tif \
  --path validation=data/gtsm/noaa_sandy_validation.nc \
  --path validation=data/gtsm/noaa_sandy_validation_6min.nc \
  --path validation=data/gtsm/usgs_sandy_tidal_nj.nc \
  --path validation=data/gtsm/sandy_storm_tide_nj.nc \
  --path validation=data/wind/sandy_wind_obs.nc

# 5. the production engine: binary + build record, every shared library it loads, the patches, the build script,
#    the env lock; plus the source commit (git facts written beside, no hashing of .git)
if want engine; then
  BIN=$(cat hpc/production_engine.txt)
  LIBS=()
  while read -r l; do LIBS+=(--path "engine_lib=$l"); done < <(ldd "$BIN" | awk '$3 ~ /^\// {print $3}')
  $M paths --name engine_production --role engine -j $J "$BIN" "$(dirname "$(dirname "$BIN")")/BUILD_INFO" \
    hpc/production_engine.txt hpc/build_sfincs_native.sh hpc/patches docs/upstream env "${LIBS[@]}" \
    --path engine_source=/scratch/tpj8/sfincs-build/src-swomp-2/source
  {
    echo "# engine source, recorded $(date -Iseconds) on $(hostname)"
    cd /scratch/tpj8/sfincs-build/src-swomp-2
    echo "dir     $(pwd)"
    echo "branch  $(git rev-parse --abbrev-ref HEAD)"
    echo "commit  $(git rev-parse HEAD)"
    echo "tree    $(git rev-parse 'HEAD^{tree}')"
    echo "parent  $(git rev-parse 'HEAD^')  ($(git describe --tags 'HEAD^' 2>/dev/null))"
    echo "status  $(git status --porcelain | wc -l) modified/untracked paths"
    echo "remotes:"; git remote -v | sed 's/^/  /'
    echo "diffstat parent..HEAD:"; git diff --stat 'HEAD^' HEAD | sed 's/^/  /'
    echo "binary BUILD_INFO:"; sed 's/^/  /' "$(dirname "$(dirname "$BIN")")/BUILD_INFO"
  } > /cache/home/tpj8/nj_bight_sfincs/data/manifests/engine_production.git.txt
fi
echo "== done $(date -Iseconds)"
