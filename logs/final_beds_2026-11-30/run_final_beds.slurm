#!/bin/bash
# MODEL 2.0.2 (provisional) FINAL BEDS — the paper's two beds as registered DOMAINS (user decision D1, 2026-11-30).
# README.md here. ONE job, two independent parts (a failure in one does not stop the other):
#  A  2012: build _subgrid_nj2_2012_final3 = _subgrid_nj2_2012_final2's recipe + water_lower_2012_nj2:min as the FIRST
#     overlay + seawall_notch_fix_2012 LAST (catalog md5 HARD; provenance = the predicted recipe HARD) -> gate_final3.py
#     2012 (built table = the w2 prediction on every active face / link, and the 11-29 river gate; HARD) -> face z:
#     NJ_DOMAIN=nj2w_bed2012_final setup_face_z.py --from nj2w_bed2012 --bed _subgrid_nj2_2012_final3 -> fingerprint =
#     premier.EXPECTED["nj2w_bed2012_final"] (HARD).
#  B  2026: _subgrid_nj2_2026_final2 (built 11-29, NOT rebuilt: neither 2012 addition applies) md5 = today's record
#     (HARD) -> gate_final3.py 2026 (HARD) -> face z: NJ_DOMAIN=nj2w_bed2026_final setup_face_z.py --from nj2w_bed2026
#     --bed _subgrid_nj2_2026_final2 -> fingerprint (HARD) -> set_template_cn.py dry check that the template's scs is
#     the NLCD 2025 CN (cn_2025_v4 reproduces it bit for bit; HARD).
# Idempotent: a finished build / staged domain with the right fingerprint is skipped; a staged domain with the WRONG
# fingerprint is refused (never overwritten: move it aside by hand). A REQUEUE re-runs from the top; the parallel
# builder resumes from its checkpoints (--force, same manifest).
# Submit from the repo root (after agent E's scoring code is final; the md5 guard covers nj_sfincs/*):
#   md5sum $(cat logs/final_beds_2026-11-30/md5_files.txt) > logs/final_beds_2026-11-30/expected.md5
#   EXPECT_MD5=logs/final_beds_2026-11-30/expected.md5 sbatch logs/final_beds_2026-11-30/run_final_beds.slurm
#SBATCH -J final_beds
#SBATCH -p main
#SBATCH --exclude=halk[0001-0159]
#SBATCH -N 1
#SBATCH -c 16
#SBATCH --mem=240G
#SBATCH -t 3:00:00
#SBATCH --requeue
#SBATCH --open-mode=append
#SBATCH -o /cache/home/tpj8/nj_bight_sfincs/logs/final_beds_2026-11-30/job/final_beds_%j.out
set -uo pipefail
REPO=/cache/home/tpj8/nj_bight_sfincs
cd $REPO
ENV=${NJ_TOOLCHAIN:-$HOME/nj_sandy_sfincs}/micromamba/envs/sfincs
export PATH=$ENV/bin:$PATH PYTHONPATH=$REPO NJ_ROOT=$REPO
export PROJ_LIB=$ENV/share/proj PROJ_DATA=$ENV/share/proj GDAL_DATA=$ENV/share/gdal
export HDF5_USE_FILE_LOCKING=FALSE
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
L=logs/final_beds_2026-11-30
O=$L/out; J=$L/job; mkdir -p $O $J
WORKERS=${WORKERS:-16}
CEIL_G=1228   # 1.20 T: the 11-29 job's ceiling (soft 1 T is in its grace period; hard 2 T)
NEED_G=75     # a 2012 table (~35 G) + the builder's work dir at its peak
FAILED=()
step() { echo "== $1 $(date)"; /usr/bin/time -f "   $1: %e s  maxRSS %M KB" "${@:2}"; local rc=$?; [ "$rc" -eq 0 ] || echo "🔴 $1 exit $rc"; return $rc; }
used_g() { /usr/lpp/mmfs/bin/mmlsquota -u $USER --block-size G scratch 2>/dev/null | awk '/^scratch/{print $4 + $7}'; }
quota() { /usr/lpp/mmfs/bin/mmlsquota -u $USER --block-size auto scratch 2>/dev/null | awk '/^scratch/{print "   scratch: "$4" used of "$5" soft / "$6" hard"}'; }

# fingerprint of a staged template = premier.EXPECTED[$1]; prints both; exit 0 / 1
fp_ok() {
  NJ_DOMAIN=$1 python - "$2" <<'PY'
import os, sys
from nj_sfincs import premier
got, want = premier.domain_fingerprint(sys.argv[1]), premier.expected()
print(f"   {os.environ['NJ_DOMAIN']}: staged {got} | registered {want}")
sys.exit(0 if got == want else 1)
PY
}

