#!/bin/bash
# Build + verify ONE FINAL2 bed (2026-11-29):   bash build_final2.sh <2026|2012>
#   2026: _subgrid_nj2_2026_final2 = _subgrid_nj2_2026_final_cooper's recipe with its five PATH overlays as catalog keys
#         (same files; md5 in data/data_catalog.yml) and raritan_upper_channel_v1 -> _v2, hackensack_drgare1971_v1 -> _v2,
#         + bigtimber_clements_slot_v1:min LAST                                           (domain nj2w_bed2026)
#   2012: _subgrid_nj2_2012_final2 = _subgrid_nj2_2012's recipe + the six channel paints :min LAST (domain nj2w_bed2012)
# Checks:  every overlay file's md5 = the catalog's (HARD); provenance = the expected recipe, same lists / levels / pixels,
#          fingerprint = the domain template's (HARD); diff every table vs the base bed: every changed face within 100 m of
#          a painted pixel of the given overlays (HARD, exit 6), lower-only (reported).
# Idempotent: a finished build is skipped; a half-built one resumes from the builder's checkpoints (--force).
# Run from the repo root on a compute node (16 workers, ~30 min, ~20 G RSS, ~27 G of scratch kept).
set -uo pipefail
BED=${1:?usage: build_final2.sh <2026|2012>}
REPO=/cache/home/tpj8/nj_bight_sfincs
cd $REPO
ENV=${NJ_TOOLCHAIN:-$HOME/nj_sandy_sfincs}/micromamba/envs/sfincs
export PATH=$ENV/bin:$PATH PYTHONPATH=$REPO NJ_ROOT=$REPO
export PROJ_LIB=$ENV/share/proj PROJ_DATA=$ENV/share/proj GDAL_DATA=$ENV/share/gdal
export HDF5_USE_FILE_LOCKING=FALSE
L=logs/bed_fixes_2026-11-29
OV=/scratch/tpj8/nj_bight_sfincs_data/hackensack_bed_2026-11-23/overlay
OVC=/scratch/tpj8/nj_bight_sfincs_data/reach_screen_2026-11-27/overlay
OVB=/scratch/tpj8/nj_bight_sfincs_data/bed_fixes_2026-11-29/overlay
case "$BED" in
  2026) export NJ_DOMAIN=nj2w_bed2026; OLD=_subgrid_nj2_2026_final_cooper; NEW=_subgrid_nj2_2026_final2
        TIFS="$OV/raritan_upper_channel_v2.tif $OV/hackensack_drgare1971_v2.tif $OVB/bigtimber_clements_slot_v1.tif" ;;
  2012) export NJ_DOMAIN=nj2w_bed2012; OLD=_subgrid_nj2_2012; NEW=_subgrid_nj2_2012_final2
        TIFS="$OV/hackensack_h03725_v1.tif $OV/hackensack_drgare1971_v2.tif $OV/hackensack_route3_enc_v1.tif $OV/raritan_upper_channel_v2.tif $OVC/cooper_drgare1980_v1.tif $OVB/bigtimber_clements_slot_v1.tif" ;;
  *) echo "🔴 bed $BED"; exit 2 ;;
