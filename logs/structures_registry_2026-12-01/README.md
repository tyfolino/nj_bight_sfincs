# Dated structure registry + weir composer (DRAFT, 2026-12-01)

**What this is.** Structures (levees, walls, dikes, seawalls, gates) are SFINCS weir lines, kept apart from the bed.
Until today they lived only as long concatenated weir files, each a hand-edited copy of the last. This folder breaks
them into one registry row per line, each with a build date and a source, plus the exact geometry of every version of
that line. A small script then rebuilds a weir file for any date and gate state. The aim is ONE pre-Sandy ("2012") set
and ONE "December 2026" set, made by a rule instead of by editing files.

**Nothing outside this folder was edited.** No `data/`, `nj_sfincs/`, `docs/` or `experiments/` change, no job, no commit.
The proposed changes below are LISTED, not applied.

## The short version

- **The geometry store is lossless.** In reproduction mode the composer rebuilds today's three files **byte for byte**:
  the 2012 premier (52 polylines, md5 `bd4cec78`), the 2026 premier (53, `65925c6e`) and the normal-weather file
  (61, `5e535d1a`). It also reproduces the Cohansey `.drn` they all use.
- **The 2012 premier passes the date rule.** Composing for 2012-10-29, gates shut, with today's choice of versions,
  gives back the 2012 premier byte for byte. No *line* in it was built after Sandy. But two lines carry post-Sandy
  *crests* (below), and three line dates could not be pinned down.
- **The 2026 premier is missing what the dates put in.** For 2026-11-27, gates shut, the composer adds the **5 Port
  Monmouth lines** (built 2019–20) and the **Port Monmouth check valve**. It reports the **PVSC floodwall** (built May
  2026) as a TODO, because it has no geometry yet. With the lines in a different order, the result matches the 12-01
  Port Monmouth side run's weir exactly (58 polylines, same rows). That side run has **no** Pews check valve, although
  the user decided on gate shut + valve on 11-12.
- **The normal-weather file is already the composer's "December 2026, gates open" output**, byte for byte.

## Words used here

- **Line:** one registry row. One real structure piece, or one modelling device.
- **Variant:** one way a line is written into a weir file. A variant belongs to a bed (2012, 2026 or both) and a gate
  state (shut, open or both). Example: the Waackaack levee has 4 variants. They are gate shut or open, each on 2012
  crests or 2026 crests.
- **Device:** a line that is not a real structure: a tie at ground, a lidar sill or a mesh guard. It exists because a
  25–100 m cell averages away a divide that the lidar shows. Devices apply to both eras, but their crests are read
  on each bed's own lidar, so they have a variant per bed.
- **Gates shut / open:** the user's 12-01 rule. Gates are shut for storm runs and open for inundation runs (tide or
  still-water SLR). Some lines follow different rules, and the registry says so per line:
  - the Overpeck tidal dam is left out of storm runs (the model exception in MODEL.md §5) and shut in normal weather;
  - the dike notches and the Cohansey road gate are shut in both states;
  - Port Penn r1054 is open in both, because the gate is broken.

## Lines by family and era

Counts are registry lines. r1054 counts as 2 lines (pieces a and b); the Waackaack levee counts as 1 line, which is
written as 2 polylines when its gate is open. The last three columns are the composer's **proposed** sets (era
versions, every dated line in).