# stage a face-z domain (idempotent; never overwrites a wrong one)
stage_face_z() {   # <target domain> <source domain> <bed dir>
  local T=$1 S=$2 B=$3
  local TT=experiments/$T/_template_sealed
  if [ -f $TT/sfincs.nc ]; then
    fp_ok $T $TT && { echo "== $T already staged with the registered fingerprint — skipped"; return 0; }
    echo "🔴 $TT exists with ANOTHER fingerprint — refusing to overwrite (move it aside by hand)"; return 7
  fi
  [ -e experiments/$T/$B ] && { echo "🔴 experiments/$T/$B exists without a template — move it aside"; return 7; }
  step face_z_$T env NJ_DOMAIN=$T python -u scripts/setup_face_z.py --from $S --bed $B > $O/setup_face_z_$T.log 2>&1 \
    || { tail -20 $O/setup_face_z_$T.log; return 7; }
  grep -v -i warn $O/setup_face_z_$T.log | tail -8
  fp_ok $T $TT || { echo "🔴 $T: setup_face_z landed on an UNREGISTERED fingerprint — do not stage arms on it"; return 8; }
  NJ_DOMAIN=$T python -c "
from nj_sfincs import premier
premier.assert_sealed_domain('$TT', context='run_final_beds template')
premier.assert_sealed_domain('experiments/$T/$B', context='run_final_beds bed dir')
print('   assert_sealed_domain: template + bed dir OK')" || return 8
}
quota