esac
X=experiments/$NJ_DOMAIN
CEIL_G=1228; NEED_G=70
mkdir -p $L/out
step() { echo "== $1 $(date)"; /usr/bin/time -f "   $1: %e s  maxRSS %M KB" "${@:2}"; local rc=$?; [ "$rc" -eq 0 ] || echo "🔴 $1 exit $rc"; return $rc; }
used_g() { /usr/lpp/mmfs/bin/mmlsquota -u $USER --block-size G scratch 2>/dev/null | awk '/^scratch/{print $4 + $7}'; }
[ -f $X/$OLD/provenance.txt ] || { echo "🔴 $OLD has no provenance.txt"; exit 4; }
# the recipe: the base bed's lists with the path -> key mapping (2026) or the six paints appended (2012); md5 = catalog's
ARGS=$(python - $BED $X/$OLD/provenance.txt <<'PY'
import hashlib, json, sys
from pathlib import Path
import yaml
bed, prov = sys.argv[1], sys.argv[2]
d = json.JSONDecoder().raw_decode(open(prov).read())[0]
assert not d.get("prepended_tiers"), d.get("prepended_tiers")
cat = yaml.safe_load(open("data/data_catalog.yml"))
OV = "/scratch/tpj8/nj_bight_sfincs_data/hackensack_bed_2026-11-23/overlay/"
OVC = "/scratch/tpj8/nj_bight_sfincs_data/reach_screen_2026-11-27/overlay/"
PATH2KEY = {OV + "hackensack_h03725_v1.tif:min": "hackensack_h03725_v1:min",
            OV + "hackensack_drgare1971_v1.tif:min": "hackensack_drgare1971_v2:min",
            OV + "hackensack_route3_enc_v1.tif:min": "hackensack_route3_enc_v1:min",
            OV + "raritan_upper_channel_v1.tif:min": "raritan_upper_channel_v2:min",
            OVC + "cooper_drgare1980_v1.tif:min": "cooper_drgare1980_v1:min"}
ov = list(d["overlay_tiers"])
if bed == "2026":
    assert all(p in ov for p in PATH2KEY), [p for p in PATH2KEY if p not in ov]
    new = [PATH2KEY.get(t, t) for t in ov] + ["bigtimber_clements_slot_v1:min"]
else:
    assert not any(t.startswith("/") for t in ov), "the 2012 recipe should hold no path overlays"
    new = ov + ["hackensack_h03725_v1:min", "hackensack_drgare1971_v2:min", "hackensack_route3_enc_v1:min",
                "raritan_upper_channel_v2:min", "cooper_drgare1980_v1:min", "bigtimber_clements_slot_v1:min"]
assert not any(t.startswith("/") for t in new), new
for t in new:  # every new key: catalog uri exists and its file md5 = the md5 the catalog records
    k = t.split(":")[0]
    if k in ("hackensack_h03725_v1", "hackensack_drgare1971_v2", "hackensack_route3_enc_v1", "raritan_upper_channel_v2",
             "cooper_drgare1980_v1", "bigtimber_clements_slot_v1"):
        e = cat[k]; f = Path("data") / e["uri"]
        md5 = hashlib.md5(f.read_bytes()).hexdigest()
        assert f"md5 {md5}" in e["metadata"]["source"], f"{k}: file md5 {md5} is not the catalog's"
        print(f"   {k}: md5 {md5} = catalog", file=sys.stderr)
json.dump(new, open(f"logs/bed_fixes_2026-11-29/out/recipe_{bed}.json", "w"), indent=1)
print(" ".join(f"--overlay {k}" for k in new), "|", " ".join(f"--manning-overlay {k}" for k in d.get("manning_overlay_tiers", [])))
PY
) || { echo "🔴 could not form the $BED recipe (catalog md5 / mapping)"; exit 5; }
OVL=${ARGS%%|*}; MAN=${ARGS##*|}
[ "${RECIPE_ONLY:-0}" = 1 ] && { echo "   recipe only:$OVL |$MAN"; exit 0; }   # a read-only dry check
if [ -f $X/$NEW/subgrid_diff.json ] && [ -f $X/$NEW/provenance.txt ] && [ -f $X/$NEW/subgrid/dep_subgrid_merged.tif ]; then
  echo "== $NEW built — skipped"
else
  U=$(used_g); echo "   scratch now ${U:-?} G; this build needs ~$NEED_G G; ceiling $CEIL_G G"
  [ -n "$U" ] || { echo "🔴 mmlsquota gave no number — not building blind"; exit 5; }
  awk -v u="$U" -v n=$NEED_G -v c=$CEIL_G 'BEGIN{exit !(u + n > c)}' && { echo "🔴 $NEW would pass 1.20 T — STOPPING"; exit 5; }
  echo "   recipe: $L/out/recipe_$BED.json"
  step build_$BED python -u scripts/rebuild_subgrid_parallel.py --workers ${WORKERS:-16} --dst $NEW --force $OVL $MAN \
    < /dev/null >> $L/out/rebuild_$BED.log 2>&1 || { tail -30 $L/out/rebuild_$BED.log; exit 5; }
  tail -4 $L/out/rebuild_$BED.log
fi
python - $X/$OLD/provenance.txt $X/$NEW/provenance.txt $L/out/recipe_$BED.json <<'PY' || exit 5
import json, sys
a = json.JSONDecoder().raw_decode(open(sys.argv[1]).read())[0]; b = json.JSONDecoder().raw_decode(open(sys.argv[2]).read())[0]
want = json.load(open(sys.argv[3]))
el = lambda p: [e for e in p["elevation_list"] if e.get("merge_method") not in ("overlay", "overlay_min")]
ok = {"overlays = the recipe": b["overlay_tiers"] == want,
      "manning overlays": b.get("manning_overlay_tiers") == a.get("manning_overlay_tiers"),
      "elevation tiers (non-overlay)": el(b) == el(a), "roughness_list": b["roughness_list"] == a["roughness_list"],
      "nr_levels / pixels": (b["nr_levels"], b["nr_subgrid_pixels"]) == (a["nr_levels"], a["nr_subgrid_pixels"]),
      "faces / boundary edges": b["fingerprint"].split(" sha")[0] == a["fingerprint"].split(" sha")[0]}
for k, v in ok.items():
    print(f"   provenance {k}: {'OK' if v else '🔴 DIFFERS'}")
print("   fingerprint", b["fingerprint"], "| base", a["fingerprint"], "| domain", b["domain"])
sys.exit(0 if all(ok.values()) else 1)
PY
python - <<'PY' || { echo "🔴 the new bed's fingerprint is not the domain's (premier.expected())"; exit 5; }
import json, os, sys
from nj_sfincs import premier
sub = {"nj2w_bed2026": "_subgrid_nj2_2026_final2", "nj2w_bed2012": "_subgrid_nj2_2012_final2"}[os.environ["NJ_DOMAIN"]]
b = json.JSONDecoder().raw_decode(open(f"experiments/{os.environ['NJ_DOMAIN']}/{sub}/provenance.txt").read())[0]
e = str(premier.expected())
print("   domain expected:", e, "| built:", b["fingerprint"])
sys.exit(0 if b["fingerprint"] == e else 1)
PY
step diff_$BED python -I $L/diff_subgrid_final.py $X/$OLD $X/$NEW final2_$BED $TIFS < /dev/null > $L/out/diff_final2_$BED.log 2>&1
rc=$?; grep -v -i warn $L/out/diff_final2_$BED.log | tail -30
[ "$rc" = 0 ] || { echo "🔴 $NEW: diff exit $rc (6 = changes AWAY from the overlays: do not use this subgrid)"; exit 6; }
du -sh $X/$NEW
echo "== build + checks done ($BED) $(date)"