| family | registry | 2012 storm (= today's 2012 premier) | Dec 2026 storm | Dec 2026 inundation | examples / notes |
|---|---|---|---|---|---|
| levee | 12 | 11 | 12 | 12 | Keansburg ×4 (1973), Elizabeth RB/LB (1988), Rahway SB (1966), Rohm & Haas, Chester (1954), Henby ×2, **PM C2 levee (2020)** |
| floodwall | 4 | 1 | 3 | 3 | Bayway 85 m wall (at ground), **PM C2/C3 walls (2019–20)**, PVSC (TODO, no geometry) |
| gate (a line that IS a gate) | 4 | 1 | 3 | 2 | Cohansey Bacons Neck Rd (both states), **PM tide gate + road gate (shut only)**, Overpeck dam (open runs only) |
| dike | 21 | 21 | 21 | 21 | Delaware bayshore + Forsythe / Tuckahoe impoundments (lidar "locators") |
| seawall | 3 | 2 | 2 | 2 | Sea Bright – Monmouth Beach ×2; the club-frontage line was rejected 11-24 |
| bulkhead | 1 | 0 | 1 | 1 | North Wildwood 2nd–16th Ave (2019–22 + spring 2026) |
| dune-as-weir | 1 | 1 | 1 | 1 | East Keansburg bayfront dune |
| device | 18 | 15 | 18 | 18 | Overpeck bypass sill; Elizabeth/Rahway: 3 ties, 4 lidar sills, 7 mesh guards (+3 fitted on the 2026 bed only) |
| drain (`.drn`) | 3 | 1 | 2 | 1 | Cohansey check valve (both), **PM check valve (storm, 2026)**, Gloucester culverts (candidate, in no premier) |

Gates that sit inside other lines:

- the Waackaack navigation gate and the Pews stop logs (Keansburg);
- 8 NLD closures on the Elizabeth / Rahway routes;
- 18 + 29 pipe gates, drawn solid.

## Lines that may be post-2012 in the 2012 set

| line | what is post-2012 | evidence | confidence |
|---|---|---|---|
| `keansburg_levee_waackaack_gate_fixed` (12 vertices) and `east_keansburg_bayfront_dune` (3 vertices) | **The crests, not the lines.** The 2014 USACE beach fill raised these vertices by 0.40–1.83 m, and both premiers carry the raised crests. The user decided on 11-12 that "2012 bed = the 2012 crests" (`data/structures_v4/…_keansburg_2012crest.weir`), but that file never reached nj2. | `logs/keansburg_breach_2026-11-09/README.md` "Decision 2026-11-12" | **H** |
| `seabright_seawall_*` (2 lines) | The wall is pre-2012. The 12-01 audit cites "rock wall rebuilt, gaps closed (2019)". If the 2019 work closed real gaps, the 2012 line (with its notches capped to their neighbours) is too tight for 2012. The 11-22 scan read the notches as an artifact of the 2010 lidar tier, not as gaps. | `logs/bed2026_audit_2026-12-01/REPORT.md`; `logs/seawall_crest_scan_2026-11-22/README.md` | M |
| `cohansey_bacons_neck_rd_gate_nld1205000177` + its check valve | Build date **unknown**. NLD has no year, the sheet-pile walls are undated, and one web search found nothing. | NLD layers 15/16 | L |
| `bayway_elizabeth_river_wall_nld1205000013` | Build date unknown (NLD: locally constructed, owner unknown). **Harmless:** it is drawn at lidar ground, so it adds no barrier. | NLD | L |

Every other line stood in October 2012. Some dates are documented, others inferred.

- **Documented:** Keansburg 1969–73, Elizabeth 1988, Rahway 1966, Chester 1954, the Overpeck dam (before its 1981
  inspection), and the agri meadow banks (centuries old).
- **Inferred:** Henby, Rohm & Haas, and the refuge and Delaware impoundments. They are old industrial or refuge
  works, and no post-2012 project was found on them. The audit also found no rebuild: "every other line in the
  53-line weir file stood in 2012".

**Vintage caveat (not a dating problem):** several 2012-set crests were read from lidar flown after 2012. The
Keansburg traces use CUDEM 2018v2, the Elizabeth/Rahway ground lines use NJ 10 ft (2014–19), and the dike crests use
the merged 2012 bed. The only place where this is known to matter is the Keansburg fill above.

## Post-Sandy works missing from the December 2026 set

| work | built | state today | what the composer does |
|---|---|---|---|
| **Port Monmouth C2 (Pews tide gate, pump-station levee, sheetpile) + C3 (Port Monmouth Rd floodwall, Old PM Rd roller gate)**: 5 lines | C3 Jul 2019, C2 Aug 2020 | Not in the 2026 premier. Only in the 12-01 side run (job 64634425). The 3 non-gate lines are in the normal-weather file. | **Adds all 5 for gates shut; the 3 non-gate lines for gates open** |
| **Port Monmouth Pews check valve** (`portmonmouth_pews_gate_checkvalve.drn`) | Aug 2020 | User decision 11-12: storm = gate shut + valve. **Missing from the side run too.** Its face centres were picked on the v4 mesh, so re-check them on nj2. | adds it for gates shut |
| **PVSC Newark Bay plant perimeter floodwall** (two rings, design crest 5.79–6.40 m) | May 2026 | Not traced yet | reports TODO: "stands on the date, NO GEOMETRY" |
| Elizabeth / Rahway guard set on **2026 ground** (15 lines re-crested + 3 new mesh guards) | n/a (a bed-consistency fix, not a work) | Built 11-06 and used by the normal-weather file, but the 2026 *storm* premier still uses the 2012-bed guards. With those guards the Bayway (RB) area first floods at 2.76 m on the 2026 bed, against 3.21 m with the 2026 set (static, v4 mesh + `_subgrid_modern2026`; not re-checked on nj2). | era mode swaps them in (C2 in `regression.txt`) |

Not in the registry (notes only, from the 12-01 audit): the MCUA Sayreville and Edison rings, JMEUC, the Jersey City
Medical Center wall, the Absecon Inlet seawall and the Atlantic City bulkheads. Long Slip is a bed fix, not a weir.

## Proposed changes (NOT applied; the user decides)

**2012 set** (C1 in `regression.txt`, `composed/C1_…weir`):

- Swap 2 lines to their 2012-crest versions: 15 crest values lower, positions unchanged.

**December 2026 storm set** (C2, 61 polylines):

- Add the 5 Port Monmouth lines and the Pews check valve.
- Swap 15 Elizabeth / Rahway ground lines to the 2026-ground versions, and add the 3 mesh guards (m1, m2, a1).
- PVSC to follow, once it is traced.

**December 2026 inundation set** (C3):

- Identical to today's normal-weather file. The only addition would be PVSC (with its gates open) once it is traced.

**Before any of these is staged:**

- Predict the engine u/v count on each bed's run dir with `logs/walls_elizabeth_rahway_2026-11-05/engine_snap_f32.py`.
  The count is per bed (CLAUDE.md §5), and it was not computed here.
- Check marks within 50 m of each line. No mark is within 50 m of the Port Monmouth lines (6154 is 1,064 m away). The
  Keansburg vertices do not move.

The 2012 inundation set (C4) has **no Elizabeth / Rahway gates-open version on 2012 ground**. Today's gates-open
version lowers the line to the 2023–25 lidar under each closure. The composer uses that version and prints a
FALLBACK warning.

## Open questions for the user

1. **Keansburg 2012 crests:** you decided on 11-12 that the 2012 bed takes the 2010 crests (15 vertices, the K2 Carr
   Ave gap open), but nj2's 2012 premier still has the post-2014-fill crests. Should the 2012 set take them?
2. **Pews railroad stop logs:** NJDEP says the closure is "no longer operable", so it may have been open in Sandy.
   Should the 2012 and 2026 storm sets keep the stop logs shut (today, 4.43 m) or open (1.77 m trail floor)?
3. **Sea Bright seawall:** did the 2019 work close real gaps that stood in 2012? If yes, the 2012 line needs those
   gaps (an imagery check of 2012 vs 2019).
4. **Cohansey Bacons Neck Rd gate:** when was the causeway's tide gate / sheet-pile built? It is in both sets today.
5. **December 2026 storm set:** adopt the 2026-ground Elizabeth / Rahway guard set and the Pews check valve, after an
   engine u/v prediction on the 2026 bed and a face-centre check on nj2?
6. **PVSC:** trace both rings with the picker at the design crests (19 / 20 / 21 ft) with all 10 gates shut for
   storms? For inundation runs, should those gates be open (the sills are unknown) or shut?

Smaller items, with the default the registry takes:

- **Port Penn r1054:** open in both beds until imagery shows the gate rebuilt.
- **North Wildwood bulkhead:** stays one line dated 2026-05-31. Split it only if a mid-2020s bed is ever built.
- **Forsythe impoundment:** possible Sandy damage or repair to its dike was not checked.

## How to use

```bash
cd logs/structures_registry_2026-12-01
python build_registry.py            # re-extract geometry/ + variants.csv + lines.geojson from the source files (checks inside)
python compose_weirs.py --regression                     # the checks above -> regression.txt, composed/*.weir|.drn
python compose_weirs.py --date 2026-12-31 --gates shut --out /tmp/x.weir --drn-out /tmp/x.drn --compare <ref.weir>
python compose_weirs.py --date 2012-10-29 --gates shut --variants legacy   # today's version choices, dates applied
```

- **Options:**
  - `--bed` overrides the bed taken from the date (a date up to 2012 gives the 2012 bed, later dates the 2026 bed).
  - `--status adopted,decided,derived,candidate` lets in the Gloucester culverts and other candidates.
- **To date a new structure:**
  1. Add a row to `registry.csv`: `built_compose`, `beds`, `status`.
  2. Add its geometry to `build_registry.py` and re-run it.
  3. Re-run `--regression`.
- **Workflow from here:**
  - `registry.csv` is hand-edited from now on. `seed_registry_csv.py` wrote it once and refuses to overwrite it without
    `--force`.
  - Composed files are not used by any run. Copy one into `data/` only after the user decides, and only when no queued
    job's md5 guard covers that path.

## Files

| file | what |
|---|---|
| `registry.csv` | 67 rows (64 weir lines + 3 drn). For each: family, device, NLD / system id, crest source, built (text + source + `built_compose`), modified, gate (which, how stored, rule), era-crest note, beds, status, confidence, flag (`POST2012?`, `MISSING2026`, `ERA`, `GATE?`), evidence log |
| `variants.csv` | 89 variants: bed, gate state, which current file uses it (`legacy_for`), source file, rows md5, crest min / median / max, length |
| `geometry/` | one file per variant (`<line>__<variant>.weir` / `.drn`), rows byte-exact from their source |
| `lines.geojson` | every variant polyline in lon / lat (WGS84, converted by a UTM 18N series: no pyproj in the system Python; spot-checked against the Keansburg west end), crest as z |
| `build_registry.py`, `build_checks.txt` | extraction + its consistency checks. All pass: the dike set is identical in all 3 files; the 2012-crest file changes only 15 crests, all lower; the 2026-ground E/R lines are identical in the storm-shut and normal-weather files; the PM non-gate lines are identical in the side run and the NW file |
| `compose_weirs.py`, `regression.txt`, `composed/` | composer, regression report, composed cases B1–B4 / C1–C4 (weir + drn) |
| `seed_registry_csv.py` | the one-time seed of `registry.csv` (column definitions in its docstring) |

**Sources read:**

- Structure files: `data/nj2_design/structures/*`, `data/structures_v4/{PROVENANCE.md, …_keansburg_2012crest.weir,
  sfincs_modern_elizabeth_rahway_portmonmouth_ground.weir}`, `/scratch/tpj8/side_runs/portmonmouth_2026final/sfincs.weir`.
- Logs: `keansburg_pocket_2026-10-20`, `thornes_creek_2026-10-23`, `walls_inventory_2026-11-04`,
  `walls_elizabeth_rahway_2026-11-05` and `_modern_2026-11-06`, `keansburg_breach_2026-11-09`,
  `weirs_dikes_levees_2026-11-12`, `waackaack_gate_check_2026-11-12`, `portmonmouth_2026bed_2026-11-12`,
  `mhhw_v2_2026-11-12`, `nj2_edges_2026-11-14`, `seabright_fable_2026-11-23`, `nw_bulkhead_2026-11-24`,
  `normalweather_weir_2026-11-27`, `bed2026_audit_2026-12-01` (REPORT + pvsc).
- Docs and references: `docs/MODEL.md` §5, the NLD FeatureServer cache from 11-04, and the NLD layer list (re-read
  12-01; it has no construction-year field on lines).

## 2026-12-14 update (user decisions + PVSC + engine u/v counts)

- **PVSC** registered from the user's trace (`logs/pvsc_picker_2026-12-03/`, `pvsc_floodwall_2026-12-14.weir`): variant
  `shut` = 2 closed rings (Dec 2026 storm), `open` = the rings with the 11 gate segments removed (Dec 2026 inundation).
  Status todo → decided. `compose_weirs.py` B checks now list PVSC as LATE GEOMETRY (it stood on the reference files'
  dates but had no geometry then) and compare the rest byte for byte.
- **Pews stop logs OPEN in every set** (user 12-14: closure inoperable per NJDEP): the shut variant is `superseded` (kept
  for the B reproductions only); C1 / C2 lower vertices 137–139 by 2.64–2.66 m.
- **Sea Bright** line unchanged (user imagery 12-14: no real gap at notch sites 70 / 76 / 81). **Cohansey** gate kept in
  both beds (date unknown). **Keansburg 2010 crests** in the 2012 set (C1), as decided 12-01.
- `REQUIRED CHECKS (A, B1, B4) PASS = True` after each change.
- **Engine u/v counts on TODAY's nj2 mesh** (`uv_2026-12-14/v2/*.txt`, job 65250754, `engine_snap_f32.py`): the
  calibration files reproduce the engine logs exactly (2012 premier 3999, 2026 normal weather 4108). C1 2012 storm
  **3999**, C4 2012 inundation **4003**, C2 Dec 2026 storm **4296**, C3 Dec 2026 inundation **4286**; PVSC alone 188
  (2026 bed). 🔴 Model 3.0 is a NEW mesh: recompute on its run dirs before staging.
