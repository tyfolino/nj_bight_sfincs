# Final beds for Model 2.0.2 (provisional): one method, two survey dates (2026-11-30, agent FB)

User decision D1 (11-30, `logs/paper_audit_fable_2026-11-30/SYNTHESIS.md`): final2 + the dune / seawall notch overlay +
the 2026 recipe's lower-only water rule applied to the 2012 bed. Registered as domains `nj2w_bed2012_final` /
`nj2w_bed2026_final` (`nj_sfincs/domain.py`, `premier.py`; tests `tests/test_final_beds.py`). **Prepared, not submitted.**

## The two rules (one sentence each)

- **Notch fill (2012 bed only):** where the 2010 USACE lidar tier dives to ~0 m at its NoData edge on the dune / seawall
  line, the crest is refilled raise-only to min(CUDEM, the median crest of the intact transects within 300 m either side
  = the 2010 tier's own pre-Sandy crest) (22 stretches, 8.6 ha; the Edgewater club frontage left open).
  Why 2012 only: on the 2026 bed every one of the 38,278 notch pixels is 2015-2024 lidar (32.0k painted by modern lidar, 6.3k
  beach-face water-lower pixels), not the 2010 tier, and the six low 2026 crests were triaged as real (11-24,
  `logs/notches_2026bed_2026-11-24/`). Not a double count with the Sea Bright weir: the weir's crests on the notch
  transects ARE the same neighbour cap (`seabright_fable_2026-11-23` arm), and a barrier is max(weir crest, ground sill),
  not their sum; the fill only makes the bed raster / face z (SnapWave's bed) agree with the weir.
- **Water rule (both beds):** inside NHD-mapped water (not lakes), outside the bed's date-matched surveys, a lower
  2015-2024 lidar value replaces the DEM surface (lower-only); applied before every survey / fix overlay, so those still
  win. (2026 bed: `modern_land_lower_nj2:min`, unchanged. 2012 bed: `water_lower_2012_nj2:min`, new.)

## Why NOT the literal 2026 rule on the 2012 bed (decision for the user)

The 2026 rule's "water" W = NHD water OR the 2012 bed below MHHW. Applied literally (`w1_water_rule_stats.py`, V1) it
would lower the final2 2012 bed by > 0.10 m on 292 km² (mean −0.56 m), 250 km² of it where the 2012 bed is ≥ −0.25 m —
mostly intertidal MARSH platforms (Delaware 188 km²), a swap of the 2012-era marsh DEM for 2015-2024 lidar, not a
water surface replaced by a bed. Restricted to NHD-mapped water (V4, built): 87.8 km² lowered (mean −0.80 m; Delaware
63.5, Atlantic / Cape May back bays 7.4, Barnegat 4.1, LBI 3.7, NY / Raritan 3.2, Monmouth 1.0), 98 % from topographic
lidar. Vintage consequence: on those pixels the "circa-2012" bed holds a 2015-2024 reading — a lower water surface or
exposed bed where the 2012-era DEM held a flat water surface (0 … +1 m); topobathy lidar (post-2012 channel change)
contributes ~2 km². Options: **(A, built) V4**; (B) literal V1 (rebuild the overlay with `--write` on V1, re-run w2/w4,
re-register); (C) no water rule (keep the method difference, state it as a caveat). Numbers: `out/w1_run1_V0-V3.txt`,
`out/w1_water_rule_stats.txt`.

## Checks

All on the EXACT predicted final3 table (`w2_predict_final3.py`: 959 of 1,301 cell blocks + 965 uv blocks re-run with the
builder's own code, 3 workers on holder 64596621; SELF-TEST: one block per level re-run on final2's recipe is
BIT-IDENTICAL to final2). Predicted: 271,341 faces / 429,129 uv points change vs final2; 0 active changed faces outside
the overlay-touched set.

- **Fingerprints (setup_face_z.py arithmetic; reproduces NJ2W_BED2012 / NJ2W_BED2026 exactly):**
  `nj2w_bed2012_final` = (5181372, 4367, `71c9af048f8e2e02`); `nj2w_bed2026_final` = (5181372, 4367, `9f29b7aa86148b43`)
  (`w3_predict_2026.py`, on the built `_subgrid_nj2_2026_final2`, md5 in `final2_tables.md5`).
- **River gates** (11-29 boxes) on predicted final3: Raritan max connect −2.50, Hackensack S2 −3.44, Big Timber −1.24: PASS
  (= final2). 2026 final2 re-gated today: PASS.
- **Mean ground** (active faces): UP > 1 cm on 296 faces / 0.185 km² (p50 +0.58, max +5.17 m) = the notch fill only
  (z_zmin up on 190 faces, all 38.93–40.37 N on the barriers); DOWN > 1 cm on 182,503 faces / 270.9 km² of face area
  (p50 −0.08, min −8.33 m) = the water rule (Delaware 170 km², Cape May/Atlantic 32.7, LBI 18.7, Barnegat 14.8, NY 14.4,
  Monmouth 4.6, other 15.8).
- **Connectivity** (minimax from the forced boundary): LOWER by > 0.10 m on 204.3 km² (p50 −0.48, p10 −1.20 m; Delaware
  139.2, Cape May/Atlantic 19.0, Barnegat 13.9, LBI 11.7, NY 8.2, Monmouth 3.1); HIGHER only behind the notch fill:
  316 faces / 0.198 km² (max +3.11 m; Monmouth 63 faces p50 +2.03). Method-difference set (2012 connects > 0.5 m higher
  than the 2026 final2 bed): 655.0 → 546.8 km² (108.2 closed; Delaware 388 → 313, Barnegat 17.0 → 7.7, Cape May/Atlantic
  46.3 → 37.1, LBI 26.5 → 21.1, NY 108.2 → 105.4). So the rule removes about a sixth of the "2012 vs 2026" connectivity
  difference; the rest is the 2026 bed's marsh / land lidar (date) and its newer surveys, as intended by "differ only by
  survey dates". (This 655 km² is all faces, a coarser count than the 11-29 audit's 50 km² of relevant clusters.)
- **A1 (d), the 235 "z_level up" entries** (`a1d_zlevel_up.py`): z_level holds the water levels at EQUAL FRACTIONS of a
  face's own volmax (hydromt `subgrid_v_table`); a lower-only paint adds volume, so the level holding k/9 of the larger
  volume can rise. 235 entries on 59 faces, all with volmax up; the storage curve V(z) is ≥ the old one on 1,895 of 1,910
  changed faces; on 15 the 10-level linear table reads up to 389 m³ (0.16 m over the face) less at some level — table
  discretisation of a changed hypsometry, no ground raised.
- **Weir u/v counts per bed**: change per bed (CLAUDE.md §5: a point is kept only where crest > the link's uv_zmin). The notch fill raises uv_zmin UNDER the Sea Bright weir line (2.0.1 added it after the 11-23 test), so Sea Bright points may drop; the water rule lowers uv_zmin near dikes / levees, so points may be added. `w5_weir_counts.sh` (engine_snap_f32.py, the premiers' own sfincs.weir): 2.0.1 2012 run 3994 (= its log), final2 2012 3994, **final3 2012 PREDICTED 3999**; 2.0.1 2026 run 4057 (= its log), **final2 2026 4057**. FR: re-predict on each staged run dir regardless.


## The job (`run_final_beds.slurm`; ~1 h, 16 cores, 240 G, limit 3 h)

Part A (2012): build `_subgrid_nj2_2012_final3` (~16 min) → `gate_final3.py 2012` (built table = prediction on every
active face / link + the 11-29 river gate) → `setup_face_z.py` → fingerprint = registered. Part B (2026): md5 of
`_subgrid_nj2_2026_final2` → gate → `setup_face_z.py` → fingerprint → `set_template_cn.py` dry (scs = cn_2025_v4).
A failure in one part does not stop the other; idempotent; never overwrites a staged domain with another fingerprint.

    md5sum $(cat logs/final_beds_2026-11-30/md5_files.txt) > logs/final_beds_2026-11-30/expected.md5
    EXPECT_MD5=logs/final_beds_2026-11-30/expected.md5 sbatch logs/final_beds_2026-11-30/run_final_beds.slurm

For FR: arms must declare `subgrid_from = DOMAINS[d].face_z_from` (the templates' own sfincs_subgrid.nc is neither bed),
and re-predict weir u/v counts per bed with `logs/walls_elizabeth_rahway_2026-11-05/engine_snap_f32.py` (see Checks).

## Files

`w1_water_rule_stats.py` (variants + the overlay), `w2_predict_final3.py` (exact block-wise prediction + self-test),
`w3_predict_2026.py` (2026 sha + self-tests), `w4_prebuild_checks.py` (connectivity), `w5_weir_counts.sh`,
`a1d_zlevel_up.py`, `gate_final3.py`, `run_final_beds.slurm`, `md5_files.txt`, `final2_tables.md5`, `seawall_tiles.md5`;
outputs in `out/`. Overlay: `data/bed_fixes_2026-11-30/overlay/water_lower_2012_nhd_v1.tif` (scratch, 155 MB).
