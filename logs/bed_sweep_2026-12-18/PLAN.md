# DEM-level bed sweep of both beds — Model 3.0.0 step 2 (2026-12-18)

User 12-01 ("NEW DIRECTION", `docs/STATUS.md`): ONE pre-Sandy ("2012") bed and ONE "December 2026" bed, debugged ONCE,
then built from ONE merge script (step 3) on the nj3 mesh (step 4). This sweep is the "debugged once": it finds the
defects that the merge script must fix. **It changes nothing:** no bed edits, no overlays built, no registrations.

Method: [docs/BED_QUALITY.md](../../docs/BED_QUALITY.md) §1 rules (C1 a lidar water surface is not a bed; C3 decks
are not ground; barriers narrower than a cell are weirs) and §5 (independent sources FIX; rank by hydraulic consequence;
the audit is a locator, not a to-do list). User priority (11-06): fix only what opens or blocks a flow path near real
Sandy water or an asset.

## Beds swept (pixel level, not the mesh: 3.0 has a new mesh)

| bed | merged raster | note |
|---|---|---|
| 2012 | `experiments/nj2w_bed2012_final/_subgrid_nj2_2012_final3/subgrid/dep_subgrid_merged.tif` | 🔴 ROTATED frame (CLAUDE.md §5): go through the affine |
| 2026 | `experiments/nj2w_bed2026_final/_subgrid_nj2_2026_final2/subgrid/dep_subgrid_merged.tif` | same |

`provenance.txt` in each dir names the recipe; the tier list is in `nj_sfincs/domain.py` / `experiments.py`.

## The checks

| id | question | direction | lead |
|---|---|---|---|
| **S1** | a ridge (deck, causeway, culvert road, fill) across MAPPED water that the bed holds above the water level | blocks flow | water agent |
| **S2** | a lidar / DEM WATER SURFACE (flat, ~0 m or ~pool) standing in for a channel bed, where a survey / chart / NHD says channel | blocks or shrinks flow | water agent |
| **S3a** | a mapped barrier (NLD levee crest, dune crest, seawall / bulkhead, registry weir) that the bed + the dated weir set holds LOWER than its source crest, or a gap in it | opens flow (never searched before) | barrier agent |
| **S3b** | a ridge in the bed that no barrier source supports, across a low-ground path (spurious barrier on land) | blocks flow | barrier agent |
| **S4** | S1–S3 on the DE / PA / Staten Island banks (never swept; BED_QUALITY §6) | both | each agent, its own checks |
| **S5** | the nj3 A12 river band (57 channels, `data/nj3_design/refinement_nj3.geojson`): at 12.5 m the pixel bed's channel now reaches the mesh, so S1 / S2 defects there newly matter | blocks flow | water agent, first |

## Ranking (fixed before computing)

Consequence = what changes if the defect is fixed: the area of NORMALLY-DRY land (CLAUDE.md §6 definition) whose
connection level from the forced boundary moves by more than 0.10 m, reported with the level of the water that would use
the path. Water levels: 2012 bed = the Sandy peak (2.1.0 waves-off run, `experiments/nj2w_bed2012_final/p4-nowaves+…`);
2026 bed = MHHW + 0.6 m and the same Sandy peak (a proxy). Flag a candidate within 500 m of a power site
(`data/power_infra/`) or a scored HWM / gauge.

Each candidate ends in one of three decisions: **auto-fix** (an independent source documents the fix), **auto-leave**
(no consequence, or the source supports the bed), **EYE CHECK** (the sources disagree and the consequence is real).
At most 15 eye checks across both agents (memory: cap at ~15; decide the rest from independent signals).

## Outputs

`water/` and `barriers/` each hold `REPORT.md` (plain-language summary first) and `candidates.csv`:
`id, bed, check, rule (C1/C3/S/X), lon, lat, what, independent_source, proposed_fix (lower-only / raise-only / weir line / none),
consequence_km2, level_m, near_sandy_water, near_asset, decision, confidence, evidence`. Eye checks also carry a Google Earth
link (historical imagery) and one question each. The fixes feed the step-3 merge script as fix-table rows
(`logs/docs_2026-11-30/bed_fix_table.csv` schema).

## Compute

Holder `bedsweep_hold` 65468778 (nonpre, 32 cores, 170 G, 24 h): `srun --jobid=65468778 --overlap -n 1 -c 16 --mem=80G …`.
At most 16 cores / 80 GB per agent, one heavy process at a time. Nothing heavy on hal0400 (the VS Code job: 8 cores,
128 G shared with the editor).
