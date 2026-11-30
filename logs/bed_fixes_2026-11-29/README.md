# FINAL2 beds: the Fable bed audit's fixes (2026-11-29)

User 11-29 (all recommended options): fix the audit's blocker 1 + should-fix 4 + 5 on the 2026 bed, apply the fixed
channel paints to the 2012 bed too, re-test with a spring-tide run (2026) and a waves-off Sandy pair (2012). Audit:
`../bed_audit_fable_2026-11-29/README.md`. **Prepared, NOT submitted** (a Fable deltas-only re-check comes first).

## What changed and why

| fix | file (new; v1 untouched) | why it was broken | the fix |
|---|---|---|---|
| Raritan, Sayreville bend | `raritan_upper_channel_v2.tif` | **A CHART gap.** ENC US5NYCAB has no dredged area through the bend: Crab Island Reach and Northwest Reach DRGAREs are 446 m apart, and the bend is charted as DEPARE 2–5 m (one 12.5 ha polygon touching both reaches). v1 painted the DRGAREs only, so everything upriver connected over the 1934 flat at −1.35 m. | the shortest path from the Crab Island paint to the Northwest paint **inside that DEPARE and the NHD polygon**, buffered to 60 m (the reach ends are 61 m wide), at −4.76 m (Crab Island's floor = 3.8 m below MLLW, inside the chart's 2–5 m band): 1.87 ha, 1,171 new px |
| Raritan, slot start | same file | **The builder's.** `s5_build_overlay.py` started the 40 m slot at chain s = 18,300 m; the "Raritan River" DRGARE ends at s = 18,171 m → a 132 m gap. | the same slot from 100 m inside the polygon (s 18,071) to 18,350 m at −3.97 m: 411 new px. v2 = v1 wherever v1 paints (asserted); the paint is now ONE piece (8 m dilation: 3 → 1) |
| Hackensack S2 lip | `hackensack_drgare1971_v2.tif` | The paint stopped at the DRGARE's south edge (40.8487). The engine's link sill is the HIGHER of the two half-window minima (`hydromt subgrid_q_table`: `zmin = max(zmin_a, zmin_b)`), and the downstream face's north half holds no deep pixel → −1.97 m on every link out of S2. | extended ≤ 140 m south into the chart's DEPARE ≥ 2 m ∩ the NHD polygon (lat 40.8476–40.8487), v1's rule (3.3 m below MLLW = −4.38 m) and guards (+ the final 2026 bed < 0): 392 px, 0.63 ha |
| Big Timber Creek, Clements Bridge Rd (39.8334, −75.0704) | `bigtimber_clements_slot_v1.tif` | `riverbed_hier_bigtimber_v4` paints the creek at −3.8 m on both sides and stops 67 m apart across the crossing; under it: the 2020s lidar deck (2.4–9.7 m, 2026 bed) and a flat ~0 m water surface (both beds). Crest +0.88 m (2026) / +0.04 m (2012). | a 16 m × 123 m slot on the line joining the two reach thalwegs, 10 m into each, floor −3.78 → −3.80 m (the reach ends' p10), lower-only, no bed guard (the deck must go). Not the `deck_fix_v4b` rule alone: lowering the deck to its bank leaves the ~0 m flat (= the 2012 crest). |

**2012 bed** gets all six channel paints (`hackensack_h03725_v1`, `hackensack_drgare1971_v2`, `hackensack_route3_enc_v1`,
`raritan_upper_channel_v2`, `cooper_drgare1980_v1`, `bigtimber_clements_slot_v1`), each `:min`, LAST. Each channel predates
2012: H03725 1915; DRGAREs 1971 (Hackensack), 1988 / 1962 / 1956 (Raritan), 1980 (Cooper); Route 3 from the chart soundings.
⚠️ **Judgement call — Big Timber on 2012:** you said "2026 only unless the audit shows the channel open in 2012". The
audit's evidence is that the 2012 crest is a FILL (the CUDEM ~0 m water surface under the bridge, the same paint gap in the
same tier); a tidal creek under a long-standing road bridge was open in 2012. So I included it. To drop it: delete the
last entry of the 2012 list in `build_final2.sh` (one line) and the slot from `check_prebuild.py`'s 2012 list. Its 2012 effect
is small (the +0.04 crest is far below Sandy's water there).

**Catalog** (`data/data_catalog.yml`, end): 8 keys with md5 — the five 11-23..11-28 path overlays registered (same files)
+ the three new ones; `data/{hackensack_bed_2026-11-23,reach_screen_2026-11-27,bed_fixes_2026-11-29}` are new symlinks into
`/scratch/tpj8/nj_bight_sfincs_data/` (the inputs tier of the desktop pull should take them). final_cooper's provenance paths
stay valid (nothing moved). `build_final2.sh` refuses unless every file's md5 = the catalog's.

**Registry** (`nj_sfincs/experiments.py`, 2026-11-29 block; `tests/test_nj2_domain.py::test_final2_arms`; suite 658 OK):
- `nj2w_bed2026 / bed-final2026f2+tide-0ft-msl2026-spring6d+weir-normalweather200` = the F_c spring6d arm with
  `subgrid_from = _subgrid_nj2_2026_final2` and `weir_from` back to the 2.0.0 normal-weather file — the one the F_c run used
  on 11-27 (the registry's F_c entry now names the 11-28 file). `weir-normalweather200` = that file.
- `nj2w_bed2012 / bed-final2012f2+p4-nowaves+struct-cohansey-checkvalve+weir-dikes-levees+weir-seabright` = 2.0.1 waves off
  with `subgrid_from = _subgrid_nj2_2012_final2`.

## Pre-build check (`check_prebuild.py`, `profile_prebuild.py` → `checks_prebuild.txt`)

At the ENGINE's level, before any build: face `z_zmin` and link `uv_zmin` re-derived from each base bed's level rasters with
the overlays painted on (nearest, `:min`), then the audit's connectivity screen (minimax from the forced boundary).
**Self-test:** the re-derivation on the unmodified beds reproduces the stored tables (|uv_zmin| ≤ 0.0009 m, |z_zmin| ≤ 0.03 m,
p99 ≤ 0.001 m) in every box. Connect level never raised anywhere (lower-only).

| reach | 2026 (final_cooper → final2) | 2012 (base → final2) |
|---|---|---|
| Raritan above the bend → New Brunswick | −1.35 → **its own floor**: −4.75 (bend), −3.96 (Raritan River reach + slot), rising to −2.14 at New Brunswick | the same |
| Hackensack S2 (Little Ferry → Hackensack) | −1.97 → **−3.43** (the existing pool control at lat 40.812, 2.4 m below MLLW; not the paint's −4.38, not a tidal limit) | −1.33 → −3.44 |
| Big Timber Creek above the bridge | +0.88 → **−1.24** (the creek's downstream control) | +0.04 → −1.24 |
| Hackensack central + Route 3, Cooper | (already in final_cooper) | Hackensack −1.33 → −3.97; Cooper −0.01 → −2.74 |

NOTED, not fixed (minor): 11 Route 3 painted faces (25 m, lat 40.8032–40.8050, lon −74.0702…−74.0682; 0.7 ha) are a side
pocket of the v1 Route 3 paint that connects only at −0.21…+0.02 m (2026, unchanged) / +0.65 m (2012): storage, not a path.

## The job (`run_final2.slurm`, ONE job, ~10.5 h, 64 cores, 320 G, limit 16 h)

- **A (2026):** build `_subgrid_nj2_2026_final2` (`build_final2.sh 2026`: md5 / provenance / fingerprint = `premier.expected()`
  / confinement to the new overlays HARD; ~30 min) → stage the f2 spring6d arm → checks + **vs the F_c RUN: only the subgrid
  and the start derived from it differ (HARD)** → solve (~4 h) → WHOLE + not resumed → `read_hack_final2.py` /
  `read_raritan_final2.py` → `results/f2/` (the copies put F_c in the retired V1 slot: "F2 − Fc" = the fixes' effect; both
  self-tested on arm A, every delta 0).
- **B (2012):** build `_subgrid_nj2_2012_final2` (~30 min) → N0 = 2.0.1 waves off on the base 2012 bed (re-run; ~2.2 h) →
  NF on final2 (~2.2 h) → validate both → `paired_hwm_bootstrap.py NF N0 --by-basin` (median, 50 m), his series, gauge peaks
  → `out/{hwm_pair_bed2012_wavesoff,his_bed2012_wavesoff,metrics_rows_2012}.txt`.
- A failure in one part does not stop the other; every step is idempotent; a requeue re-runs unfinished solves clean.

**Footprint:** scratch 968 G now. Kept: two bed tables ~27 G each + the f2 tide run ~5 G + two Sandy waves-off runs ~7 G each
≈ **+73 G → ~1,040 G, over the 1 T soft limit** (grace clock); peak during a build ~+45 G more (~1,085 G), under the job's
1,228 G ceiling and the 2 T hard limit. The desktop pull's retire (~64 G) brings it back under. After the reads,
`bed-final2026c+…spring6d` + `_subgrid_nj2_2026_final_c` (~7 G) can go too.

**Submit** (after the Fable re-check), from the repo root on a node that sees the edits:

    md5sum $(cat logs/bed_fixes_2026-11-29/md5_files.txt) > logs/bed_fixes_2026-11-29/expected.md5
    EXPECT_MD5=logs/bed_fixes_2026-11-29/expected.md5 sbatch logs/bed_fixes_2026-11-29/run_final2.slurm

🔒 While it is queued / running: no edits to `nj_sfincs/*`, `run_experiments.py`, `data/data_catalog.yml`, the weir / drn
files, the scripts in this dir, or the overlay files (`md5_files.txt`).

## Not done here

- Registering the final bed as a DOMAIN (the audit's blocker 2: `setup_face_z.py` → new sha, then `set_template_cn.py`
  again): after this job, once the bed is accepted.
- No silted bracket for v2 (F_c was chosen 11-28).

## Fable re-check (11-29) → two additions before submission

`../bed_audit_fable_2026-11-29/recheck_2026-11-29.md`: no blockers. Added both should-fixes:
1. **Post-build sill gate** `post_build_gate.py` (after each build, before any solve; exit 3 stops that part): the
   connectivity minimax on the BUILT table's stored `z_zmin` / `uv_zmin`, over PAINTED faces only (z_zmin lowered > 5 cm
   vs the unpainted base bed): Raritan above the bend max connect ≤ −2.0, Hackensack S2 ≤ −3.0, Big Timber ≤ −1.0.
   Self-tests: the predicted tables (`prebuild_*.npz`) PASS on both beds (−2.50 / −3.43 / −1.24); the current
   `final_cooper` bed FAILS all three (−1.35 / −1.97 / not painted) — the gate sees the lips.
2. **N0 vs the retired 2.0.1 waves-off run** (`_retired/<N0>/sfincs_his.nc`): `his_noise.py` → `out/his_N0_vs_retired.txt`
   (expect mm; a report, not a gate).

**Submitted 2026-11-29: job 64562158** (`final2_beds`, 16 h limit; EXPECT_MD5 = `expected.md5`, 57 files).
