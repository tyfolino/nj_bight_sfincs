# Model 3.0.0 step 3: ONE merge script for both beds (brief, 2026-12-18)

The step after the bed sweep (`logs/bed_sweep_2026-12-18/`). Plan source: `docs/STATUS.md` "NEW DIRECTION (user 12-01)":
one pre-Sandy ("2012") and one "December 2026" bed, built ONCE by one script. The output is one merged DEM per bed plus a
per-pixel SOURCE-INDEX raster (globato idea, not the tool), and the structures come as dated weir / drn sets from the
registry composer. Nothing is built yet.

## What the script replaces

The current final beds are a 33-tier overlay stack on a long elevation list. Each one was hand-added over Oct–Nov:
- `experiments/nj2w_bed2012_final/_subgrid_nj2_2012_final3/provenance.txt`
- `experiments/nj2w_bed2026_final/_subgrid_nj2_2026_final2/provenance.txt`

The script must reproduce each stack in ONE readable recipe (an ordered list of tiers, each with a reason row in
`logs/docs_2026-11-30/bed_fix_table.csv`). Then it adds the sweep's rows. The step-3 regression check is that the
recipe with no sweep rows reproduces today's merged rasters pixel for pixel, or with every difference explained.

## Decisions it carries (all user, 12-18)

| id | decision | where |
|---|---|---|
| DEC-A | roads over tidal creeks with no bridge in OSM / NBI: **keep the embankment** by default; a registry drain only where a culvert is documented (W8 GSP culvert = the first candidate) | `water/REPORT.md` eye-check answers |
| DEC-B | `a12_gauge_depth_v1`: lower each A12 channel's lidar water surface by its USGS gauge's mean depth (flagged as assumed-uniform) | `water/fix_rows.csv`, `water/out/a12_depth_rule.csv` |
| DEC-C | NLD dikes as weirs in the **inundation** (gates-open) set; NOT in the storm sets | `barriers/fix_rows.csv` `weir_nld_dikes_inund_2026`; geometry `barriers/out/nld_*` → registry rows + `build_registry.py` |
| DEC-D | `gloucester_culverts_v11` **adopted**, both sets | registry row 67 + variants (done 12-18; regression PASS) |
| DEC-E | Pond Creek Marsh water-control structures, a dated, gated registry entry (2026 bed) | registry row 68, status `todo`: NO GEOMETRY yet |

Eye checks (`water/REPORT.md`, "Eye-check answers"): the only bed rows they turn on are W2 (2026, lower-only 0.78 m),
W7 (2012, lower-only −1.54 m; open, as the 2026 bed is: user 12-18) and B1 (Takanassee: lower-only under
Ocean Ave inside the lake, 2026). All the others are kept.

## Open before or inside step 3

1. **Pond Creek geometry:** the berm line + 5 structure positions (WSP / NJDEP drawings not found). Also: does the
   2026 bed's 2015–24 lidar already hold the new berm? Without the entry, the 2026 storm set lets surge into the marsh
   at 0.55–0.89 m.
2. **2012-bed land swap: DECIDED (user 2026-12-14, re-confirmed 12-18).** Swap to the pre-Sandy USGS NED 1/9″ DEMs on
   the five conditions in `logs/presandy_land_2026-12-01/README.md` ("DECISION"):
   - a tier below NCMP 2010, CoNED and every channel tier, and above CUDEM / NJ 10 ft;
   - only where both surfaces are ≥ MHHW and outside NHD water;
   - a per-project geoid shift;
   - hard seams, no feathering;
   - NE NJ 2007 swapped too.

   No named exceptions: both imagery checks (Kearny, Newark Energy Center) were DONE and gave the plain rule. Still to
   do: the full-domain tile pull (~40 NJ tiles, ~10 GB) and the project reports' stated accuracies.
3. **NLD dike rows** in the registry (16 systems in the inundation set): `build_registry.py` geometry + regression.
4. Nested crests behind an outer crest only show after the merge: re-run `water/w1_flood.py` on each NEW bed
   (≈ 3 min per bed) and read whatever is new.
5. Staten Island roads were not pulled (two moderate sites): pull them when the S1 check re-runs.

## Traps (CLAUDE.md §5)

- Overlay, never prepend (`rebuild_subgrid.py --overlay` semantics: the premier's merge untouched, nearest paint on top).
- The rasters are ROTATED: go through the affine, and never use a boundless read.
- The nj3 frame is padded by one level-0 cell (`frame_pad_cells`), so the merged raster's lattice differs from nj2w's.
  The regression in "What the script replaces" compares on nj2w's frame first, then re-grids.
- Hard-linked inputs: break links before any write into a staged dir.
- Budget about 25 G of scratch per bed build. Read heavy work through a sleeping-holder allocation (Slurm 25.11),
  never on the VS Code node.