# ═══ PART A: the 2012 bed ═════════════════════════════════════════════════════════════════════════════════════════════
part_a() {
  export NJ_DOMAIN=nj2w_bed2012
  local X=experiments/nj2w_bed2012 NEW=_subgrid_nj2_2012_final3 F2=_subgrid_nj2_2012_final2
  echo "══ PART A (2012): $NEW $(date)"
  md5sum -c --quiet $L/final2_tables.md5 2>/dev/null | grep -q 2012 && { echo "🔴 $F2's table changed since the prediction"; return 4; }
  md5sum -c $L/final2_tables.md5 2>/dev/null | grep 2012
  # the recipe: final2's lists + the two new overlays (water :min FIRST, seawall LAST); md5 of the new keys = catalog
  local ARGS
  ARGS=$(python - $X/$F2/provenance.txt <<'PY'
import hashlib, json, sys
from pathlib import Path
import yaml
d = json.JSONDecoder().raw_decode(open(sys.argv[1]).read())[0]
assert not d.get("prepended_tiers"), d.get("prepended_tiers")
cat = yaml.safe_load(open("data/data_catalog.yml"))
ov = list(d["overlay_tiers"])
new = ["water_lower_2012_nj2:min"] + ov + ["seawall_notch_fix_2012"]
pred = json.load(open("logs/final_beds_2026-11-30/out/predict_final3_2012.json"))["recipe"]
assert new == pred, ("recipe != the predicted one", new, pred)
for k in ("water_lower_2012_nj2", "seawall_notch_fix_2012"):
    e = cat[k]; f = Path("data") / e["uri"]
    md5 = hashlib.md5(f.read_bytes()).hexdigest()
    assert f"md5 {md5}" in e["metadata"]["source"], f"{k}: file md5 {md5} is not the catalog's"
    print(f"   {k}: md5 {md5} = catalog", file=sys.stderr)
json.dump(new, open("logs/final_beds_2026-11-30/out/recipe_final3_2012.json", "w"), indent=1)
print(" ".join(f"--overlay {k}" for k in new), "|", " ".join(f"--manning-overlay {k}" for k in d.get("manning_overlay_tiers", [])))
PY
) || { echo "🔴 could not form the 2012 recipe (prediction / catalog md5)"; return 5; }
  local OVL=${ARGS%%|*} MAN=${ARGS##*|}
  md5sum -c --quiet $L/seawall_tiles.md5 || { echo "🔴 a seawall notch tile changed"; return 5; }
  if [ -f $X/$NEW/subgrid_diff.json ] && [ -f $X/$NEW/provenance.txt ] && [ -f $X/$NEW/subgrid/dep_subgrid_merged.tif ]; then
    echo "== $NEW built — skipped"
  else
    local U; U=$(used_g); echo "   scratch now ${U:-?} G; this build needs ~$NEED_G G; ceiling $CEIL_G G"
    [ -n "$U" ] || { echo "🔴 mmlsquota gave no number — not building blind"; return 5; }
    awk -v u="$U" -v n=$NEED_G -v c=$CEIL_G 'BEGIN{exit !(u + n > c)}' && { echo "🔴 $NEW would pass $CEIL_G G — STOPPING"; return 5; }
    step build_2012 python -u scripts/rebuild_subgrid_parallel.py --workers $WORKERS --dst $NEW --force $OVL $MAN \
      < /dev/null >> $O/rebuild_final3_2012.log 2>&1 || { tail -30 $O/rebuild_final3_2012.log; return 5; }
    tail -4 $O/rebuild_final3_2012.log
  fi
  python - $X/$F2/provenance.txt $X/$NEW/provenance.txt <<'PY' || { echo "🔴 provenance is not final2's + the two overlays"; return 5; }
import json, sys
a = json.JSONDecoder().raw_decode(open(sys.argv[1]).read())[0]; b = json.JSONDecoder().raw_decode(open(sys.argv[2]).read())[0]
el = [dict(e) for e in a["elevation_list"]]
i = next(i for i, e in enumerate(el) if e.get("merge_method") in ("overlay", "overlay_min"))
el.insert(i, {"elevation": "water_lower_2012_nj2", "merge_method": "overlay_min"})
el.append({"elevation": "seawall_notch_fix_2012", "merge_method": "overlay"})
ok = {"elevation_list = final2's + water first + seawall last": b["elevation_list"] == el,
      "manning overlays": b.get("manning_overlay_tiers") == a.get("manning_overlay_tiers"),
      "roughness_list": b["roughness_list"] == a["roughness_list"],
      "nr_levels / pixels": (b["nr_levels"], b["nr_subgrid_pixels"]) == (a["nr_levels"], a["nr_subgrid_pixels"]),
      "fingerprint = nj2w_bed2012's (the bed dir's mesh)": b["fingerprint"] == a["fingerprint"]}
for k, v in ok.items():
    print(f"   provenance {k}: {'OK' if v else '🔴 DIFFERS'}")
sys.exit(0 if all(ok.values()) else 1)
PY
  step gate_2012 python -I $L/gate_final3.py 2012 > $J/gate_2012.txt 2>&1; local rc=$?
  cat $J/gate_2012.txt
  [ "$rc" = 0 ] || { echo "🔴 2012 gate exit $rc — NOT staging nj2w_bed2012_final"; return 6; }
  stage_face_z nj2w_bed2012_final nj2w_bed2012 $NEW || return $?
  du -sh $X/$NEW experiments/nj2w_bed2012_final 2>/dev/null
  echo "══ PART A done $(date)"
}

# ═══ PART B: the 2026 bed ═════════════════════════════════════════════════════════════════════════════════════════════
part_b() {
  export NJ_DOMAIN=nj2w_bed2026
  local B=_subgrid_nj2_2026_final2
  echo "══ PART B (2026): $B $(date)"
  md5sum -c $L/final2_tables.md5 2>/dev/null | grep 2026 | grep -q ': OK$' || { echo "🔴 $B's table is not the one the fingerprint was predicted on"; return 4; }
  step gate_2026 python -I $L/gate_final3.py 2026 > $J/gate_2026.txt 2>&1; local rc=$?
  cat $J/gate_2026.txt
  [ "$rc" = 0 ] || { echo "🔴 2026 gate exit $rc"; return 6; }
  stage_face_z nj2w_bed2026_final nj2w_bed2026 $B || return $?
  # the curve number: setup_face_z copied nj2w_bed2026's scs byte for byte (it checks every variable but z); prove that
  # scs is the NLCD 2025 CN (set_template_cn.py dry run: cn_2025_v4 must reproduce it, and change nothing)
  step cn_2026 env NJ_DOMAIN=nj2w_bed2026_final python -u scripts/set_template_cn.py \
    experiments/nj2w_bed2026_final/_template_sealed --check-from cn_2025_v4 --cn cn_2025_v4 > $O/cn_check_2026.log 2>&1 \
    || { tail -20 $O/cn_check_2026.log; return 9; }
  grep -q "reproduces the stored scs: True" $O/cn_check_2026.log && grep -q '"n_active_changed": 0' $O/cn_check_2026.log \
    || { echo "🔴 the template's scs is not cn_2025_v4"; grep -v -i warn $O/cn_check_2026.log | tail -20; return 9; }
  echo "   scs = cn_2025_v4 (reproduced bit for bit, 0 active faces would change)"
  echo "══ PART B done $(date)"
}

part_a || FAILED+=("A(2012):$?")
part_b || FAILED+=("B(2026):$?")
quota
if [ ${#FAILED[@]} -eq 0 ]; then
  echo "== ALL DONE $(date): nj2w_bed2012_final + nj2w_bed2026_final staged on their registered fingerprints"
  exit 0
fi
echo "🔴 FAILED parts: ${FAILED[*]} $(date)"; exit 1
